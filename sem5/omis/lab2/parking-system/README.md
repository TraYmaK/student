# ParkFlow — система управления и бронирования парковочных мест

Учебная реализация системы, описанной в документе
`../Система управления и бронирования парковочных мест.pdf` (дисциплина ОМИС, 5 семестр).

Проект реализует гостевой поиск и все три роли из документа — **водитель**,
**оператор парковки** и **системный администратор** — и все три рекомендованных направления развития:
динамическое ценообразование, зарядка электромобилей и корпоративные абонементы.

## Стек

| Слой | Технологии |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, React Router, lucide-react, qrcode.react |
| Backend | FastAPI, SQLAlchemy 2, Pydantic v2, JWT (PyJWT), PBKDF2-SHA256 |
| БД | SQLite «из коробки», PostgreSQL через `DATABASE_URL` |
| Реальное время | WebSocket `/ws/parking/{lot_id}` для обновления карты мест |
| Инфраструктура | Docker Compose (PostgreSQL + Redis + backend + nginx) |
| Тесты | pytest + FastAPI TestClient (17 сценариев) |

## Возможности

### Водитель
- регистрация/вход, профиль, несколько автомобилей (легковой, EV, мото, грузовой);
- каталог парковок с поиском по адресу, интервалу, типу ТС и геолокации;
- интерактивная схема этажей и зон с цветовой индикацией мест;
- расчёт стоимости до бронирования (тариф, коэффициент места, динамика);
- бронирование с **15-минутным удержанием места** и онлайн-оплатой (эмуляция эквайринга);
- электронный талон с QR-кодом и ANPR-синхронизацией госномера;
- продление брони, отмена с возвратом, история поездок.

До авторизации посетитель может искать парковки, просматривать схему и тариф. Для создания брони требуется войти или зарегистрироваться.

### Оператор КПП
- мониторинг шлагбаумов (открыт/закрыт/ошибка), последний распознанный номер;
- ручное открытие/закрытие шлагбаума;
- активные парковочные сессии, включая корпоративные въезды;
- симуляция ANPR/QR на въезде и выезде с проверкой права проезда;
- переназначение автомобиля на другое свободное место;
- фиксация и закрытие нарушений со штрафом.

### Администратор
- аналитика: выручка, бронирования, активные сессии, средняя загрузка, разрез по дням и парковкам;
- управление тарифами (базовая ставка, овертайм, минимальный биллинг, цена кВт·ч, параметры динамики);
- управление пользователями (создание операторов/администраторов, блокировка);
- корпоративные контракты с квотой мест и списком допущенных госномеров;
- финансовые транзакции (оплаты, возвраты, овертайм, зарядка);
- разрешение спорной оплаты: возврат списания с записью в финансовый журнал;
- управление парковками, зонами и местами (включая EV-зарядки).

### Контроль доступа и биллинг
- въезд по QR-коду или госномеру, допуск за 30 минут до начала брони;
- запрет повторного въезда по той же брони;
- выезд с расчётом овертайма и задолженности за зарядку;
- погашение задолженности и автоматическое закрытие сессии;
- фоновый воркер снимает просроченные удержания и закрывает неявившиеся брони
  (в production заменяется на Celery + Redis, см. `docker-compose.yml`).

## Структура проекта

```
parking-system/
├── backend/
│   ├── app/
│   │   ├── api/routes/        # auth, parking, bookings, access, operator, admin
│   │   ├── models/            # SQLAlchemy: user, parking, booking, billing, enums
│   │   ├── repositories/      # доступ к данным
│   │   ├── services/          # бизнес-логика (бронирование, доступ, тарифы, аналитика)
│   │   ├── strategies/        # ITariffStrategy: base / dynamic (OCP)
│   │   ├── schemas/           # Pydantic-схемы API
│   │   ├── seed.py            # демо-данные
│   │   └── main.py            # приложение, lifespan, WebSocket, воркер
│   ├── tests/                 # pytest: сквозные сценарии и юнит-тесты тарифов
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── pages/             # Login, Catalog, ParkingMap, Checkout, Ticket,
│   │   │                      # Bookings, Profile, Operator, Admin
│   │   ├── components/        # Layout, UI-kit, ProtectedRoute
│   │   ├── lib/               # api, auth, форматирование
│   │   └── types.ts
│   ├── nginx.conf
│   └── Dockerfile
├── docker-compose.yml
└── .env.example
```

## Быстрый старт (локально)

Требования: Python 3.11+, Node.js 18+.

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

При первом запуске создаётся `parking.db` и загружаются демо-данные.
Swagger: <http://127.0.0.1:8000/docs>, health-check: `/api/health`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Приложение: <http://127.0.0.1:5173>. Vite проксирует `/api` и `/ws` на
`127.0.0.1:8000`.

### Демо-аккаунты

| Роль | Email | Пароль |
| --- | --- | --- |
| Водитель | `driver@parkflow.by` | `driver123` |
| Оператор | `operator@parkflow.by` | `operator123` |
| Администратор | `admin@parkflow.by` | `admin123` |

