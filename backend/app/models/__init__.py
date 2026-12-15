

def import_all_models() -> list[str]:
    import importlib
    import pkgutil

    import app.models as pkg

    names = []
    for mod in pkgutil.iter_modules(pkg.__path__):
        if not mod.name.startswith("_"):
            importlib.import_module(f"{pkg.__name__}.{mod.name}")
            names.append(mod.name)
    importlib.import_module("app.core.audit")
    return names
