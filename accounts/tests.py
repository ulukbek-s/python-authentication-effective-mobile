from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import BusinessElement, Role, UserProfile, AccessRoleRule


class AuthAndRBACTests(APITestCase):
    def setUp(self) -> None:
        self.role_user = Role.objects.create(name="user")
        self.role_admin = Role.objects.create(name="admin")

        self.element_products = BusinessElement.objects.create(code="products")
        self.element_orders = BusinessElement.objects.create(code="orders")

        # user: может читать все products и только свои orders
        AccessRoleRule.objects.create(
            role=self.role_user,
            element=self.element_products,
            read_all_permission=True,
        )
        AccessRoleRule.objects.create(
            role=self.role_user,
            element=self.element_orders,
            read_permission=True,
        )

        # admin: полные права
        AccessRoleRule.objects.create(
            role=self.role_admin,
            element=self.element_products,
            read_permission=True,
            read_all_permission=True,
            create_permission=True,
            update_permission=True,
            update_all_permission=True,
            delete_permission=True,
            delete_all_permission=True,
        )

        self.user = User.objects.create_user(
            username="user@example.com",
            email="user@example.com",
            password="StrongPass123!",
        )
        UserProfile.objects.create(user=self.user, role=self.role_user)

    def _login(self, email: str, password: str) -> str:
        url = reverse("login")
        response = self.client.post(
            url, {"email": email, "password": password}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["access_token"]

    def test_access_without_token_returns_401(self):
        url = reverse("mock-products")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_can_access_products_and_orders_according_to_rules(self):
        token = self._login("user@example.com", "StrongPass123!")
        auth_header = f"Bearer {token}"

        products_url = reverse("mock-products")
        orders_url = reverse("mock-orders")

        # products: есть read_all_permission -> 200
        response_products = self.client.get(
            products_url, HTTP_AUTHORIZATION=auth_header
        )
        self.assertEqual(response_products.status_code, status.HTTP_200_OK)

        # orders: есть read_permission (для owner) -> 200
        response_orders = self.client.get(orders_url, HTTP_AUTHORIZATION=auth_header)
        self.assertEqual(response_orders.status_code, status.HTTP_200_OK)

    def test_forbidden_when_no_rule(self):
        # Удаляем правило для products
        AccessRoleRule.objects.filter(
            role=self.role_user, element=self.element_products
        ).delete()

        token = self._login("user@example.com", "StrongPass123!")
        auth_header = f"Bearer {token}"

        products_url = reverse("mock-products")
        response_products = self.client.get(
            products_url, HTTP_AUTHORIZATION=auth_header
        )
        self.assertEqual(response_products.status_code, status.HTTP_403_FORBIDDEN)

