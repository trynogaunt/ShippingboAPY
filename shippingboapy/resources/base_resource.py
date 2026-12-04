"""Building blocks of the resources.

A resource declares its path and models, then picks the mixins matching the verbs
the API allows on it::

    class OrderTagResource(Gettable[OrderTag], Creatable[OrderTagCreate, OrderTag], Deletable):
        _path = "order_tags"
        _model = OrderTag
        _create_model = OrderTagCreate

Custom endpoints are written with the helpers of BaseResource (``_get_one``,
``_get_many``, ``_send``), which take care of the response envelope, of the
validation and of the request body::

    async def recompute(self, order_id: int) -> Order:
        return await self._send("POST", f"{self._path}/{order_id}/recompute_mapped_products")

Responses: ShippingBo wraps objects in a key named after the resource,
``{"order": {...}}`` for one object and ``{"orders": [...]}`` for a list; bare
objects and lists are accepted too.
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Iterable, Mapping, Sequence
from datetime import datetime
from functools import lru_cache
from typing import TYPE_CHECKING, Any, ClassVar, Generic, Literal, TypeVar, Union, cast

from pydantic import BaseModel, TypeAdapter

from shippingboapy.models.filter import Filter, Operator
from shippingboapy.models.types import serialize_shippingbo_datetime

if TYPE_CHECKING:
    from shippingboapy.client import Client


TRead = TypeVar("TRead", bound=BaseModel)
TUpdate = TypeVar("TUpdate", bound=BaseModel)
TCreate = TypeVar("TCreate", bound=BaseModel)
TSummary = TypeVar("TSummary")

# A search criterion: a Filter, or a (field, operator, value) tuple such as ("user_ref", "eq", "SKU-1").
SearchItem = Union[Filter, "tuple[str, str | Operator, Any]"]
SortDirection = Literal["asc", "desc"]
# Sort criteria: [("updated_at", "desc")] or {"updated_at": "desc"}, sent as sort[updated_at]=desc.
Sort = Union[Sequence["tuple[str, SortDirection]"], Mapping[str, SortDirection]]
Params = list[tuple[str, Any]]

# Page size of the API: "limit" defaults to and cannot exceed 50.
MAX_PAGE_SIZE = 50


def _singular(name: str) -> str:
    if name.endswith("ies"):
        return name[:-3] + "y"
    if name.endswith(("sses", "ches", "shes", "xes")):
        return name[:-2]
    if name.endswith("s") and not name.endswith("ss"):
        return name[:-1]
    return name


def _param_value(value: Any) -> str:
    """Query string form of a value. Booleans are lowercased: Rails reads "False" as true."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return cast(str, serialize_shippingbo_datetime(value))
    return str(value)


def build_search_params(search: Iterable[SearchItem] | None, filter_class: type[Filter] = Filter) -> Params:
    """``search[...]`` query parameters of a list of Filters and/or (field, operator, value) tuples.

    A list value is sent as a repeated ``search[field__op][]`` parameter.
    """
    params: Params = []
    for item in search or ():
        if isinstance(item, Filter):
            criterion = item if isinstance(item, filter_class) else filter_class(field=item.field, operator=item.operator, value=item.value)
        else:
            if len(item) != 3:
                raise ValueError(f"Invalid search item {item!r}: expected (field, operator, value).")
            field, operator, value = item
            criterion = filter_class(field=field, operator=Operator(operator), value=value)

        key = f"search{criterion.to_params()}"
        if isinstance(criterion.value, (list, tuple, set)):
            if not key.endswith("[]"):
                key += "[]"
            params.extend((key, _param_value(v)) for v in criterion.value)
        else:
            params.append((key, _param_value(criterion.value)))
    return params


def build_sort_params(sort: Sort | None) -> Params:
    """``sort[field]=asc|desc`` query parameters."""
    if not sort:
        return []
    pairs = sort.items() if isinstance(sort, Mapping) else sort
    params: Params = []
    for field, direction in pairs:
        if direction not in ("asc", "desc"):
            raise ValueError(f"Invalid sort direction {direction!r} for {field!r}: expected 'asc' or 'desc'.")
        params.append((f"sort[{field}]", direction))
    return params


@lru_cache(maxsize=None)
def _adapter(model: Any) -> TypeAdapter[Any]:
    return TypeAdapter(model)


def validate(model: Any, data: Any) -> Any:
    """Validate data with a pydantic model, or with any type (e.g. an annotated union)."""
    if isinstance(model, type) and issubclass(model, BaseModel):
        return model.model_validate(data)
    return _adapter(model).validate_python(data)


def to_body(data: BaseModel | Mapping[str, Any], model: type[BaseModel] | None = None, partial: bool = False) -> dict[str, Any]:
    """JSON body of a model instance, or of a dict validated with ``model`` first.

    ``partial`` (updates) keeps only the fields that were given, so that model
    defaults are not sent and do not overwrite values on ShippingBo.
    """
    if isinstance(data, Mapping):
        if model is None:
            return dict(data)
        data = model.model_validate(dict(data))
    return data.model_dump(by_alias=True, exclude_none=True, exclude_unset=partial, mode="json")


