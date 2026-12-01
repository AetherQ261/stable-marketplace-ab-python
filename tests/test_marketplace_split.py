from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from marketplace_split import InfraiClient, MarketplaceRequest, assign_marketplace


@dataclass
class Reply:
    status_code: int
    body: dict

    def json(self):
        return self.body


def test_user_bucket_and_order_handoff_are_returned_together():
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        if "/auth/user/" in url:
            return Reply(200, {"ok": True, "data": {"id": "buyer-17"}})
        return Reply(200, {"ok": True, "data": {"value": "treatment"}})

    decision = assign_marketplace(
        MarketplaceRequest("buyer-17", "marketplace-checkout", "asset-8", "ready", "order-44"),
        InfraiClient(key="test-key", request=fake_request),
    )

    assert decision.bucket == "treatment"
    assert decision.order_id == "order-44"
    assert [call[0] for call in calls] == ["GET", "GET"]
    assert calls[1][2]["params"] == {"user_id": "buyer-17"}
