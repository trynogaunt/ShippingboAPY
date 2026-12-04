# Contributing to shippingbo-apy

Thank you for your interest in contributing! This document covers everything you need to know to add resources, fix bugs, or improve the SDK.

---

## Table of Contents

- [Getting Started](#getting-started)
- [Project Structure](#project-structure)
- [Adding a Resource](#adding-a-resource)
- [Models](#models)
- [Tests](#tests)
- [Code Style](#code-style)
- [Known Limitations](#known-limitations)
- [Submitting a Pull Request](#submitting-a-pull-request)

---

## Getting Started

**Requirements:** Python >= 3.10

```bash
git clone https://github.com/tryno/shippingbo-apy.git
cd shippingbo-apy
pip install -e ".[dev]"
pre-commit install
```

---

## Project Structure

```txt
shippingboapy/
├── client.py          # Client: requests, retries, OAuth token lifecycle
├── auth.py            # OAuth calls (token, refresh, token information)
├── config.py          # ShippingBoConfig (explicit values only)
├── exceptions.py      # ShippingboAPYException hierarchy
├── models/            # Pydantic v2 models, one file per resource
└── resources/
    ├── base_resource.py  # Mixins (Gettable, Listable, Creatable...) and helpers
    └── ...               # Resource classes, one file per resource
tests/
├── conftest.py        # Fixtures (client with mocked HTTP)
├── helpers.py         # URLs, body(), token_payload(), known_bug()
└── ...                # One file per resource, no network access
```

---

## Adding a Resource

Each resource lives in two places: a model file and a resource file.

### 1. Create the model - `shippingboapy/models/<resource>.py`

Use Pydantic v2 with these settings on every model:

```python
from pydantic import BaseModel, ConfigDict

class MyResource(BaseModel):
    model_config = ConfigDict(
        extra="allow",
        validate_assignment=True,
        populate_by_name=True,
    )

    id: int
    name: str | None = None
```

Read models use `extra="allow"`: the API adds fields over time and the SDK must not break on them.

Follow this naming convention:

| Model | Purpose |
| --- | --- |
| `MyResource` | Full response model (GET by id) |
| `MyResourceSummary` | List response model (GET list), when it differs |
| `MyResourceCreate` | POST payload |
| `MyResourceUpdate` | PATCH payload |

Only create the models you actually need, not all resources have every variant.

### 2. Create the resource - `shippingboapy/resources/<resource>.py`

Declare the path and the models, and pick the mixins matching the verbs the API allows:

```python
from __future__ import annotations

from shippingboapy.models.my_resource import MyResource, MyResourceCreate, MyResourceUpdate
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable, Listable, Updatable


class MyResourceResource(
    Gettable[MyResource],
    Listable[MyResource],
    Creatable[MyResourceCreate, MyResource],
    Updatable[MyResourceUpdate, MyResource],
    Deletable,
):
    _path = "my_resources"
    _model = MyResource
    _create_model = MyResourceCreate
    _update_model = MyResourceUpdate
```

The mixins handle the response envelope (`{"my_resource": ...}`, `{"my_resources": [...]}` or bare), validation, request bodies (`create()` and `update()` accept a model or a dict), search, sort and pagination.

Optional class attributes:

| Attribute | Use |
| --- | --- |
| `_list_model` | Model of list items when it differs from `_model` (can be an annotated union) |
| `_envelope` / `_list_envelope` | Response keys when they do not follow the path |
| `_filter_class` | `Filter` subclass, for endpoints searching on joined tables |
| `_mandatory_filters` | Fields `list()` requires in its search criteria |

### 3. Add custom endpoints

Write them with the helpers of `BaseResource`:

```python
    async def archive(self, resource_id: int) -> MyResource:
        return await self._send("POST", f"{self._path}/{resource_id}/archive")

    async def history(self, resource_id: int) -> list[MyEvent]:
        return await self._get_many(f"{self._path}/{resource_id}/history", model=MyEvent)
```

- `_get_one(path, params=None, model=None)` and `_get_many(...)`: GET and validate one object or a list.
- `_send(method, path, data=None, body_model=None, model=None, partial=False)`: send a body (a dict is validated with `body_model`) and validate the response; `model=False` ignores the response.

### 4. Register on the Client - `shippingboapy/client.py`

```python
from shippingboapy.resources.my_resource import MyResourceResource

class Client:
    def __init__(self, ...):
        ...
        self.my_resources = MyResourceResource(self)
```

Client attributes are named after the API path, in the plural.

---

## Models

- All fields that are optional in the API must be typed `field: Type | None = None`.
- Use `model_dump(exclude_none=True)` for all request payloads to avoid sending null fields.
- Nest sub-models as proper Pydantic models, not raw dicts.
- Never use `dict` as a field type when the structure is known.

---

## Tests

Tests never touch the network: HTTP calls are mocked with [pytest-httpx](https://github.com/Colin-b/pytest_httpx), and any request a test did not register makes it fail.

```bash
pip install -e ".[dev]"
pytest
```

```python
from tests.helpers import API_URL, body

async def test_archive(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/my_resources/1/archive", json={"my_resource": {"id": 1}})

    resource = await client.my_resources.archive(1)

    assert resource.id == 1
```

Base mocked responses on the ShippingBo API reference. When a test documents a known bug, mark it with `known_bug("reason")` from `tests/helpers.py`: a strict xfail, which fails the run once the bug is fixed.

---

## Code Style

This project uses `black`, `isort`, and `mypy`. Pre-commit hooks run them automatically on commit.

To run manually:

```bash
black shippingboapy tests
isort shippingboapy tests
mypy shippingboapy
```

---

## Submitting a Pull Request

1. Fork the repo and create a branch: `git checkout -b feat/order-resource`
2. Follow the conventions above.
3. Add tests for any new endpoint.
4. Document known bugs with `known_bug()` rather than skipping.
5. Open a PR with a clear description of what resource or fix you're adding.

If you're implementing a resource listed in the ShippingBo API spec but haven't covered all its endpoints yet, that's fine partial implementations are welcome as long as what's there is solid.

---

## Questions?

Open an issue or reach out at [trynogaunt@gmail.com](mailto:trynogaunt@gmail.com)
