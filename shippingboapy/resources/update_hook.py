from __future__ import annotations

from shippingboapy.models.update_hook import WebHook, WebHookCreate, WebHookUpdate
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable, Listable, Updatable


class UpdateHookResource(Gettable[WebHook], Listable[WebHook], Creatable[WebHookCreate, WebHook], Updatable[WebHookUpdate, WebHook], Deletable):
    """Webhooks (update hooks). Check the calls with ``shippingboapy.webhooks``."""
    _path = "update_hooks"
    _model = WebHook
    _create_model = WebHookCreate
    _update_model = WebHookUpdate
