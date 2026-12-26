"""Each module of the package imports alone, so no import order hides a cycle."""
import pkgutil
import subprocess
import sys

import pytest

import mediavocab

MODULES = [mediavocab.__name__,
           *(m.name for m in pkgutil.walk_packages(mediavocab.__path__, mediavocab.__name__ + "."))]


@pytest.mark.parametrize("module", MODULES)
def test_a_module_imports_alone(module):
    result = subprocess.run([sys.executable, "-c", f"import {module}"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
