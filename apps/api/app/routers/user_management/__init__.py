"""Module alias (restructure phase 4): the real package is app.modules.iam.api.user_management. The package and every submodule are registered
under this old name as the same objects, so no file is ever loaded twice under two names."""
import importlib
import pkgutil
import sys

_new = importlib.import_module('app.modules.iam.api.user_management')
for _m in pkgutil.iter_modules(_new.__path__):
    sys.modules[f"{__name__}.{_m.name}"] = importlib.import_module(f"app.modules.iam.api.user_management.{_m.name}")
sys.modules[__name__] = _new
