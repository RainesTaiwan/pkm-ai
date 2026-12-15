"""Owner-only access: verify a Google ID token, then check the account against an allowlist.

Order matters: every check here runs before any paid call (embedding, rerank, Gemini).
  no / malformed Authorization header  -> 401
  token fails Google's checks           -> 401  (signature, aud = our client ID, exp, iss)
  valid token, account not on the list  -> 403
The allowlist holds Google account IDs (the token's `sub`), not emails: Google's docs say
`sub` is the only stable identifier, since an account's email can change.
"""
import os

from fastapi import Header, HTTPException


def _split(name):
    return {v.strip() for v in os.environ.get(name, "").split(",") if v.strip()}


def google_verifier(token, client_id):
    """Real check: signature against Google's keys, aud, exp and iss."""
    from google.auth import exceptions
    from google.auth.transport import requests
    from google.oauth2 import id_token
    try:
        return id_token.verify_oauth2_token(token, requests.Request(), client_id)
    except (ValueError, exceptions.GoogleAuthError):
        return None


class OwnerOnly:
    """FastAPI dependency. The verifier is passed in so tests can use a fake (no network)."""

    def __init__(self, verifier=google_verifier):
        self.verifier = verifier

    def __call__(self, authorization: str | None = Header(default=None)):
        client_id = os.environ.get("OAUTH_CLIENT_ID", "")
        allowed = _split("ALLOWED_SUBS")
        if not client_id or not allowed:
            # Fail closed: with no client ID, verify_oauth2_token would skip the audience check.
            raise HTTPException(503, "Sign-in is not configured")
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Sign in first", headers={"WWW-Authenticate": "Bearer"})
        info = self.verifier(authorization.removeprefix("Bearer ").strip(), client_id)
        if not info:
            raise HTTPException(401, "Invalid or expired sign-in", headers={"WWW-Authenticate": "Bearer"})
        if info.get("sub") not in allowed:
            raise HTTPException(403, "This account is not allowed")
        return info
