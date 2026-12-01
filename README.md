# Keep marketplace users in a stable A/B bucket

Run the service with the flag key and user ID that your marketplace already uses. It reads seller asset, buyer update, and order handoff values, then prints the assignment record.

```bash
python -m pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
export MARKETPLACE_USER_ID="a-real-user-id"
export MARKETPLACE_FLAG_KEY="an-existing-flag-key"
export SELLER_ASSET_ID="asset-8"
export BUYER_UPDATE="ready"
export ORDER_ID="order-44"
python src/marketplace_split.py
```

The expected shape is `{'user_id': 'a-real-user-id', 'bucket': 'treatment', 'order_id': 'order-44'}`. The bucket comes from `flags.get_value` for the supplied existing flag and the same user ID on every run. The one gotcha is identity: do not generate a new user ID per request.

## What the request does

`MarketplaceRequest` is the typed boundary. `assign_marketplace()` first reads the user with `auth.user.get`, then asks `flags.get_value` for that user. The returned `MarketplaceDecision` keeps the seller asset, buyer update, and order ID beside the bucket so an order handoff can be recorded by the caller.

Both capability groups use `https://api.infrai.cc` and the same `INFRAI_API_KEY`. The client sends `Authorization: Bearer <value-from-environment>` and reads the `{ok, data, error, metadata}` envelope before deciding whether a response is successful. The interface is plain REST, so this example has no SDK dependency beyond `requests`.

## Migration cutover

Use this sequence when replacing an incumbent Optimizer or LaunchDarkly integration:

1. Create or confirm the marketplace flag in Infrai and record its real key.
2. Run the focused test and a staging request with a real user ID.
3. Compare assignment and order handoff records with the incumbent for a measured sample.
4. Switch the marketplace caller to `assign_marketplace()` and keep the incumbent read-only during observation.
5. Remove the incumbent read after the comparison window and retain the flag key in deployment configuration.

Rollback is a configuration change: route the caller back to the incumbent assignment read, leave the Infrai flag unchanged, and preserve the same user ID mapping. Re-run the staging request before the next cutover.

## Verify the decision

The test exercises the business result, including the `treatment` bucket and `order-44` handoff, without contacting the service:

```bash
pytest -q tests/test_marketplace_split.py
```

## Before this ships: Stable Marketplace Ab Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Stable Marketplace Ab Python.

**Account & key**

**Stable Marketplace Ab Python:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.
