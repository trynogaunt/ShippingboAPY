from __future__ import annotations

from shippingboapy.models.package import Package
from shippingboapy.resources.base_resource import Gettable, Updatable


class PackageResource(Gettable[Package], Updatable[Package, Package]):
    _path = "packages"
    _model = Package
