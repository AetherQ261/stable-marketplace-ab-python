"""Stable marketplace assignment backed by Infrai flags and user data."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Callable

import requests


BASE_URL = "https://api.infrai.cc"


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    """Small REST client: decode the business envelope before HTTP status."""

    def __init__(
        self,
        key: str | None = None,
        request: Callable[..., requests.Response] | None = None,
    ) -> None:
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.request = request or requests.request

    def call(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        for attempt in range(4):
            response = self.request(
                method,
                f"{BASE_URL}{path}",
                params=params,
                headers={"Authorization": f"Bearer {self.key}"},
                timeout=30,
            )
            envelope = response.json()
            if not envelope.get("ok"):
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
                error = envelope.get("error") or {}
                raise InfraiError(
                    str(error.get("code", "REQUEST_REJECTED")),
                    error,
                    response.status_code,
                )
            if response.status_code >= 500:
                raise requests.HTTPError(f"Infrai server status {response.status_code}")
            return envelope.get("data") or {}
            
        raise requests.HTTPError("retry budget exhausted")

    def flags_get_value(self, key: str, user_id: str) -> dict[str, Any]:
        # The business call is flags.get_value with a real flag key and user ID.
        return self.call("GET", f"/v1/flags/get_value/{key}", params={"user_id": user_id})

    def auth_user_get(self, user_id: str) -> dict[str, Any]:
        return self.call("GET", f"/v1/auth/user/get/{user_id}")


@dataclass(frozen=True)
class MarketplaceRequest:
    user_id: str
    flag_key: str
    seller_asset_id: str
    buyer_update: str
    order_id: str


@dataclass(frozen=True)
class MarketplaceDecision:
    user_id: str
    bucket: Any
    seller_asset_id: str
    buyer_update: str
    order_id: str
    user: dict[str, Any]


def assign_marketplace(request: MarketplaceRequest, client: InfraiClient) -> MarketplaceDecision:
    """Resolve one stable user bucket, then return the handoff record."""
    user = client.auth_user_get(request.user_id)
    bucket_data = client.flags_get_value(request.flag_key, request.user_id)
    bucket = bucket_data.get("value", bucket_data.get("default_value"))
    return MarketplaceDecision(
        user_id=request.user_id,
        bucket=bucket,
        seller_asset_id=request.seller_asset_id,
        buyer_update=request.buyer_update,
        order_id=request.order_id,
        user=user,
    )


def request_from_environment() -> MarketplaceRequest:
    return MarketplaceRequest(
        user_id=os.environ["MARKETPLACE_USER_ID"],
        flag_key=os.environ["MARKETPLACE_FLAG_KEY"],
        seller_asset_id=os.environ["SELLER_ASSET_ID"],
        buyer_update=os.environ["BUYER_UPDATE"],
        order_id=os.environ["ORDER_ID"],
    )


if __name__ == "__main__":
    decision = assign_marketplace(request_from_environment(), InfraiClient())
    print({"user_id": decision.user_id, "bucket": decision.bucket, "order_id": decision.order_id})
