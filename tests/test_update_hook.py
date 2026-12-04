import pytest

from shippingboapy.models.update_hook import WebHook, WebHookCreate, WebHookUpdate
from tests.helpers import API_URL, body

HOOK = {
    "id": "h1",
    "activated": True,
    "endpoint_url": "https://hexagon.example.test/webhooks/shippingbo",
    "field": "state",
    "to_value": "to_be_prepared",
    "object_class": "Order",
    "visible": True,
}


async def test_list_update_hooks(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/update_hooks", json={"update_hooks": [HOOK]})

    assert await client.update_hooks.list() == [WebHook(**HOOK)]


async def test_get_update_hook(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/update_hooks/h1", json={"update_hook": HOOK})

    assert (await client.update_hooks.get("h1")).to_value == "to_be_prepared"


async def test_create_update_hook(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/update_hooks", json={"update_hook": {**HOOK, "id": 952149888}})

    hook = await client.update_hooks.create(
        WebHookCreate(object_class="Order", endpoint_url=HOOK["endpoint_url"], field="state", to_value="to_be_prepared", activated=True)
    )

    assert hook.id == 952149888
    assert body(httpx_mock.get_request()) == {
        "object_class": "Order",
        "endpoint_url": HOOK["endpoint_url"],
        "activated": True,
        "field": "state",
        "to_value": "to_be_prepared",
    }


async def test_create_update_hook_from_dict_is_validated(client):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        await client.update_hooks.create({"object_class": "Nope", "endpoint_url": "https://x.test"})


async def test_update_update_hook(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/update_hooks/h1", json={"update_hook": {**HOOK, "activated": False}})

    hook = await client.update_hooks.update("h1", WebHookUpdate(activated=False))

    assert hook.activated is False
    assert body(httpx_mock.get_request()) == {"activated": False}


async def test_delete_update_hook(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/update_hooks/h1", status_code=204)

    assert await client.update_hooks.delete("h1") is None
