from enum import StrEnum
from typing import Callable
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError

from app.core.security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")


class Role(StrEnum):
    admin = "admin"
    editor = "editor"
    viewer = "viewer"


# Role hierarchy: higher index = more permissions
_ROLE_RANK: dict[Role, int] = {Role.viewer: 0, Role.editor: 1, Role.admin: 2}


class TokenData:
    def __init__(self, user_id: str, tenant_id: str, role: str) -> None:
        self.user_id = UUID(user_id)
        self.tenant_id = UUID(tenant_id)
        self.role = Role(role)


async def get_current_user(token: str = Depends(oauth2_scheme)) -> TokenData:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token)
        user_id: str | None = payload.get("sub")
        tenant_id: str | None = payload.get("tenant_id")
        role: str | None = payload.get("role")
        if not user_id or not tenant_id or not role:
            raise credentials_exception
        return TokenData(user_id=user_id, tenant_id=tenant_id, role=role)
    except JWTError:
        raise credentials_exception


def require_role(minimum_role: Role) -> Callable:
    """FastAPI dependency factory — enforces minimum role."""
    async def _guard(current_user: TokenData = Depends(get_current_user)) -> TokenData:
        if _ROLE_RANK[current_user.role] < _ROLE_RANK[minimum_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {minimum_role} role or higher",
            )
        return current_user
    return _guard
