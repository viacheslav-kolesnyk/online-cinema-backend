# import secrets
# from datetime import datetime, timedelta, timezone
# from typing import Optional
# from jose import jwt
# from passlib.context import CryptContext
# from app.config import settings
#
# pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
#
# def hash_password(password: str) -> str:
#     return pwd_context.hash(password)
#
# def verify_password(plain_password: str, hashed_password: str) -> bool:
#     return pwd_context.verify(plain_password, hashed_password)
#
# def generate_secure_token() -> str:
#     return secrets.token_urlsafe(32)
#
# def create_jwt_token(data: dict, expires_delta: timedelta) -> str:
#     to_encode = data.copy()
#     expire = datetime.now(timezone.utc) + expires_delta
#     to_encode.update({"exp": expire})
#     return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
#

import secrets
from datetime import datetime, timedelta, timezone
import jwt
import bcrypt

from app.config import settings


def hash_password(password: str) -> str:
    """Computes a secure hash using native bcrypt compilation pools."""
    # Convert string inputs to system bytes safely before processing
    password_bytes = password.encode('utf-8')

    # Generate an isolated secure random string salt block
    salt = bcrypt.gensalt()

    # Return a clean decoded string signature block for storage
    return bcrypt.hashpw(password_bytes, salt).decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password string against a stored hash signature."""
    try:
        return bcrypt.checkpw(
            plain_password.encode('utf-8'),
            hashed_password.encode('utf-8')
        )
    except Exception:
        # Catch unexpected errors to prevent validation pipeline disruptions
        return False


def generate_secure_token() -> str:
    """Creates a URL-safe unique tracking string token."""
    return secrets.token_urlsafe(32)


def create_jwt_token(data: dict, expires_delta: timedelta) -> str:
    """Generates signed JWT access tokens containing payload tracking contexts."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + expires_delta
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
