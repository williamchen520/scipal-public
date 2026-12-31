"""Tenancy facade: PostgreSQL by default, injectable SQLite for tests."""

from __future__ import annotations

from config.settings import DATABASE_PATH

from . import pg_service as _pg
from .pg_service import ACTIONS, DEFAULT_WORKSPACE_ID, ROLE_PERMISSIONS, Membership, TenancyError

_PROVIDER = None


def configure(provider) -> None:
    """Tests inject tests.support.tenancy_sqlite here."""
    global _PROVIDER
    _PROVIDER = provider


def _impl():
    return _PROVIDER or _pg


def create_user(*args, **kwargs):
    return _impl().create_user(*args, **kwargs)


def authenticate(*args, **kwargs):
    return _impl().authenticate(*args, **kwargs)


def bootstrap_default_workspace(*args, **kwargs):
    return _impl().bootstrap_default_workspace(*args, **kwargs)


def bootstrap_desktop_membership(user_id: str, workspace_id: str, *, role: str = "owner"):
    """Create an explicit local desktop owner membership when none exists.

    This is a bootstrap-only path, called from the desktop-token handler when
    SCIPAL_DESKTOP_BOOTSTRAP_OWNER is explicitly enabled.  It deliberately
    bypasses the normal manage_members service gate because no request
    principal exists before the desktop session is established.
    """
    impl = _impl()
    existing = impl.get_membership(workspace_id, user_id)
    if existing is not None and getattr(existing, "status", "active") == "active":
        return existing
    return impl.add_member(
        workspace_id=workspace_id,
        user_id=user_id,
        role=role,
        actor_user_id="desktop_bootstrap",
    )


def create_workspace(*args, **kwargs):
    from services.security.enforcement import require_service_authorization

    require_service_authorization("manage_workspace")
    return _impl().create_workspace(*args, **kwargs)


def add_member(*args, **kwargs):
    from services.security.enforcement import require_service_authorization

    require_service_authorization("manage_members")
    return _impl().add_member(*args, **kwargs)


def get_membership(*args, **kwargs):
    return _impl().get_membership(*args, **kwargs)


def list_members(*args, **kwargs):
    return _impl().list_members(*args, **kwargs)


def list_workspaces(*args, **kwargs):
    return _impl().list_workspaces(*args, **kwargs)


def get_user_by_username(*args, **kwargs):
    return _impl().get_user_by_username(*args, **kwargs)


def get_password_hash(*args, **kwargs):
    return _impl().get_password_hash(*args, **kwargs)


def get_user(*args, **kwargs):
    return _impl().get_user(*args, **kwargs)


def authorize(*args, **kwargs):
    """Compatibility facade; decisions route through A1 policy."""
    return _impl().authorize(*args, **kwargs)


def hash_password(*args, **kwargs):
    return _impl().hash_password(*args, **kwargs)


def verify_password(*args, **kwargs):
    return _impl().verify_password(*args, **kwargs)
