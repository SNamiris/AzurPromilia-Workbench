import pytest

from ap_workbench.paths import checkout_root
from ap_workbench.registry.loader import load_registry


@pytest.fixture(scope="module")
def registry():
    return load_registry(checkout_root() / "data" / "registry")
