"""Admin authentication module.

Provides password hashing, JWT token creation/verification, and a
FastAPI dependency that protects admin-only endpoints.

Admin credentials are stored in the SQLite database. The first admin
account is created via the POST /api/admin/setup endpoint, which requires
the one-time setup code printed to the server console at startup.
"""

import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from dotenv import load_dotenv
from jose import JWTError, jwt

from app.database import get_db

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_BACKEND_DIR, ".env"))

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours
MIN_SECRET_KEY_LENGTH = 32
DEFAULT_SECRET_FILE = os.path.join(_BACKEND_DIR, ".jwt_secret")
PLACEHOLDER_SECRET_KEYS = frozenset({
    "math-test-generator-secret-key-change-me",
    "your-secret-key-here",
    "your-custom-secret-here",
    "change-me",
    "changeme",
    "secret",
})

_bearer_scheme = HTTPBearer(auto_error=False)

# Dummy hash so unknown usernames cost the same bcrypt work as real ones.
_DUMMY_PASSWORD_HASH = bcrypt.hashpw(secrets.token_bytes(16), bcrypt.gensalt()).decode()

# One-time code required to create the first admin account.
_setup_code: str | None = secrets.token_urlsafe(16)


# ---------------------------------------------------------------------------
# Secret key
# ---------------------------------------------------------------------------

def _validate_secret_key(key: str, source: str) -> str:
    if key in PLACEHOLDER_SECRET_KEYS:
        raise RuntimeError(f"{source} is a placeholder value; set a random secret.")
    if len(key.encode()) < MIN_SECRET_KEY_LENGTH:
        raise RuntimeError(
            f"{source} must be at least {MIN_SECRET_KEY_LENGTH} bytes long."
        )
    return key


def _load_or_create_secret_file(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return _validate_secret_key(f.read().strip(), path)
    except FileNotFoundError:
        pass
    key = secrets.token_urlsafe(48)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key)
    return key


@lru_cache(maxsize=1)
def get_secret_key() -> str:
    """Return the JWT signing key.

    Uses ``JWT_SECRET_KEY`` when set (rejecting short or placeholder values);
    otherwise generates a random key on first run and persists it in the
    gitignored ``JWT_SECRET_FILE`` (default ``backend/.jwt_secret``).
    """
    env_key = os.environ.get("JWT_SECRET_KEY", "").strip()
    if env_key:
        return _validate_secret_key(env_key, "JWT_SECRET_KEY")
    return _load_or_create_secret_file(
        os.environ.get("JWT_SECRET_FILE") or DEFAULT_SECRET_FILE
    )


# ---------------------------------------------------------------------------
# One-time admin setup code
# ---------------------------------------------------------------------------

def get_setup_code() -> str | None:
    """Return the current one-time setup code, or ``None`` once used."""
    return _setup_code


def check_setup_code(candidate: str | None) -> bool:
    """Constant-time comparison of *candidate* against the setup code."""
    if not _setup_code or not candidate:
        return False
    return hmac.compare_digest(candidate.encode(), _setup_code.encode())


def consume_setup_code() -> None:
    """Invalidate the setup code after the first admin is created."""
    global _setup_code
    _setup_code = None


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Return a bcrypt hash of *password*."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    """Check *password* against a bcrypt *hashed* value."""
    return bcrypt.checkpw(password.encode(), hashed.encode())


def verify_password_dummy(password: str) -> None:
    """Spend the same bcrypt work as :func:`verify_password` for unknown users."""
    bcrypt.checkpw(password.encode(), _DUMMY_PASSWORD_HASH.encode())


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------

def create_access_token(username: str) -> str:
    """Create a signed JWT for *username*."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": username, "exp": expire}
    return jwt.encode(payload, get_secret_key(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> str | None:
    """Return the username from *token*, or ``None`` if invalid."""
    try:
        payload = jwt.decode(token, get_secret_key(), algorithms=[ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None


# ---------------------------------------------------------------------------
# FastAPI dependency
# ---------------------------------------------------------------------------

async def require_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    """Dependency that ensures the request carries a valid admin JWT.

    Returns the admin username on success; raises 401 otherwise.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    username = decode_access_token(credentials.credentials)
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    # Verify the user still exists in the database
    with get_db() as conn:
        row = conn.execute(
            "SELECT id FROM admins WHERE username = ?", (username,)
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Admin account not found",
            )
    return username
