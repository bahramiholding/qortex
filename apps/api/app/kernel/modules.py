"""API module registry (restructure phases 2 and 4; docs/restructure-plan.md sections 3 and 4).

Every router belongs to one domain module. Routers are mounted in **exactly** the include_router order of the
v8.4.2 main.py: order affects route matching and the 368-route contract (tests/contract) must not change.

Enabling and disabling:
  - QX_DISABLED_MODULES="name1,name2" leaves non-installed modules unmounted. Default: empty, i.e. everything is
    mounted - today's behaviour.
  - Core modules (always_on) can never be disabled; an unknown name fails startup instead of silently disabling.
  - Runtime gates (FEATURE_CATALOG, platform_toggles, feature_gate) stay where they are today; feature_key here only
    maps a module to its feature key.
"""
from __future__ import annotations

import importlib
import os
from dataclasses import dataclass

API_PREFIX = "/api/v1"


@dataclass(frozen=True)
class ModuleManifest:
    name: str
    title: str
    feature_key: str | None = None     # FEATURE_CATALOG / platform_toggles key, if the module is paid or switchable
    always_on: bool = False


MODULES: dict[str, ModuleManifest] = {m.name: m for m in (
    ModuleManifest("identity", "Login, passwords, captcha and SMS login", always_on=True),
    ModuleManifest("iam", "Users, organizations, roles and org structure", always_on=True),
    ModuleManifest("api_access", "API access grants and API keys", "teamTools"),
    ModuleManifest("proposals", "Business plans and financial calculation"),
    ModuleManifest("workflow", "Approval workflow and plan review"),
    ModuleManifest("validation", "Wizard validation rules"),
    ModuleManifest("search", "Search, saved filters and sharing"),
    ModuleManifest("trash", "Trash and archive", "trash"),
    ModuleManifest("documents", "Documents and attachments"),
    ModuleManifest("observers", "Plan observers"),
    ModuleManifest("ai_analytics", "AI analysis, analytics and exchange rates"),
    ModuleManifest("reports", "Reports, report builder and Excel exports", "reports"),
    ModuleManifest("licensing", "Licenses, payments and SMS gateways"),
    ModuleManifest("entitlements", "Paid features and add-ons"),
    ModuleManifest("tickets", "Support tickets"),
    ModuleManifest("backup", "Organization backup and Google Drive", "backup"),
    ModuleManifest("privacy", "Privacy, data erasure and access review"),
    ModuleManifest("platform", "Platform administration, toggles and workspace", always_on=True),
    ModuleManifest("site", "Site content and public API", always_on=True),
    ModuleManifest("org_hierarchy", "Organization hierarchy", "orgHierarchy"),
    ModuleManifest("budget_bridge", "Internal budget bridge (/internal/budget)", "budget"),
)}

# (module, "router") in the exact v8.4.2 main.py order. "router" = <package>.<router object name>
MOUNTS: tuple[tuple[str, str], ...] = (
    ("identity", "auth.router"),
    ("proposals", "proposals.router"),
    ("ai_analytics", "ai.router"),
    ("reports", "reports.router"),
    ("iam", "users.router"),
    ("workflow", "workflow.router"),
    ("documents", "documents.router"),
    ("platform", "admin.router"),
    ("ai_analytics", "analytics.router"),
    ("licensing", "licensing.router"),
    ("tickets", "tickets.router"),
    ("iam", "user_management.router"),
    ("search", "search.router"),
    ("trash", "trash.router"),
    ("validation", "validation.router"),
    ("org_hierarchy", "org_hierarchy.router"),
    ("observers", "observers.router"),
    ("backup", "backup.router"),
    ("backup", "backup.public_router"),      # Google Drive OAuth callback (no Bearer)
    ("api_access", "api_access.router"),
    ("reports", "exports.router"),
    ("identity", "auth_security.router"),
    ("entitlements", "entitlements.router"),
    ("site", "site_content.router"),
    ("proposals", "calc.router"),
    ("platform", "platform.router"),
    ("reports", "reporting.router"),
    ("privacy", "privacy.router"),
    ("privacy", "access_review.router"),
    ("budget_bridge", "internal_budget.router"),
    ("platform", "workspace.router"),
    ("site", "public.router"),
    ("identity", "password_reset.router"),
)


# Routers that moved into their module (phase 4): package -> new import path. The rest still live in app.routers.
LOCATIONS: dict[str, str] = {
    "licensing": "app.modules.licensing.api.licensing",
    "calc": "app.modules.proposals.api.calc",
    "proposals": "app.modules.proposals.api.proposals",
    "user_management": "app.modules.iam.api.user_management",
    "users": "app.modules.iam.api.users",
    "password_reset": "app.modules.identity.api.password_reset",
    "auth_security": "app.modules.identity.api.auth_security",
    "auth": "app.modules.identity.api.auth",
    "tickets": "app.modules.tickets.api.tickets",
    "internal_budget": "app.modules.budget_bridge.api.internal_budget",
    "api_access": "app.modules.api_access.api.api_access",
    "entitlements": "app.modules.entitlements.api.entitlements",
    "workspace": "app.modules.platform.api.workspace",
    "platform": "app.modules.platform.api.platform",
    "admin": "app.modules.platform.api.admin",
    "analytics": "app.modules.ai_analytics.api.analytics",
    "ai": "app.modules.ai_analytics.api.ai",
    "exports": "app.modules.reports.api.exports",
    "reporting": "app.modules.reports.api.reporting",
    "reports": "app.modules.reports.api.reports",
    "backup": "app.modules.backup.api.backup",
    "access_review": "app.modules.privacy.api.access_review",
    "privacy": "app.modules.privacy.api.privacy",
    "documents": "app.modules.documents.api.documents",
    "workflow": "app.modules.workflow.api.workflow",
    "validation": "app.modules.validation.api.validation",
    "org_hierarchy": "app.modules.org_hierarchy.api.org_hierarchy",
    "search": "app.modules.search.api.search",
    "trash": "app.modules.trash.api.trash",
    "observers": "app.modules.observers.api.observers",
    "site_content": "app.modules.site.api.site_content",
    "public": "app.modules.site.api.public",
}


def router_module(pkg: str) -> str:
    return LOCATIONS.get(pkg, f"app.routers.{pkg}")


def disabled_modules(raw: str | None = None) -> frozenset[str]:
    raw = os.environ.get("QX_DISABLED_MODULES", "") if raw is None else raw
    names = frozenset(n.strip() for n in raw.split(",") if n.strip())
    unknown = sorted(names - MODULES.keys())
    if unknown:
        raise RuntimeError(f"QX_DISABLED_MODULES: unknown module(s) {unknown}")
    locked = sorted(n for n in names if MODULES[n].always_on)
    if locked:
        raise RuntimeError(f"QX_DISABLED_MODULES: core module(s) cannot be disabled {locked}")
    return names


def mount_modules(app, disabled: frozenset[str] | None = None) -> list[str]:
    """Mount the routers of installed modules in registry order; return the mounted "module:router" entries."""
    off = disabled_modules() if disabled is None else disabled
    mounted = []
    for module, ref in MOUNTS:
        if module in off:
            continue
        pkg, attr = ref.rsplit(".", 1)
        router = getattr(importlib.import_module(router_module(pkg)), attr)
        app.include_router(router, prefix=API_PREFIX)
        mounted.append(f"{module}:{ref}")
    return mounted
