"""Synchronous client.

``SyncClient`` runs an async ``Client`` on an event loop of its own, in a background
thread, and exposes its resources with blocking methods. Token refresh, retries and
the rest of the behaviour are those of ``Client``::

    with SyncClient(access_token=..., refresh_token=..., app_id=..., api_version="1",
                    client_id=..., client_secret=..., user_agent="MyApp/1.0") as client:
        order = client.orders.get(123)
        for product in client.products.iterate(is_pack=False):
            ...

The ``on_token_refresh`` callback (sync or async) runs in the background thread:
it must not use objects bound to the calling thread (e.g. a database session).
A SyncClient can be shared between threads.
"""
from __future__ import annotations

import asyncio
import inspect
import threading
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from typing import Any, TypeVar

from shippingboapy.client import Client
from shippingboapy.resources.base_resource import BaseResource

T = TypeVar("T")


class _LoopThread:
    """An event loop running forever in a daemon thread."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, name="shippingboapy-sync", daemon=True)
        self.thread.start()

    def run(self, coro: Awaitable[T]) -> T:
        if threading.current_thread() is self.thread:
            raise RuntimeError("SyncClient cannot be called from its own callbacks.")
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result()  # type: ignore[arg-type]

    def iterate(self, agen: AsyncIterator[T]) -> Iterator[T]:
        try:
            while True:
                try:
                    yield self.run(agen.__anext__())
                except StopAsyncIteration:
                    return
        finally:
            aclose = getattr(agen, "aclose", None)
            if aclose is not None and self.loop.is_running():
                self.run(aclose())

    def stop(self) -> None:
        if self.loop.is_running():
            self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join()
        self.loop.close()


def _blocking(func: Callable[..., Any], runner: _LoopThread) -> Callable[..., Any]:
    """Blocking version of an async method (coroutine or async generator)."""
    if inspect.isasyncgenfunction(func):
        def iterate(*args: Any, **kwargs: Any) -> Iterator[Any]:
            return runner.iterate(func(*args, **kwargs))
        iterate.__doc__ = func.__doc__
        iterate.__name__ = func.__name__
        return iterate

    def call(*args: Any, **kwargs: Any) -> Any:
        return runner.run(func(*args, **kwargs))
    call.__doc__ = func.__doc__
    call.__name__ = func.__name__
    return call


class SyncResource:
    """Blocking view of a resource: same methods, without ``await``."""

    def __init__(self, resource: BaseResource, runner: _LoopThread):
        self._resource = resource
        self._runner = runner

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._resource, name)
        if inspect.iscoroutinefunction(attr) or inspect.isasyncgenfunction(attr):
            return _blocking(attr, self._runner)
        return attr

    def __repr__(self) -> str:
        return f"<Sync {type(self._resource).__name__}>"


class SyncClient:
    """Blocking client. Takes the same arguments as ``Client``."""

    def __init__(self, *args: Any, **kwargs: Any):
        self._runner = _LoopThread()
        try:
            self._client: Client = self._runner.run(self._build(*args, **kwargs))
        except BaseException:
            self._runner.stop()
            raise
        self._closed = False

    @staticmethod
    async def _build(*args: Any, **kwargs: Any) -> Client:
        # Built inside the loop, so that its HTTP session belongs to it.
        return Client(*args, **kwargs)

    @classmethod
    def from_auth_code(cls, *args: Any, **kwargs: Any) -> "SyncClient":
        """Exchange an authorization code, like ``Client.from_auth_code``."""
        self = cls.__new__(cls)
        self._runner = _LoopThread()
        try:
            self._client = self._runner.run(Client.from_auth_code(*args, **kwargs))
        except BaseException:
            self._runner.stop()
            raise
        self._closed = False
        return self

    @property
    def client(self) -> Client:
        """The underlying async client."""
        return self._client

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") or name in ("_client", "_runner", "_closed"):
            raise AttributeError(name)
        attr = getattr(self._client, name)
        if isinstance(attr, BaseResource):
            return SyncResource(attr, self._runner)
        if inspect.iscoroutinefunction(attr) or inspect.isasyncgenfunction(attr):
            return _blocking(attr, self._runner)
        return attr

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._runner.run(self._client.close())
        finally:
            self._runner.stop()

    def __enter__(self) -> "SyncClient":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()
