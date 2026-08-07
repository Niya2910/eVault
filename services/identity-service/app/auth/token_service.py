"""JWT issuing and decoding for the authentication slice."""

from datetime import UTC, datetime, timedelta

import jwt

from app.auth.config import get_auth_settings
from app.auth.role import Role
from app.auth.user_store import AuthUser


class TokenService:
    """Issues and validates HS256 JWTs with the configured access token TTL."""

    def __init__(self, secret: str | None = None, ttl_hours: int | None = None) -> None:
        settings = get_auth_settings()
        self.secret = secret or settings.jwt_secret
        self.ttl_hours = ttl_hours or settings.access_token_ttl_hours

    def issue_token(self, user: AuthUser) -> tuple[str, int]:
        """Return (encoded JWT, expires_in_seconds)."""
        now = datetime.now(UTC)
        expires = now + timedelta(hours=self.ttl_hours)
        expires_in = int((expires - now).total_seconds())
        payload = {
            "user_id": user.user_id,
            "email": user.email,
            "role": user.role.value,
            "organization_id": user.organization_id,
            "iat": int(now.timestamp()),
            "exp": int(expires.timestamp()),
        }
        return jwt.encode(payload, self.secret, algorithm="HS256"), expires_in

    def decode_token(self, token: str, *, verify_exp: bool = True) -> dict[str, object]:
        """Decode and verify a token. Raises jwt.PyJWTError on validation failure."""
        return jwt.decode(
            token,
            self.secret,
            algorithms=["HS256"],
            options={"verify_exp": verify_exp, "require": ["exp", "iat"]},
        )

    def role_from_claims(self, claims: dict[str, object]) -> Role | None:
        raw = claims.get("role")
        if not isinstance(raw, str):
            return None
        try:
            return Role(raw)
        except ValueError:
            return None


__all__ = ["TokenService"]
