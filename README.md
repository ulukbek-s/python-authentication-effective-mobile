### Система аутентификации и авторизации

**Технологии**: Django, Django REST Framework, Postgres, JWT (PyJWT).

### 0. Архитектура

- **Слои**:
  - аутентификация — JWT, выдаётся при логине и проверяется на каждом запросе;
  - авторизация — собственная RBAC‑модель на основе ролей, бизнес‑элементов и правил;
  - REST API — DRF view / viewset‑ы поверх этих механизмов.
- **Связи**:
  - `User (Django)` → `UserProfile` → `Role` → `AccessRoleRule` → `BusinessElement`.
  - Для mock‑объектов (`products`, `orders`) нет таблиц в БД, только проверки прав и статический ответ.

### 1. Аутентификация

- **Регистрация (`POST /api/auth/register/`)**  
  Поля: `first_name`, `last_name`, `email`, `password`, `password2`.  
  Пароль валидируется стандартными валидаторами Django и сохраняется в хэшированном виде.  
  В `username` кладётся email. Дополнительно создаётся `UserProfile` и при наличии роли `user` она привязывается к новому пользователю.

- **Логин (`POST /api/auth/login/`)**  
  Вход по `email` и `password`.  
  При успешной проверке генерируется JWT‑токен:
  - payload: `user_id`, `iat`, `exp`
  - `exp` рассчитывается как `now + JWT_ACCESS_TOKEN_LIFETIME` (по умолчанию 1 час);
  - секрет и алгоритм берутся из настроек `JWT_SECRET_KEY`, `JWT_ALGORITHM`.
  Токен возвращается в ответе: `{"access_token": "<...>", "token_type": "Bearer"}`.

- **Идентификация при последующих запросах**  
  Клиент отправляет заголовок `Authorization: Bearer <token>`.  
  Класс `accounts.authentication.JWTAuthentication`:
  - парсит заголовок;
  - декодирует JWT (проверка подписи и срока жизни);
  - по `user_id` ищет активного пользователя (`is_active=True`);
  - при успехе присваивает `request.user`.  
  Если токен невалиден или пользователь не найден — поднимается `AuthenticationFailed`, DRF вернёт **401 Unauthorized**.

- **Логаут (`POST /api/auth/logout/`)**  
  В текущей реализации JWT статичен и сервер не хранит состояние сессий.  
  Logout реализован как "логический": сервер отвечает `204`, а клиент удаляет токен у себя.  
  При желании можно расширить систему таблицей `sessions` и blacklist для токенов.

- **Обновление профиля / Мягкое удаление**  
  - `GET /api/auth/me/` — получить данные текущего пользователя.  
  - `PATCH /api/auth/me/` — обновить `first_name`, `last_name`.  
  - `DELETE /api/auth/me/` — мягкое удаление: `user.is_active=False`.  
    После этого пользователь больше не сможет залогиниться, но запись останется в БД.

### 2. Авторизация и модель данных

#### 2.1. Основные таблицы

- **`roles` (`accounts.Role`)**  
  - `id` (PK)  
  - `name` — системное имя роли (`admin`, `manager`, `user`, `guest`)  
  - `description` — человекочитаемое описание

- **`business_elements` (`accounts.BusinessElement`)**  
  Описывает абстрактные объекты системы, к которым нужен доступ:  
  - `id` (PK)  
  - `code` — уникальный код элемента (`users`, `products`, `orders`, `access_rules` и т.п.)  
  - `description` — описание

- **`access_role_rules` (`accounts.AccessRoleRule`)**  
  Содержит правила доступа роли к конкретному бизнес‑элементу:  
  - `id` (PK)  
  - `role_id` (FK → `roles.id`)  
  - `element_id` (FK → `business_elements.id`)  
  - `read_permission` (bool) — право читать *свои* объекты  
  - `read_all_permission` (bool) — право читать все объекты  
  - `create_permission` (bool) — право создавать объекты  
  - `update_permission` (bool) — право изменять *свои* объекты  
  - `update_all_permission` (bool) — право изменять любые объекты  
  - `delete_permission` (bool) — право удалять *свои* объекты  
  - `delete_all_permission` (bool) — право удалять любые объекты  
  Пара `(role_id, element_id)` уникальна.

- **`user_profiles` (`accounts.UserProfile`)**  
  Связь пользователя с ролью:  
  - `user_id` (OneToOne → `auth_user.id`)  
  - `role_id` (FK → `roles.id`)  
  Таким образом система ролей не завязана жёстко на модель пользователя и может расширяться.

