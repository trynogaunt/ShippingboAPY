# Changelog

## 0.2.1

### Fixed

- A token loaded from storage was refreshed on its first request even when still valid: `/oauth/token/info` answers `expires_in` and `scope`, not the documented `expires_in_seconds` and `scopes`. Both spellings are read now; `expires_in: null` means a token that does not expire.
- `Client._sync_token_info()` no longer fails with a `KeyError` on the real answer.
- Order items were sent with `product_reference` and `product_ean13` (`OrderItemCreate`, `OrderItemUpdate`): the API expects `product_ref` and `product_ean`, and silently ignores unknown fields, so an order item was created without its reference and never matched to a product. The field names are unchanged in Python (`product_ref`, `product_ean`).
- `orders.update_order_items()` sent `PATCH`, which the API answers with 404: it sends `POST /orders/{id}/update_order_items` now.
- `orders.add_order_item()` called `/orders/{id}/add_order_item`, which does not exist: it calls `POST /orders/{id}/order_items` now, and validates a dict with `OrderItemCreate` (a new item has no `id` yet; `source`, `source_ref` and prices are accepted).

## 0.2.0

A reliability release: token lifecycle, retries, a shared resource layer, a synchronous client and webhook verification. It contains **breaking changes**, listed first.

### Breaking changes

- **Client attributes are all plural**, named after the API path: `pack_component` → `pack_components`, `package` → `packages`, `address` → `addresses`, `reseller` → `resellers`, `reseller_product` → `reseller_products`, `client_order_origin` → `client_order_origins`, `client_order_source` → `client_order_sources`, `product_variation_stock` → `product_stock_variations`.
- **`list()` takes keyword arguments only**: `list(limit=..., offset=..., search=..., sort=..., **params)`.
- **Sort follows the API**: `sort=[("created_at", "desc")]`, sent as `sort[created_at]=desc`. `orders.list()` no longer sends `sort=asc` by default.
- **`carriers.get(search=...)` is now `carriers.list(search=...)`**.
- **`update()` sends only the given fields** (fields set on the model, or keys of the dict), as the API recommends.
- **Boolean search values are sent as `true`/`false`** (Rails reads `False` as true).
- **Configuration no longer reads environment variables**: `ShippingBoConfig` is a plain model; `pydantic-settings` is no longer a dependency.
- **5xx and network errors are retried for idempotent methods only** (`GET`, `HEAD`, `OPTIONS`, `PUT`, `DELETE`): a failed `POST` or `PATCH` is raised, not replayed.
- **Network failures raise `NetworkError`** instead of httpx exceptions.
- **A final 401 raises `UnauthorizedError`** (also an `AuthenticationError`) instead of `AuthenticationError(status, message)`.
- **`update_hooks.delete()` returns `None`**, like every `delete()`.
- **`ProductStocksInformations.theorical_physical_stock` is `theoretical_physical_stock`**, as in the API.
- **`WebHook` and `ResellerProduct` are read models**: create and update with `WebHookCreate` / `WebHookUpdate` and `ResellerProductCreate` / `ResellerProductUpdate`.
- `shippingboapy.exceptions.ValueError` is removed (it shadowed the builtin).

### Added

- `SyncClient`: blocking client with the same resources, running the async client on a background event loop.
- `client.stock_variations`: `create()` (relative change of a product's stock) and `perform_variations()` (bulk job).
- `shippingboapy.webhooks`: `parse_webhook()`, `verify_signature()`, `compute_signature()` for the `X-Shippingbo-Hmac-SHA256` signature, and `WebhookEvent`.
- `iterate()` on every listable resource: walks all the pages.
- Search criteria as `Filter` objects or `(field, operator, value)` tuples, list values sent as repeated parameters.
- `user_agent` (ShippingBo asks for `YourApplication/Version`) and `max_concurrency` options.
- 429 handling: retried with `Retry-After` or an exponential wait (`rate_limit_backoff`, `rate_limit_max_wait`), then `RateLimitError`.
- API error messages (`{"errors": {"message": [...]}}`) in exceptions, as `.errors`.
- `FirewallBlockedError` for the 403 "Request blocked by security policy" of ShippingBo's firewall.
- Resources attached to the client: `return_orders`, `shipments`, `shipping_methods`, `package_picture_configs`.
- Helpers to write endpoints: `_get_one`, `_get_many`, `_send` (see CONTRIBUTING).
- Exceptions exported from the package root; `logging` on the `shippingboapy` logger.

### Fixed

- A stored token of unknown age that ShippingBo rejects is refreshed instead of raising.
- Concurrent requests share a single token refresh (ShippingBo issues a new refresh token on each refresh).
- Tokens are refreshed a minute before they expire.
- A dict given to `create()` / `update()` is validated with the creation / update model, not the read model.
- `products.get_product_stocks()` calls `/product_stocks/{id}` and returns `ProductStocksInformations`.
- `products.update_by_key()` sends `stock` / `physical_stock`.
- `products.list()` no longer sends an empty `is_pack=`.
- `list()` of resellers, users, shipment pallets and order item product mappings.
- Response envelopes of resources whose singular is not "path minus s" (`order_dispatches`).
- Search joins of product stock variations (`[joins][products]`).
- Dates with a `Z` suffix are parsed on Python 3.10; aware datetimes are converted to UTC before being sent.

### Tests

The suite no longer touches the network: HTTP calls are mocked with pytest-httpx (233 tests).
