import jwt
from datetime import datetime, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database import get_db
from app.config import settings
from app.auth.models import User, UserGroupEnum

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"Wrong-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        user_id: int = int(payload.get("sub"))
        if user_id is None:
            raise credentials_exception
    except (jwt.PyJWTError, ValueError):
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account inactive.")
    return user


class RoleChecker:
    def __init__(self, allowed_roles: list[UserGroupEnum]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: User = Depends(get_current_user)) -> User:
        # Hierarchy: ADMIN inherits everything, MODERATOR inherits USER
        user_role = current_user.group.name

        if user_role == UserGroupEnum.ADMIN:
            return current_user
        if user_role == UserGroupEnum.MODERATOR and UserGroupEnum.MODERATOR in self.allowed_roles:
            return current_user
        if user_role in self.allowed_roles:
            return current_user

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to access this resource."
        )


get_user_guard = RoleChecker([UserGroupEnum.USER, UserGroupEnum.MODERATOR, UserGroupEnum.ADMIN])
get_moderator_guard = RoleChecker([UserGroupEnum.MODERATOR, UserGroupEnum.ADMIN])
get_admin_guard = RoleChecker([UserGroupEnum.ADMIN])