#### 2.2. Механизм авторизации

- Для проверки прав написан класс `accounts.permissions.HasElementPermission`.  
- View, защищаемый системой, задаёт:
  - `element_code` — код бизнес‑элемента (`products`, `orders`, `users` и т.д.);  
  - `action_type` — одно из: `read`, `create`, `update`, `delete`;  
  - `use_owner` — если `True`, используется флаг *_permission, иначе *_all_permission.

Алгоритм:
1. Берём текущего пользователя `request.user`, по нему — `UserProfile` и его `role`.  
2. По `element_code` ищется `BusinessElement`.  
3. По `(role, element)` ищется запись `AccessRoleRule`.  
4. В зависимости от `action_type` и `use_owner` выбирается одно из полей:
   - `read_permission` / `read_all_permission`  
   - `create_permission`  
   - `update_permission` / `update_all_permission`  
   - `delete_permission` / `delete_all_permission`  
5. Если выбранный флаг `True` — доступ разрешён, иначе запрещён.

Если пользователь не аутентифицирован — вернётся **401 Unauthorized**.  
Если пользователь аутентифицирован, но подходящее правило отсутствует или флаг равен `False` — вернётся **403 Forbidden**.

### 3. Административный API для управления правилами

Для пользователей с ролью `admin` доступны следующие эндпоинты (префикс `/api/admin-config/`):

- **Роли** — `RoleViewSet`  
  - `GET /api/admin-config/roles/`  
  - `POST /api/admin-config/roles/`  
  - `PUT/PATCH/DELETE /api/admin-config/roles/{id}/`

- **Бизнес‑элементы** — `BusinessElementViewSet`  
  - `GET /api/admin-config/elements/`  
  - `POST /api/admin-config/elements/`  
  - `PUT/PATCH/DELETE /api/admin-config/elements/{id}/`

- **Правила доступа** — `AccessRoleRuleViewSet`  
  - `GET /api/admin-config/access-rules/`  
  - `POST /api/admin-config/access-rules/`  
  - `PUT/PATCH/DELETE /api/admin-config/access-rules/{id}/`

Фильтрация по ролям/элементам и дополнительные проверки могут быть добавлены при необходимости.

### 4. Вымышленные бизнес‑объекты (Mock Views)

Для демонстрации работы системы созданы mock‑объекты:

- **Товары** — `GET /api/mock/products/`  
  - View: `MockProductsView`  
  - `element_code = "products"`, `action_type = "read"`, `use_owner = False`  
  - Разрешение выдаётся, если для роли пользователя есть правило с `read_all_permission=True` для элемента `products`.

- **Заказы** — `GET /api/mock/orders/`  
  - View: `MockOrdersView`  
  - `element_code = "orders"`, `action_type = "read"`, `use_owner = True`  
  - Разрешение выдаётся, если для роли пользователя есть правило с `read_permission=True` для элемента `orders`.  
  - Возвращаются условные "собственные" заказы пользователя (с `owner_id = request.user.id`).

Сами таблицы товаров/заказов в БД не создаются, вьюхи возвращают статический JSON.

### 5. Минимальный сценарий запуска и тестовые данные

1. Установить зависимости:

```bash
pip install -r requirements.txt
```

2. Выполнить миграции:

```bash
python manage.py migrate
```

3. Создать суперпользователя Django для доступа в `/admin/`:

```bash
python manage.py createsuperuser
```

4. В админке или через shell создать:
   - роли: `admin`, `user`;  
   - бизнес‑элементы: например, `products`, `orders`;  
   - правила доступа:
     - для роли `admin` выставить все флаги `*_permission` и `*_all_permission` в `True` для всех элементов;
     - для роли `user`:
       - элемент `products`: `read_all_permission=True`;
       - элемент `orders`: `read_permission=True` (только свои заказы).

5. Зарегистрировать обычного пользователя через `POST /api/auth/register/`.  
   Убедиться, что его профиль привязан к роли `user`.  
   Затем:
   - выполнить логин, получить JWT;
   - с этим токеном обратиться к:
     - `GET /api/mock/products/` — ожидается **200 OK** и список товаров;
     - `GET /api/mock/orders/` — ожидается **200 OK** и список "своих" заказов;
     - снять нужные права у роли и проверить получение **403 Forbidden**.