class BaseResource:
    _path: ClassVar[str]
    # Model of one object (get, create and update responses).
    _model: ClassVar[Any]
    # Model of a list item; defaults to _model.
    _list_model: ClassVar[Any] = None
    # Models validating dicts given to create() and update(); default to _model.
    _create_model: ClassVar[type[BaseModel] | None] = None
    _update_model: ClassVar[type[BaseModel] | None] = None
    # Response keys; default to the last segment of _path, singular and plural.
    _envelope: ClassVar[str | None] = None
    _list_envelope: ClassVar[str | None] = None
    # Filter class turning search criteria into parameters (some resources join tables).
    _filter_class: ClassVar[type[Filter]] = Filter
    # Fields that list() requires in its search criteria.
    _mandatory_filters: ClassVar[tuple[str, ...]] = ()

    def __init__(self, client: "Client"):
        self.client = client

    # --- response handling ---------------------------------------------------

    @classmethod
    def _envelope_keys(cls) -> list[str]:
        plural = cls._list_envelope or cls._path.rstrip("/").rsplit("/", 1)[-1]
        singular = cls._envelope or _singular(plural)
        return [singular, plural]

    def _unwrap(self, response: Any) -> Any:
        if isinstance(response, dict):
            for key in self._envelope_keys():
                if key in response:
                    return response[key]
        return response

    def _one(self, response: Any, model: Any = None) -> Any:
        return validate(model or self._model, self._unwrap(response))

    def _many(self, response: Any, model: Any = None) -> list[Any]:
        items = self._unwrap(response)
        if not items:
            return []
        if not isinstance(items, list):
            raise ValueError(f"Expected a list from {self._path}, got {type(items).__name__}.")
        item_model = model or self._list_model or self._model
        return [validate(item_model, item) for item in items]

    # --- helpers for endpoints ------------------------------------------------

    async def _get_one(self, path: str, params: Any = None, model: Any = None) -> Any:
        return self._one(await self.client._request("GET", path, params=params), model)

    async def _get_many(self, path: str, params: Any = None, model: Any = None) -> list[Any]:
        return self._many(await self.client._request("GET", path, params=params), model)

    async def _send(self, method: str, path: str, data: BaseModel | Mapping[str, Any] | None = None,
                    body_model: type[BaseModel] | None = None, model: Any = None, partial: bool = False) -> Any:
        """Send a body (validated with ``body_model`` when it is a dict) and validate the response.

        With ``model=False`` the response is not validated and None is returned.
        """
        kwargs: dict[str, Any] = {}
        if data is not None:
            kwargs["json"] = to_body(data, body_model, partial)
        response = await self.client._request(method, path, **kwargs)
        if model is False:
            return None
        return self._one(response, model)

    def _list_params(self, limit: int | None, offset: int | None, search: Iterable[SearchItem] | None,
                     sort: Sort | None, extra: Mapping[str, Any]) -> Params:
        search = list(search or ())
        if self._mandatory_filters:
            provided = {item.field if isinstance(item, Filter) else item[0] for item in search}
            missing = [f for f in self._mandatory_filters if f not in provided]
            if missing:
                raise ValueError(f"{self._path}: a search filter on {', '.join(missing)} is required.")
        params: Params = []
        if limit is not None:
            params.append(("limit", limit))
        if offset is not None:
            params.append(("offset", offset))
        params.extend(build_search_params(search, self._filter_class))
        params.extend(build_sort_params(sort))
        params.extend((key, _param_value(value)) for key, value in extra.items() if value is not None)
        return params


class Gettable(BaseResource, Generic[TRead]):
    async def get(self, resource_id: int | str) -> TRead:
        """Get a resource by its ID."""
        return cast(TRead, await self._get_one(f"{self._path}/{resource_id}"))


class Listable(BaseResource, Generic[TSummary]):
    async def list(self, *, limit: int | None = None, offset: int | None = None,
                   search: Iterable[SearchItem] | None = None, sort: Sort | None = None,
                   **params: Any) -> list[TSummary]:
        """List one page of resources.

        Args:
            limit: Page size (API default and maximum: 50).
            offset: Number of records to skip.
            search: Filters, e.g. [("state", "eq", "shipped")] or [Filter(...)].
            sort: e.g. [("updated_at", "desc")].
            **params: Other query parameters of the endpoint (None values are dropped).
        """
        query = self._list_params(limit, offset, search, sort, params)
        return cast(list[TSummary], await self._get_many(self._path, params=query))

    async def iterate(self, *, page_size: int = MAX_PAGE_SIZE, search: Iterable[SearchItem] | None = None,
                      sort: Sort | None = None, **params: Any) -> AsyncIterator[TSummary]:
        """Iterate over all the resources, page after page.

        Records created or deleted while iterating may shift pages: sort on a stable
        field (e.g. [("id", "asc")]) for long iterations.
        """
        if not 1 <= page_size <= MAX_PAGE_SIZE:
            raise ValueError(f"page_size must be between 1 and {MAX_PAGE_SIZE}.")
        search = list(search or ())
        offset = 0
        while True:
            page = await self.list(limit=page_size, offset=offset, search=search, sort=sort, **params)
            for item in page:
                yield item
            if len(page) < page_size:
                return
            offset += page_size


class Creatable(BaseResource, Generic[TCreate, TRead]):
    async def create(self, data: TCreate | Mapping[str, Any]) -> TRead:
        """Create a resource. A dict is validated with the creation model first."""
        return cast(TRead, await self._send("POST", self._path, data, body_model=self._create_model or self._model))


class Updatable(BaseResource, Generic[TUpdate, TRead]):
    async def update(self, resource_id: int | str, data: TUpdate | Mapping[str, Any]) -> TRead:
        """Update a resource. Send only the fields to change (the API advises it, to avoid races).

        A dict is validated with the update model first.
        """
        return cast(TRead, await self._send("PATCH", f"{self._path}/{resource_id}", data,
                                             body_model=self._update_model or self._model, partial=True))


class Deletable(BaseResource):
    async def delete(self, resource_id: int | str) -> None:
        """Delete a resource by its ID."""
        await self.client._request("DELETE", f"{self._path}/{resource_id}")


class Downloadable(BaseResource):
    async def get_file(self, resource_id: int | str) -> bytes:
        """Download the file of a resource (GET {path}/{id}/file)."""
        return await self.client._download("GET", f"{self._path}/{resource_id}/file")