Тестовые автомобили водителя: `A123BC-7` (BMW 320i) и `E777EE-7` (Tesla Model 3, EV).
Корпоративные номера: `7777AI-7`, `1234TT-7`.
Тестовая карта: `4111 1111 1111 1111`, срок `12/29`, CVV `123`.

## Тесты

```bash
cd backend
.venv/bin/pytest -q
```

Покрыты: вход, жизненный цикл брони (создание → оплата → въезд → выезд),
конфликт двойного бронирования, возврат при отмене и разрешение платежного спора, истечение 15-минутного
удержания, овертайм и погашение задолженности, зарядка EV, корпоративный въезд,
панель оператора, аналитика администратора и динамическое ценообразование.

## Docker Compose

```bash
docker compose up --build
```

- frontend: <http://localhost:8080>
- backend: <http://localhost:8000>
- PostgreSQL: `localhost:5432` (`parkflow` / `parkflow`)
- Redis: `localhost:6379` (зарезервирован под Celery)

## Основные эндпоинты

| Метод | Путь | Назначение |
| --- | --- | --- |
| POST | `/api/auth/register`, `/api/auth/login` | регистрация и вход |
| GET | `/api/auth/me` | профиль с автомобилями |
| POST/DELETE | `/api/auth/me/vehicles[/{id}]` | управление автомобилями |
| GET | `/api/parking/lots` | каталог с фильтрами и расстоянием |
| GET | `/api/parking/lots/{id}/map` | схема мест на интервал |
| GET | `/api/parking/spots/{id}/quote` | расчёт стоимости |
| POST | `/api/bookings` | создать бронь (15-минутный холд) |
| POST | `/api/bookings/{id}/pay` | оплатить |
| POST | `/api/bookings/{id}/cancel`, `/extend` | отмена / продление |
| GET | `/api/bookings/my` | мои брони |
| POST | `/api/access/entry`, `/exit` | контроль доступа (ANPR/QR) |
| POST | `/api/access/sessions/{id}/settle` | погасить задолженность |
| POST | `/api/access/sessions/{id}/charging/start`, `/stop` | зарядка EV |
| GET | `/api/operator/overview` | панель оператора |
| POST | `/api/operator/gates/{id}/command` | команда шлагбауму |
| GET | `/api/admin/analytics` | аналитика |
| GET/POST/PATCH | `/api/admin/users`, `/contracts`, `/lots`, `/zones`, `/spots`, `/tariffs` | администрирование |
| GET | `/api/admin/transactions` | транзакции |
| POST | `/api/admin/transactions/{id}/refund` | возврат спорного списания администратором |

## Архитектурные решения

- **SOLID / OCP.** Тарифные правила вынесены в `ITariffStrategy`; добавление новой
  стратегии не меняет расчёт базовой стоимости и контроллер бронирования.
- **Слоистость.** Роуты → сервисы → репозитории → модели; API-схемы отделены от ORM.
- **Деньги.** Суммы округляются до копеек на каждом шаге, платежи хранятся отдельными
  записями с типами `hold/charge/refund/overtime/charging/subscription`.
- **Безопасность.** JWT с ролью, проверка владельца брони, PBKDF2-SHA256, данные карты
  не сохраняются.
- **Реальное время.** WebSocket-рассылка при создании/оплате/отмене брони и событиях
  доступа; карта обновляется без перезагрузки.

## Соответствие классов UML и кода

| Класс из PDF | Реализация |
| --- | --- |
| `MainApp`, `AppInjector` | `backend/app/main.py`, `backend/app/core/injector.py`; UI-фабрика также экспортируется из `frontend/src/components/BookingUI.tsx` |
| `BookingUI`, `OperatorUI` | React-компоненты общего рабочего пространства и АРМ оператора |
| `BookingController`, `SpotService`, `PaymentService` | Прикладные сервисы в `backend/app/services/`; старые имена `BookingService` и `ParkingService` сохранены как совместимые aliases |
| `UserData`, `ParkingSpotData`, `BookingData`, `TariffData` | UML-проекции в `backend/app/models/uml_data.py`, SQLAlchemy-перевод — `backend/app/services/uml_mapping.py` |
| `ITariffStrategy`, `StandardTariffStrategy`, `DynamicTariffStrategy` | `backend/app/strategies/tariff.py` |
| `DynamicPricingInjector`, `OccupancySensorService`, `WeatherServiceAdapter` | Реализуют точки расширения динамического тарифа |
| `ElectricParkingSpotData`, `ChargingSession` | EV-поля места и модель зарядной сессии |
| `CorporateSubscriptionService`, `CorporateContractData`, `SubscriptionPassData` | Проверка корпоративного допуска, контракт и проекция абонементного пропуска |

Экранные компоненты названы в соответствии с диаграммой состояний: `UI_Authorization`,
`UI_ParkingSearch`, `UI_ParkingMap`, `UI_BookingPayment`, `UI_ElectronicTicket`,
`UI_OperatorPanel` и `UI_Administration`.

## Ограничения демо-версии

- Эквайринг, ANPR-камера и шлагбаумы эмулируются (команды и события доступа).
- Фоновые задачи выполняются asyncio-воркером внутри процесса; для production
  предусмотрены Celery + Redis.
- Смена пароля и email в интерфейсе не реализована.
