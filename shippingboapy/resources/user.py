from __future__ import annotations

from shippingboapy.models.user import User
from shippingboapy.resources.base_resource import Gettable, Listable


class UserResource(Gettable[User], Listable[User]):
    """Users. Requires the Config role, which the API documentation does not describe."""
    _path = "users"
    _model = User
