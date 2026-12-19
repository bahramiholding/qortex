
from __future__ import annotations

DB_ONLY_PROTECTED = frozenset({"table", "column", "index", "unique_constraint", "foreign_key_constraint"})


def include_object(obj, name, type_, reflected, compare_to) -> bool:
    return not (reflected and compare_to is None and type_ in DB_ONLY_PROTECTED)


def compare_server_default(context, inspected_column, metadata_column,
                           inspected_default, metadata_default, rendered_metadata_default):
    if metadata_default is None:
        return False
    return None
