"""
Security utilities — password hashing + JWT token creation/verification.

💡 LEARNING:
   - Passwords are NEVER stored as plain text. We use bcrypt hashing.
   - JWT tokens are stateless auth tokens — the server doesn't need to
     store sessions. The token itself contains user_id + tenant_id.
   - Tokens expire to limit damage if one is stolen.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# Password hashing context — bcrypt is the gold standard
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ━━━━━━━━━━ Password Hashing ━━━━━━━━━━

def hash_password(password: str) -> str:
    """Hash a plain password → bcrypt hash string."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check if a plain password matches the stored hash."""
    return pwd_context.verify(plain_password, hashed_password)


# ━━━━━━━━━━ JWT Tokens ━━━━━━━━━━

def create_access_token(
    data: dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Create a JWT access token.

    The token payload contains:
      - sub: user_id (subject)
      - tenant_id: which gym this user belongs to
      - role: super_admin / gym_owner / trainer
      - exp: expiration timestamp
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta
        or timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> Optional[dict]:
    """
    Decode and validate a JWT token.
    Returns the payload dict or None if invalid/expired.
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except JWTError:
        return None
