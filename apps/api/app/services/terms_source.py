"""Re-export (restructure phase 4): the terms source lives in app/modules/site/services/terms_service.py.
Other modules (registration, and the licensing SMS flow guarded by its fingerprint) import from this old path."""
from app.modules.site.services.terms_service import (  # noqa: F401
    DEFAULT_VERSION, VERSION_RE, current_terms, fingerprint, load_current_terms, validate_terms_version,
)
