from django.core.management.base import BaseCommand

from accounts.models import AccessRoleRule, BusinessElement, Role


class Command(BaseCommand):
    help = "Создать демонстрационные роли, элементы и правила доступа для RBAC"

    def handle(self, *args, **options):
        admin_role, _ = Role.objects.get_or_create(
            name="admin", defaults={"description": "Администратор системы"}
        )
        user_role, _ = Role.objects.get_or_create(
            name="user", defaults={"description": "Обычный пользователь"}
        )

        products_element, _ = BusinessElement.objects.get_or_create(
            code="products", defaults={"description": "Каталог товаров"}
        )
        orders_element, _ = BusinessElement.objects.get_or_create(
            code="orders", defaults={"description": "Заказы пользователей"}
        )

        # Полные права для администратора
        for element in (products_element, orders_element):
            AccessRoleRule.objects.update_or_create(
                role=admin_role,
                element=element,
                defaults={
                    "read_permission": True,
                    "read_all_permission": True,
                    "create_permission": True,
                    "update_permission": True,
                    "update_all_permission": True,
                    "delete_permission": True,
                    "delete_all_permission": True,
                },
            )

        # Ограниченные права для обычного пользователя
        AccessRoleRule.objects.update_or_create(
            role=user_role,
            element=products_element,
            defaults={
                "read_permission": False,
                "read_all_permission": True,
                "create_permission": False,
                "update_permission": False,
                "update_all_permission": False,
                "delete_permission": False,
                "delete_all_permission": False,
            },
        )

        AccessRoleRule.objects.update_or_create(
            role=user_role,
            element=orders_element,
            defaults={
                "read_permission": True,
                "read_all_permission": False,
                "create_permission": False,
                "update_permission": False,
                "update_all_permission": False,
                "delete_permission": False,
                "delete_all_permission": False,
            },
        )

        self.stdout.write(self.style.SUCCESS("Демо-данные RBAC успешно созданы."))

