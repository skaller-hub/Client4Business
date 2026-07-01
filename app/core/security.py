from typing import Annotated

from fastapi import Depends, Header, HTTPException, Path
from pydantic import BaseModel


class AuthContext(BaseModel):
    user_id: str
    workspace_id: str
    permissions: set[str]


def _parse_permissions(raw_permissions: str | None) -> set[str]:
    if not raw_permissions:
        return set()

    permissions = {
        permission.strip()
        for permission in raw_permissions.split(",")
        if permission and permission.strip()
    }
    return permissions


async def get_auth_context(
    x_user_id: Annotated[str | None, Header(alias="X-User-Id")] = None,
    x_workspace_id: Annotated[str | None, Header(alias="X-Workspace-Id")] = None,
    x_user_permissions: Annotated[str | None, Header(alias="X-User-Permissions")] = None,
) -> AuthContext:
    if not x_user_id or not x_user_id.strip():
        raise HTTPException(status_code=401, detail="Missing X-User-Id header")

    if not x_workspace_id or not x_workspace_id.strip():
        raise HTTPException(status_code=401, detail="Missing X-Workspace-Id header")

    if x_user_permissions is None:
        raise HTTPException(status_code=401, detail="Missing X-User-Permissions header")

    permissions = _parse_permissions(x_user_permissions)

    return AuthContext(
        user_id=x_user_id.strip(),
        workspace_id=x_workspace_id.strip(),
        permissions=permissions,
    )


def verify_workspace_and_permissions(required_permission: str):
    def dependency(
        workspace_id: Annotated[str, Path(...)],
        auth_context: Annotated[AuthContext, Depends(get_auth_context)],
    ) -> AuthContext:
        if auth_context.workspace_id != workspace_id:
            raise HTTPException(status_code=403, detail="Workspace access denied")

        if required_permission not in auth_context.permissions:
            raise HTTPException(status_code=403, detail="Not enough permissions")

        return auth_context

    return dependency


__all__ = [
    "AuthContext",
    "get_auth_context",
    "verify_workspace_and_permissions",
]
