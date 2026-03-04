from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AccessRoleRuleViewSet,
    BusinessElementViewSet,
    LoginView,
    LogoutView,
    MeView,
    MockOrdersView,
    MockProductsView,
    RegisterView,
    RoleViewSet,
)

router = DefaultRouter()
router.register(r"roles", RoleViewSet, basename="role")
router.register(r"elements", BusinessElementViewSet, basename="element")
router.register(r"access-rules", AccessRoleRuleViewSet, basename="access-rule")

auth_patterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
]

mock_patterns = [
    path("products/", MockProductsView.as_view(), name="mock-products"),
    path("orders/", MockOrdersView.as_view(), name="mock-orders"),
]

urlpatterns = [
    path("auth/", include(auth_patterns)),
    path("admin-config/", include(router.urls)),
    path("mock/", include(mock_patterns)),
]

