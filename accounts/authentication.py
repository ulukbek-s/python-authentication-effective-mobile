from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional, Tuple

import jwt
from django.conf import settings
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _
from rest_framework import authentication, exceptions


class JWTAuthentication(authentication.BaseAuthentication):
    """
    Простая JWT-аутентификация.

    Ожидает заголовок:
        Authorization: Bearer <token>
    """

    keyword = "Bearer"

    def authenticate(self, request) -> Optional[Tuple[User, Any]]:
        auth_header = authentication.get_authorization_header(request).decode("utf-8")

        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            raise exceptions.AuthenticationFailed(_("Invalid Authorization header."))

        token = parts[1]
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
            )
        except jwt.ExpiredSignatureError as exc:
            raise exceptions.AuthenticationFailed(_("Token has expired.")) from exc
        except jwt.InvalidTokenError as exc:
            raise exceptions.AuthenticationFailed(_("Invalid token.")) from exc

        user_id = payload.get("user_id")
        if not user_id:
            raise exceptions.AuthenticationFailed(_("Invalid token payload."))

        try:
            user = User.objects.get(id=user_id, is_active=True)
        except User.DoesNotExist as exc:
            raise exceptions.AuthenticationFailed(_("User not found or inactive.")) from exc

        return user, None


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    exp = now + settings.JWT_ACCESS_TOKEN_LIFETIME

    payload = {
        "user_id": user.id,
        "exp": exp,
        "iat": now,
    }

    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token