Таким образом продемонстрирована разница между **аутентификацией** (установление личности пользователя через JWT) и **авторизацией** (проверка его прав через роли и таблицу правил доступа).

### 6. Безопасность и конфигурация

- **Хранение паролей**  
  Пароли никогда не хранятся в открытом виде. Django использует устойчивые к перебору хэш‑функции (по умолчанию PBKDF2).  
  Библиотека `bcrypt`, упомянутая в задании, решает схожую задачу — устойчивое к перебору хэширование пароля.

- **Секреты и переменные окружения**  
  В репозитории есть файл `.env.example` с примерами переменных:
  - `DJANGO_SECRET_KEY`, `JWT_SECRET_KEY` — должны быть длинными случайными строками и не попадать в git;
  - параметры БД: `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`;
  - `DJANGO_DEBUG` — в проде всегда `0`.

- **Передача токена**  
  Токен передаётся в заголовке `Authorization: Bearer <token>`, а не в query‑параметрах, чтобы:
  - не «светить» токен в логах прокси / браузера;
  - использовать стандартные механизмы защиты на фронтенде.
  В проде рекомендуется использовать только `HTTPS`, чтобы не допустить перехвата заголовков.

### 7. Альтернативный вариант: серверные сессии

Вместо JWT можно реализовать аутентификацию через серверные сессии:

- создать таблицу `sessions` с полями `id`, `user_id`, `expire_at`, `ip`, `user_agent`;  
- при логине создавать запись в `sessions` и возвращать пользователю Cookie `sessionid`;  
- на каждом запросе middleware по Cookie находил бы запись в `sessions`, проверял `expire_at` и устанавливал `request.user`;  
- logout выполнял бы удаление записи из `sessions`, что сразу инвалидирует сессию.

**Плюсы сессий**:
- моментальный logout / отзыв доступа, так как сервер хранит состояние;
- легко хранить дополнительные атрибуты (ip, user_agent, device и т.п.).

**Плюсы JWT (как в текущей реализации)**:
- нет состояния на сервере, легче масштабировать;
- не требуется общий session storage между экземплярами приложения.

В реальном проекте можно комбинировать подходы: краткоживущий JWT + серверный blacklist для отзыва.

### 8. Docker и запуск через docker-compose

В корне проекта есть:

- `Dockerfile` — образ с Python, зависимостями и самим приложением;
- `docker-compose.yml` — поднимает:
  - сервис `db` (Postgres 16);
  - сервис `web` (Django).

Быстрый старт:

```bash
docker compose up --build
```

Приложение будет доступно на `http://localhost:8000`, Postgres — на `localhost:5432`.  
Сервис `web` использует переменные из `.env.example` (в реальности следует создать собственный `.env`).

### 9. Тесты

В файле `accounts/tests.py` есть базовые тесты (`APITestCase`), которые проверяют:

- **401 Unauthorized** при обращении к `/api/mock/products/` без токена;
- выдачу JWT при логине и успешный доступ к:
  - `/api/mock/products/` при наличии `read_all_permission` для `products`;
  - `/api/mock/orders/` при наличии `read_permission` для `orders`;
- **403 Forbidden**, если для роли нет подходящего правила доступа к элементу.

Запуск тестов:

```bash
pytest
```

или

```bash
python manage.py test
```

### 10. Автодокументация API (OpenAPI / Swagger)

Подключена библиотека `drf-spectacular`. Доступны следующие эндпоинты:

- схема OpenAPI: `GET /api/schema/`;
- Swagger UI: `GET /api/schema/swagger/`;
- ReDoc: `GET /api/schema/redoc/`.

Это позволяет быстро ознакомиться со всеми доступными эндпоинтами и их контрактами.

### 11. Примеры запросов (curl)

- Регистрация:

```bash
curl -X POST http://localhost:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "first_name": "Иван",
    "last_name": "Иванов",
    "email": "ivan@example.com",
    "password": "StrongPass123!",
    "password2": "StrongPass123!"
  }'
```

- Логин:

```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "ivan@example.com",
    "password": "StrongPass123!"
  }'
```

- Доступ к mock‑товарам:

```bash
curl -X GET http://localhost:8000/api/mock/products/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

- Вызов команды для демо‑данных RBAC:

```bash
python manage.py setup_demo_rbac
```

После этого будут созданы роли `admin`, `user`, элементы `products`, `orders` и типовые правила доступа для демонстрации.

