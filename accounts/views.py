from __future__ import annotations

from typing import Any

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from .authentication import create_access_token
from .models import AccessRoleRule, BusinessElement, Role
from .permissions import HasElementPermission, IsAdminRole
from .serializers import (
    AccessRoleRuleSerializer,
    BusinessElementSerializer,
    LoginSerializer,
    RegisterSerializer,
    RoleSerializer,
    UpdateProfileSerializer,
    UserSerializer,
)


class RegisterView(generics.CreateAPIView):
    """
    POST /api/auth/register
    """

    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer


class LoginView(generics.GenericAPIView):
    """
    POST /api/auth/login
    """

    permission_classes = [AllowAny]
    serializer_class = LoginSerializer

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            return Response(
                {"detail": "Неверный email или пароль."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not user.check_password(password):
            return Response(
                {"detail": "Неверный email или пароль."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not user.is_active:
            return Response(
                {"detail": "Аккаунт деактивирован."},
                status=status.HTTP_403_FORBIDDEN,
            )

        token = create_access_token(user)
        return Response({"access_token": token, "token_type": "Bearer"})


class LogoutView(generics.GenericAPIView):
    """
    POST /api/auth/logout

    Для простоты при использовании JWT фактического инвалидирования токена нет.
    Клиент просто должен удалить токен со своей стороны.
    """

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET /api/auth/me
    PATCH /api/auth/me
    DELETE /api/auth/me  (мягкое удаление)
    """

    serializer_class = UserSerializer

    def get_object(self) -> User:
        return self.request.user

    def patch(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = UpdateProfileSerializer(
            instance=request.user, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)

    def delete(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        user: User = request.user
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class RoleViewSet(viewsets.ModelViewSet):
    """
    CRUD по ролям. Доступ только администратору.
    """

    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsAdminRole]


class BusinessElementViewSet(viewsets.ModelViewSet):
    """
    CRUD по бизнес-элементам. Доступ только администратору.
    """

    queryset = BusinessElement.objects.all()
    serializer_class = BusinessElementSerializer
    permission_classes = [IsAdminRole]


class AccessRoleRuleViewSet(viewsets.ModelViewSet):
    """
    CRUD по правилам доступа. Доступ только администратору.
    """

    queryset = AccessRoleRule.objects.select_related("role", "element").all()
    serializer_class = AccessRoleRuleSerializer
    permission_classes = [IsAdminRole]


class MockProductsView(generics.GenericAPIView):
    """
    Мнимый ресурс "товары".
    """

    permission_classes = [HasElementPermission]
    element_code = "products"
    action_type = "read"
    use_owner = False

    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        data = [
            {"id": 1, "name": "Товар 1"},
            {"id": 2, "name": "Товар 2"},
        ]
        return Response(data)


class MockOrdersView(generics.GenericAPIView):
    """
    Мнимый ресурс "заказы".
    """

    permission_classes = [HasElementPermission]
    element_code = "orders"
    action_type = "read"
    use_owner = True  # пример использования owner-специфичных прав

    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        # Возвращаем заказы текущего пользователя
        data = [
            {"id": 1, "number": "ORDER-1", "owner_id": request.user.id},
        ]
        return Response(data)

