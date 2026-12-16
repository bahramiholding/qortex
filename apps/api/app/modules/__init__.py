"""API domain modules (restructure phase 4; docs/restructure-plan.md section 3).

Each module: api/ (controllers) -> services/ (business logic) -> repositories/ (data access only) -> models/;
schemas/ holds request and response resources, and contracts.py is the only thing other modules import.
Old import paths (app/routers, app/services, app/models) remain as module aliases or re-exports so code that has not
moved - including the licensing module, guarded by its AST fingerprints - stays untouched.
"""
