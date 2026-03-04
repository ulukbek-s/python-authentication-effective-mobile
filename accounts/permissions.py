from __future__ import annotations

from typing import Any

from rest_framework import permissions

from .models import AccessRoleRule, BusinessElement, UserProfile


class IsAdminRole(permissions.BasePermission):
    """
    Разрешение для пользователей с ролью 'admin'.
    """

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False
        try:
            profile: UserProfile = user.profile
        except UserProfile.DoesNotExist:
            return False
        return bool(profile.role and profile.role.name.lower() == "admin")


class HasElementPermission(permissions.BasePermission):
    """
    Универсальная проверка доступа к бизнес-элементам.

    View должен иметь атрибуты:
      - element_code: str  (например, 'users', 'products', 'orders')
      - action_type: str   ('read', 'create', 'update', 'delete')
      - use_owner: bool    (для read/update/delete: учитывать *_permission или *_all_permission)
    """

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated:
            return False

        element_code: str | None = getattr(view, "element_code", None)
        action_type: str | None = getattr(view, "action_type", None)
        use_owner: bool = getattr(view, "use_owner", False)

        if not element_code or not action_type:
            # если не сконфигурирован view — запрет по умолчанию
            return False

        try:
            profile: UserProfile = user.profile
        except UserProfile.DoesNotExist:
            return False

        if not profile.role:
            return False

        try:
            element = BusinessElement.objects.get(code=element_code)
        except BusinessElement.DoesNotExist:
            return False

        try:
            rule: AccessRoleRule = AccessRoleRule.objects.get(
                role=profile.role, element=element
            )
        except AccessRoleRule.DoesNotExist:
            return False

        field_name = self._get_field_name(action_type, use_owner)
        return bool(getattr(rule, field_name, False))

    @staticmethod
    def _get_field_name(action_type: str, use_owner: bool) -> str:
        base = action_type.lower()
        if base == "read":
            return "read_permission" if use_owner else "read_all_permission"
        if base == "create":
            return "create_permission"
        if base == "update":
            return "update_permission" if use_owner else "update_all_permission"
        if base == "delete":
            return "delete_permission" if use_owner else "delete_all_permission"
        return "read_all_permission"

