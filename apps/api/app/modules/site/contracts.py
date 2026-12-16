"""Public interface of the site module for other modules (restructure plan, section 3): only these names are
imported from outside. Registration and terms acceptance (iam/identity) read the current terms from here."""
from app.modules.site.models.site_content import SiteContent  # noqa: F401
from app.modules.site.services.terms_service import (  # noqa: F401
    DEFAULT_VERSION, current_terms, fingerprint, load_current_terms, validate_terms_version,
)
