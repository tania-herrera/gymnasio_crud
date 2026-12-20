# Gymnasio CRUD · Sistema de gestión de gimnasio

API REST y base de datos relacional para gestionar las operaciones principales de un gimnasio, desarrollada por un equipo de cuatro integrantes dentro del bootcamp de Factoría F5 ([instrucciones oficiales](https://github.com/Bootcamp-P8-IA-Madrid/IA-Project-CRUD)).

---

## 1. Contexto y objetivo

El proyecto digitaliza y centraliza la gestión operativa de un gimnasio reemplazando procesos manuales mediante una API REST documentada con OpenAPI/Swagger, persistencia relacional en SQL y una suite automatizada de pruebas unitarias y de integración.

## 2. Alcance funcional

### 2.1. Funcionalidades implementadas en la API (`/api/`)

- **Autenticación (`/api/auth`):** registro de cuentas, inicio de sesión con JWT (`HS256`, validando que la cuenta esté activa) y vinculación controlada de cuentas a personas.
- **Empresa y sede (`/api/company`, `/api/venues` — US-01):** registro y gestión de la empresa y la sede operativa inicial.
- **Planes de cuotas (`/api/instalment-plans` — US-02):** creación, consulta, listado paginado con filtro `?status`, actualización con protección comercial cuando existen contrataciones asociadas e idempotencia en creación.
- **Socios (`/api/members` — US-03, US-04, US-05, US-06, US-22):** alta de perfil de socio, consulta de ficha (por ID y por DNI/NIE), búsqueda y listado paginado, modificación de datos y baja lógica conservando el historial.
- **Contrataciones y pagos del socio (`/api/members/{member_id}/contracts`, `/api/members/{member_id}/payments`, `/api/members/{member_id}/payments.csv` — US-09 y US-10):** listado paginado de contrataciones, historial paginado de pagos y exportación CSV completa de pagos *(control de titularidad por objeto en revisión antes del cierre definitivo)*.
- **Control de acceso manual (`/api/entries` — US-12 y US-14):** evaluación de elegibilidad y registro de entradas de socios identificando por NIF/NIE, conservando resultados `allowed` y `denied` con clave de idempotencia.
- **Contrataciones, pago único y cancelación (`/api/contracts` — US-07, US-08 y US-21):** formalización atómica de una contratación junto con su pago único completo (`payment_service` / `payment_repository`), historial de estados (`CONTRACT_STATUS_HISTORY`), validación de no solapamiento, idempotencia transaccional (`Idempotency-Key` opcional) y cancelación (`POST /api/contracts/{contract_id}/cancellations`) conservando histórico y pagos.

> **Referencia de ramas:** la rama `main` (`b8f1f81`) contiene el corte principal verificado (`437` casos en `pytest`). La rama `develop` (`b8ef399`) añade la corrección de autorización de recepción en US-14 y su ciclo integrado real (`439` casos en `pytest`), pendiente de promoción a `main`.

### 2.2. Ampliaciones futuras y fuera de alcance de esta entrega

- **Ampliaciones previstas (sujetas a prioridad y tiempo):** entrenadores, clases y reservas anticipadas (`TRAINER`, `TRAINING_SESSION`, `BOOKING`) y operación multisede simultánea.
- **Fuera del alcance de esta entrega:** tarjetas o pulseras físicas de acceso y lectores hardware.

### 2.3. Consideraciones sobre el modelo de datos

El diagrama entidad-relación representa la estructura de datos prevista para el sistema y puede incluir entidades relacionadas con funcionalidades futuras. Por tanto, la presencia de una entidad en el modelo de datos no implica necesariamente que la funcionalidad correspondiente forme parte de esta entrega.

El modelo contempla la relación entre empresas y sedes, aunque la gestión operativa de varias sedes se considera una ampliación futura.

## 3. Tecnologías y versiones

- **Lenguaje y gestor de dependencias:** Python `>=3.13` con [`uv`](https://docs.astral.sh/uv/)
- **Framework web y API REST:** Django `6.1.3` + Django Ninja `1.8.0` (OpenAPI / Swagger)
- **Interfaz administrativa y estáticos:** `django-grappelli >=5.0.1` y `whitenoise >=6.12.0`
- **Autenticación y validación:** `PyJWT >=2.15.1`, `django-localflavor 5.1`, `django-phonenumber-field[phonenumbers] 9.0.0`, `python-dotenv 1.2.4`
- **Base de datos:** MySQL `8.4` (`pymysql 1.2.4`, entorno integrado con Docker Compose) y SQLite (respaldo local cuando `DB_HOST` no está definido)
- **Contenedores y administración BD:** Docker, Docker Compose y phpMyAdmin
- **Calidad y pruebas:** `pytest 9.2.0`, `pytest-django 4.14.0`, `Ruff`, `pre-commit 4.7.0` y GitHub Actions (`Django CI`, `pre-commit`)

## 4. Arquitectura resumida

El código de la aplicación reside bajo `gym/` con separación modular en `gym/api/`:

- `gym/config/`: configuración Django (`settings.py`, `urls.py`).
- `gym/api/api.py`: instancia principal `NinjaAPI` con `JWTAuth` y registro de routers bajo `/api/`.
- `gym/api/models/`: modelos ORM (`Company`, `Venue`, `InstalmentPlan`, `Person`, `Member`, `AccessControl`, `Contract`, `ContractStatus`, `ContractStatusHistory`, `ContractIdempotency`, `Payment`).
- `gym/api/schemas/`: esquemas Pydantic de entrada y salida.
- `gym/api/repositories/` y `gym/api/services/`: encapsulación de persistencia, bloqueos transaccionales y reglas de negocio.
- `gym/api/exceptions.py`: excepciones de dominio centralizadas.
- `gym/api/routers/`: definición de endpoints REST.
- `gym/api/migrations/`: migraciones versionadas (`0001_initial` a `0008_rename_venue_company_id_to_company`).
- `gym/api/management/commands/load_initial_groups.py`: carga inicial de los grupos de permisos (`Socios`, `Empleados`, `Administrador`).
- `gym/tests/`: suite de pruebas unitarias, ORM e integración.

## 5. Requisitos previos

- **Opción recomendada (contenedores):** Docker y Docker Compose.
- **Opción local sin contenedores:** Python `3.13+` y `uv` instalados en el sistema.

## 6. Configuración de variables de entorno

Copia la plantilla `.env.example` a `.env` en la raíz del repositorio y ajusta los valores (nunca subas `.env` al repositorio):

```bash
cp .env.example .env
```

Variables principales definidas en `.env.example`:

- `PROJECT_NAME`, `PROJECT_SUMMARY`, `PROJECT_VERSION`: metadatos de la API en OpenAPI.
- `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`: configuración de seguridad y hosts de Django. Puedes generar una clave con `uv run --project gym python3 -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`. En Docker Compose, si `SECRET_KEY` contiene `$`, debe escaparse como `$$`.
- `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD`: credenciales para la creación automática del superusuario inicial en Docker (`createsuperuser --noinput`). Sustituye la contraseña de ejemplo antes de levantar el entorno.
- `MYSQL_VERSION` (`8.4`), `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_ROOT_PASSWORD`, `DB_HOST`, `DB_PORT` (`3306`): configuración de MySQL. Si `DB_HOST` permanece comentado o vacío, Django utiliza SQLite local; para Docker Compose es imprescindible descomentar `DB_HOST=db`.
- `PHPMYADMIN_PORT` (`8080`): puerto expuesto para phpMyAdmin.

## 7. Instalación y puesta en marcha

### 7.1. Con Docker Compose (MySQL 8.4)

1. En `.env`, define una `SECRET_KEY` segura, cambia `DJANGO_SUPERUSER_PASSWORD` y descomenta `DB_HOST=db`.
2. Construye y levanta los servicios (`db`, `phpmyadmin`, `api`):

```bash
docker compose up -d --build
```

Al arrancar, el contenedor `api` ejecuta en secuencia `check --database default`, `compilemessages`, `collectstatic --noinput`, `migrate`, `load_initial_groups`, `createsuperuser --noinput 2>/dev/null || true` y `runserver 0.0.0.0:8000`. Como el volumen `./gym:/app` está comentado en `docker-compose.yml`, los cambios de código requieren `--build`. Para detener conservando los datos: `docker compose down` (sin `-v`).

### 7.2. Ejecución local con `uv` (SQLite cuando `DB_HOST` no está definido)

```bash
# Instalar dependencias (incluye grupos dev y mysql)
uv sync --project gym --group dev --group mysql

# Verificar configuración, migrar y cargar grupos iniciales
uv run --project gym python gym/manage.py check
uv run --project gym python gym/manage.py migrate
uv run --project gym python gym/manage.py load_initial_groups

# (Opcional) Crear superusuario para Django Admin
uv run --project gym python gym/manage.py createsuperuser

# Arrancar el servidor de desarrollo
uv run --project gym python gym/manage.py runserver
```

> Para detalles adicionales y particularidades de Windows/macOS, consulta [Instalación y puesta en marcha](https://github.com/tania-herrera/gymnasio_crud/wiki/Instalaci%C3%B3n-y-puesta-en-marcha-de-Gymnasio-CRUD) y [Vamos a encender y probar la API](https://github.com/tania-herrera/gymnasio_crud/wiki/Vamos-encender-y-probar-Api).

## 8. Acceso a la API y herramientas locales

Con el servidor en ejecución (puerto `8000` por defecto):

- **Documentación interactiva OpenAPI (Swagger):** `http://127.0.0.1:8000/api/docs`
- **Esquema OpenAPI (JSON):** `http://127.0.0.1:8000/api/openapi.json`
- **Panel de administración Django:** `http://127.0.0.1:8000/admin/`
- **phpMyAdmin (con Docker Compose):** `http://127.0.0.1:8080`

## 9. Ejecución de pruebas y comprobaciones de calidad

Desde la **raíz del repositorio (`gymnasio_crud/`)**:

```bash
# Suite completa de la aplicación con SQLite local (437 casos en main / 439 en develop)
SECRET_KEY=dev-test-only DEBUG=True DB_HOST= uv run --project gym pytest gym/tests -q

# Suite del selector automático de pruebas (unittest, independiente de pytest)
uv run --project gym python -m unittest discover -s scripts/tests
uv run --project gym python scripts/check_pytest_selection.py --run

# Hooks de calidad (ruff, django-check, pytest-fast) y migraciones pendientes
uv run --project gym pre-commit run --all-files
uv run --project gym python gym/manage.py makemigrations --check --dry-run
```

> **MySQL 8.4:** la ejecución con SQLite no sustituye la validación sobre MySQL 8.4. Como la imagen Docker `api` se construye con `--no-dev` (`Dockerfile`), para lanzar `pytest` contra MySQL utiliza el entorno local con `--group dev --group mysql` y las variables `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` y `DB_PASSWORD` apuntando a una base de datos de pruebas aislada:
> ```bash
> uv run --project gym --group dev --group mysql pytest gym/tests -q
> ```

## 10. Documentación del proyecto (Wiki)

La documentación funcional, técnica, de contratos, pruebas y decisiones se centraliza en la **Wiki del repositorio**:

- [Inicio de la Wiki (`Home`)](https://github.com/tania-herrera/gymnasio_crud/wiki)
- [Propuesta funcional](https://github.com/tania-herrera/gymnasio_crud/wiki/Propuesta-funcional)
- [Contexto de negocio y reglas funcionales](https://github.com/tania-herrera/gymnasio_crud/wiki/Contexto-de-negocio-y-reglas-funcionales)
- [Historias de usuario](https://github.com/tania-herrera/gymnasio_crud/wiki/Historias-de-usuario)
- [Diagrama ER](https://github.com/tania-herrera/gymnasio_crud/wiki/Diagrama%E2%80%90ER)
- [Contratos de datos y API](https://github.com/tania-herrera/gymnasio_crud/wiki/Contratos-de-datos-y-API)
- [Registro de decisiones del proyecto](https://github.com/tania-herrera/gymnasio_crud/wiki/Registro-de-decisiones-del-proyecto)
- [Instalación y puesta en marcha](https://github.com/tania-herrera/gymnasio_crud/wiki/Instalaci%C3%B3n-y-puesta-en-marcha-de-Gymnasio-CRUD)
- [Vamos a encender y probar la API](https://github.com/tania-herrera/gymnasio_crud/wiki/Vamos-encender-y-probar-Api)
- [Pruebas y validación técnica](https://github.com/tania-herrera/gymnasio_crud/wiki/Pruebas-y-validaci%C3%B3n-t%C3%A9cnica)
- [Descargar la matriz de trazabilidad y el inventario de pruebas v1.0 (ZIP)](https://github.com/tania-herrera/gymnasio_crud/releases/download/docs-pruebas-v1.0/pruebas-y-evidencias-gymnasio-crud-v1.0.zip)

## 11. Desarrollo y colaboración

El trabajo se organiza mediante Scrum, con historias de usuario, seguimiento del avance y revisión de cambios mediante ramas y Pull Requests hacia `develop` y `main`.

## 12. Equipo y créditos

Proyecto desarrollado en equipo para el bootcamp de **Factoría F5**:

- **Daniel Zamorano** (`danigue10`)
- **Karen** (`Karenbats`)
- **Leonardo J. Caballero G.** (`macagua`)
- **Tania Herrera** (`tania-herrera`)
