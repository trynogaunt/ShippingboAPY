"""SyncClient: blocking access to the async client, run on a background event loop."""
import threading
import time

import pytest

from shippingboapy import NotFoundError, SyncClient
from shippingboapy.auth import TokenData
from shippingboapy.models.order import Order
from shippingboapy.models.stock_variation import StockVariationCreate
from tests.helpers import ACCESS_TOKEN, API_URL, AUTH_URL, REFRESH_TOKEN, api, body, token_payload


@pytest.fixture
def sync_client(credentials):
    c = SyncClient(access_token=ACCESS_TOKEN, refresh_token=REFRESH_TOKEN, user_agent="Hexagon/1.0", **credentials)
    c.token.created_at = int(time.time())
    c.set_config(retry_backoff_factor=0, rate_limit_backoff=0)
    yield c
    c.close()


def test_get(httpx_mock, sync_client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={"order": {"id": 1, "state": "shipped"}})

    order = sync_client.orders.get(1)

    assert isinstance(order, Order)
    assert order.state == "shipped"
    assert httpx_mock.get_request().headers["User-Agent"] == "Hexagon/1.0"


def test_create(httpx_mock, sync_client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/stock_variations", json={"stock_variation": {"id": 1, "stock": 4}})

    result = sync_client.stock_variations.create(StockVariationCreate(product_id=77, variation=1))

    assert result.stock == 4
    assert body(httpx_mock.get_request()) == {"product_id": 77, "variation": 1}


def test_iterate_is_a_generator(httpx_mock, sync_client):
    httpx_mock.add_response(method="GET", url=api("products"), json={"products": [{"id": 1}, {"id": 2}]})
    httpx_mock.add_response(method="GET", url=api("products"), json={"products": [{"id": 3}]})

    assert [p.id for p in sync_client.products.iterate(page_size=2)] == [1, 2, 3]


def test_iterate_can_stop_early(httpx_mock, sync_client):
    httpx_mock.add_response(method="GET", url=api("products"), json={"products": [{"id": 1}, {"id": 2}]})

    for product in sync_client.products.iterate(page_size=2):
        break

    assert product.id == 1
    assert len(httpx_mock.get_requests()) == 1


def test_errors_propagate(httpx_mock, sync_client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/404", status_code=404)

    with pytest.raises(NotFoundError):
        sync_client.orders.get(404)


def test_refresh_with_a_sync_callback(httpx_mock, credentials):
    saved: list[TokenData] = []
    threads: list[str] = []

    def save(token: TokenData) -> None:
        saved.append(token)
        threads.append(threading.current_thread().name)

    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={"order": {"id": 1}})

    with SyncClient(access_token=ACCESS_TOKEN, refresh_token=REFRESH_TOKEN, on_token_refresh=save, **credentials) as c:
        c.token.created_at = 0
        c.orders.get(1)

    assert [t.refresh_token for t in saved] == ["new-refresh-token"]
    assert threads == ["shippingboapy-sync"]


def test_from_auth_code(httpx_mock, credentials):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())

    with SyncClient.from_auth_code(auth_code="code", **credentials) as c:
        assert c.token.access_token == "new-access-token"


def test_shared_between_threads(httpx_mock, sync_client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={"order": {"id": 1}}, is_reusable=True)
    results: list[int] = []

    def work() -> None:
        results.append(sync_client.orders.get(1).id)

    workers = [threading.Thread(target=work) for _ in range(5)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()

    assert results == [1] * 5


def test_close_stops_the_loop_thread(credentials):
    c = SyncClient(access_token="a", refresh_token="r", **credentials)
    thread = c._runner.thread

    c.close()
    c.close()

    assert not thread.is_alive()
    assert c.client.session.is_closed


def test_invalid_arguments_do_not_leak_a_thread(credentials):
    before = threading.active_count()
    credentials["app_id"] = ""

    from shippingboapy import AuthenticationError

    with pytest.raises(AuthenticationError):
        SyncClient(access_token="a", refresh_token="r", **credentials)

    assert threading.active_count() == before
