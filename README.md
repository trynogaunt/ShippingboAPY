# shippingboapy

[![PyPI version](https://img.shields.io/pypi/v/shippingboapy.svg)](https://pypi.org/project/shippingboapy/)
[![Python versions](https://img.shields.io/pypi/pyversions/shippingboapy.svg)](https://pypi.org/project/shippingboapy/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An async Python SDK for the [ShippingBo API](https://app.shippingbo.com).

`shippingboapy` is a faithful, low-level wrapper around the ShippingBo REST API. The SDK structure mirrors the actual API endpoints rather than introducing ergonomic abstractions that hide them.
> ⚠️ **Alpha:** this SDK is in early development. The public API may change before v1.0.

## Installation

```bash
pip install shippingboapy
```

## Requirements

- Python 3.10+

## Usage

### Initialization

If you already have an access token and refresh token:

```python
from shippingboapy import Client

client = Client(
    access_token="your_access_token",
    refresh_token="your_refresh_token",
    app_id="your_app_id",
    api_version="your_api_version",
    client_id="your_client_id",
    client_secret="your_client_secret",
)
```

### OAuth — first-time authentication

If you don't have tokens yet, use the OAuth flow with an authorization code:

```python
from shippingboapy import Client

client = await Client.from_auth_code(
    auth_code="your_auth_code",
    app_id="your_app_id",
    api_version="your_api_version",
    client_id="your_client_id",
    client_secret="your_client_secret",
    redirect_uri="your_redirect_uri",
)
```

### Context manager

```python
async with Client(...) as client:
    products = await client.products.list()
```

Or with explicit cleanup:

```python
client = Client(...)
try:
    products = await client.products.list()
finally:
    await client.close()
```

### Configuration

ShippingBo asks every application to send a `User-Agent` of the form `YourApplication/Version`. Set it, and optionally cap the number of requests in flight (ShippingBo recommends limiting simultaneous requests):

```python
client = Client(
    ...,
    user_agent="MyApp/1.0",
    max_concurrency=4,
)
```

Other settings can be changed at any time:

```python
client.set_config(
    timeout=30,
    max_retries=3,               # retries after a 5xx, a network error or a 429
    retry_backoff_factor=0.5,    # 5xx and network errors: 0.5s, 1s, 2s...
    rate_limit_backoff=5,        # 429 without Retry-After: 5s, 10s, 20s...
    rate_limit_max_wait=60,      # upper bound of a 429 wait
    api_url="https://app.shippingbo.com",
)
```

The configuration is built only from these explicit values: environment variables are never read.

### Retries

- `5xx` and network errors are retried for idempotent methods only (`GET`, `HEAD`, `OPTIONS`, `PUT`, `DELETE`). A `POST` or a `PATCH` that failed this way may have been processed, so it is never replayed: the error is raised.
- `429` (rate limit, ShippingBo counts requests per minute and per route) is retried for every method, waiting for `Retry-After` when the API sends it.
- The SDK logs retries and token refreshes on the `shippingboapy` logger.

---

## Listing, searching and paging

Every resource that can be listed has `list()`, which returns one page, and `iterate()`, which walks all the pages:

```python
orders = await client.orders.list(
    limit=50,                                   # API default and maximum: 50
    offset=0,
    search=[("state", "eq", "to_be_prepared")], # or Filter(field=..., operator=Operator.EQUALS, value=...)
    sort=[("created_at", "desc")],              # sent as sort[created_at]=desc
)

async for product in client.products.iterate(is_pack=False, sort=[("id", "asc")]):
    ...
```

- `iterate()` takes the same arguments as `list()`, except `limit` and `offset`: `page_size` (1 to 50, default 50) sets how many items each request fetches.
- Search criteria are `Filter` objects or `(field, operator, value)` tuples. Operators: `eq`, `neq`, `contains`, `ncontains`, `starts_with`, `ends_with`, `in`, `nin`, `exists`, `blank`, `lt`, `lte`, `gt`, `gte`. A list value is sent as a repeated parameter (`("id", "in", [1, 2])`).
- Other query parameters of an endpoint are passed as keywords (`is_pack=False`).
- Which fields can be searched depends on the endpoint: see the ShippingBo API reference.

---

## Products

```python
from shippingboapy.models.product import ProductCreate

product = await client.products.get(123)
products = await client.products.list(search=[("user_ref", "eq", "MY-REF-001")])

product = await client.products.create(ProductCreate(user_ref="MY-REF-001", title="My Product", weight=500))
product = await client.products.update(123, {"title": "New title"})   # only the given fields are sent

stocks = await client.products.get_product_stocks(123)
product = await client.products.update_by_key("user_ref", "MY-REF-001", stock=12)
```

---

## Orders

```python
from datetime import datetime, timezone
from shippingboapy.models.order import OrderCreate, OrderItemCreate

order = await client.orders.get(456)
recent = await client.orders.list(search=[("created_at", "gt", "2024-05-01")], sort=[("created_at", "desc")])

order = await client.orders.create(
    OrderCreate(
        origin="MyShop",
        origin_ref="MS-1001",
        origin_created_at=datetime.now(timezone.utc),
        source="MyShop",
        source_ref="MS-1001",
        shipping_address_id=42,
        order_items_attributes=[OrderItemCreate(title="Widget", quantity=1, price_tax_included_cents=1000)],
    )
)
order = await client.orders.update(456, {"state": "closed"})
```

`create()` and `update()` take a model or a dict; a dict is validated with the creation or update model before being sent.

---

## Stock

```python
from shippingboapy.models.stock_variation import BulkStockVariation, StockVariationCreate

# Relative change: added to the current stock
await client.stock_variations.create(StockVariationCreate.by_user_ref("MY-REF-001", -2, reason="sale"))
await client.stock_variations.create(StockVariationCreate(product_id=123, variation=5))

# Several changes in one asynchronous job (every row identified the same way)
upload_id = await client.stock_variations.perform_variations([
    BulkStockVariation(source="MyShop", source_ref="MY-REF-001", variation=3),
    BulkStockVariation(source="MyShop", source_ref="MY-REF-002", variation=-1),
])

# Absolute value
await client.products.update_by_key("user_ref", "MY-REF-001", stock=12)
```

A stock variation is never replayed after a `5xx` or a network error, since the first attempt may have been applied.

---

## Webhooks

Create them with `client.update_hooks`:

```python
from shippingboapy.models.update_hook import WebHookCreate

await client.update_hooks.create(WebHookCreate(
    object_class="Order",
    endpoint_url="https://myapp.example.com/webhooks/shippingbo",
    field="state",
    to_value="to_be_prepared",   # only when an order becomes to_be_prepared
    activated=True,
))
```

ShippingBo signs the calls made for an OAuth application with the `X-Shippingbo-Hmac-SHA256` header. Check it on the raw body, then read the event:

```python
from shippingboapy import SIGNATURE_HEADER, WebhookSignatureError, parse_webhook

try:
    event = parse_webhook(raw_body, request.headers.get(SIGNATURE_HEADER), client_secret)
except WebhookSignatureError:
    ...  # answer 401

if event.object_class == "Order" and not event.deleted:
    order = event.parse_object()   # an Order model
```

To check the signature without parsing the body, use `verify_signature()`, which returns a `bool`. `compute_signature()` returns the signature ShippingBo would send for a body, which is handy to sign payloads in tests:

```python
from shippingboapy import compute_signature, verify_signature

if not verify_signature(raw_body, request.headers.get(SIGNATURE_HEADER), client_secret):
    ...  # answer 401

signature = compute_signature(b'{"object_class": "Order", "object": {}}', client_secret)
```

Pass the raw body exactly as received: JSON decoded then re-encoded would not match the signature.

ShippingBo retries a failed delivery (3 times after about 10 minutes, then 9 times after about 6 hours): answer quickly with a `2xx` and process the event afterwards.

---

## Synchronous client

`SyncClient` takes the same arguments as `Client` and exposes the same resources without `await`. It runs the async client on an event loop in a background thread, so token refresh, retries and rate limiting behave the same.

```python
from shippingboapy import SyncClient

with SyncClient(access_token=..., refresh_token=..., app_id=..., api_version="1",
                client_id=..., client_secret=..., user_agent="MyApp/1.0") as client:
    order = client.orders.get(456)
    for product in client.products.iterate(is_pack=False):
        ...
```

The `on_token_refresh` callback runs in the background thread: do not use objects bound to the calling thread in it (e.g. a database session). A `SyncClient` can be shared between threads; close it when done.

---

## Token refresh

Tokens are refreshed automatically: before a request when the access token is expired (or expires within a minute), and once after a `401`. Concurrent requests share a single refresh.

A client built from stored tokens does not know the age of its access token: it asks ShippingBo (`/oauth/token/info`) before its first request, and refreshes the token if ShippingBo rejects it.

After any request, the current tokens are accessible on the client:

```python
client.token.access_token
client.token.refresh_token
```

### Persisting refreshed tokens

ShippingBo returns a new refresh token on every refresh: persist it, or the next start will fail. Register a callback (sync or async) at init, it receives a `TokenData`:

```python
from shippingboapy.auth import TokenData

async def save_tokens(token: TokenData) -> None:
    await db.save(access_token=token.access_token, refresh_token=token.refresh_token)

client = Client(
    access_token="your_access_token",
    refresh_token="your_refresh_token",
    ...,
    on_token_refresh=save_tokens,
)
```

Token storage is intentionally left to the caller, the SDK does not persist tokens itself.

---

## Error handling

The SDK raises typed exceptions for predictable failure modes:

```
ShippingboAPYException
├── AuthenticationError
│   ├── TokenExpiredError
│   ├── TokenRefreshError
│   └── UnauthorizedError        # 401 (also an APIRequestError)
├── NetworkError                 # ShippingBo unreachable after the retries
└── APIRequestError              # exposes .status_code, .message and .errors
    ├── BadRequestError          # 400, 422
    ├── ForbiddenError           # 403
    │   └── FirewallBlockedError # 403 "Request blocked by security policy" (ShippingBo WAF)
    ├── NotFoundError            # 404 (also returned for a verb not allowed on a resource)
    ├── ConflictError            # 409
    ├── RateLimitError           # 429, after the retries
    ├── ServerError              # 5xx
    └── UnexpectedError          # any other status
```

`.errors` holds the messages of the API error body `{"errors": {"message": [...]}}`.

```python
from shippingboapy import APIRequestError, TokenRefreshError

try:
    await client.products.get(123)
except TokenRefreshError:
    # Re-authenticate the user
    ...
except APIRequestError as e:
    print(e.status_code, e.errors)
```

---

## Available Resources

| Client attribute | Path | Methods |
| --- | --- | --- |
| `addresses` | `/addresses` | get, list, create, update, delete |
| `address_labels` | `/address_labels` | get, get_file |
| `address_label_configs` | `/address_label_configs` | get, list |
| `address_label_summaries` | `/address_label_summaries` | list |
| `background_jobs` | `/background_jobs` | get_file |
| `carriers` | `/carriers` | list |
| `client_order_origins` | `/client_order_origins` | create |
| `client_order_sources` | `/client_order_sources` | create |
| `dangerous_goods_product_informations` | `/dangerous_goods_product_informations` | get, list, create, update, delete |
| `kit_components` | `/kit_components` | get, get_for_kit, create, update, delete |
| `logistician_service_configs` | `/logistician_service_configs/...` | get |
| `orders` | `/orders` | get, list, create, update, recompute, remove_from_run, redispatch, split, get_suborders, update_order_items, add_order_item |
| `order_dispatches` | `/order_dispatches` | get |
| `order_documents` | `/order_documents` | get, create, get_file |
| `order_events` | `/order_events` | get, create |
| `order_item_product_mappings` | `/order_item_product_mappings` | get, list, create, delete |
| `order_tags` | `/order_tags` | get, create, delete |
| `pack_components` | `/pack_components` | get, create, update, delete |
| `packages` | `/packages` | get, update |
| `package_picture_configs` | `/package_picture_configs` | get |
| `products` | `/products` | get, list, create, update, delete, get_product_stocks, update_by_key |
| `product_stock_variations` | `/product_stock_variations` | list |
| `resellers` | `/resellers` | get, list |
| `reseller_products` | `/reseller_products` | get, list (product_id filter required), create, update |
| `return_orders` | `/return_orders` | get, list |
| `shipments` | `/shipments` | create |
| `shipment_pallets` | `/shipment_pallets` | get, list |
| `shipping_methods` | `/shipping_methods` | list |
| `stock_variations` | `/stock_variations` | create, perform_variations |
| `update_hooks` | `/update_hooks` | get, list, create, update, delete |
| `users` | `/users` | get, list |

Every resource that has `list()` also has `iterate()`.

Missing a resource? Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

---

## License

MIT — see [LICENSE](LICENSE).