# Gymnasio CRUD · Sistema de gestión de gimnasio

Gymnasio CRUD es una API REST para gestionar socios, cuotas, pagos y entradas en un gimnasio. Esta primera versión se entregó como [proyecto académico de Factoría F5](https://github.com/Bootcamp-P8-IA-Madrid/IA-Project-CRUD). Está destinada a la evaluación y al desarrollo local con datos ficticios. El despliegue de producción queda fuera de su alcance.

## 1. Qué incluye la entrega

| Área | Operaciones disponibles |
| --- | --- |
| Cuentas | Registro, inicio de sesión con JWT y vinculación de cuentas a personas. |
| Empresa y sede (US-01) | Gestión de una empresa y su sede operativa. |
| Planes de cuotas (US-02) | Alta, consulta, filtrado por estado y actualización con restricciones para planes ya contratados. |
| Socios (US-03 a US-06 y US-22) | Alta, consulta por ID o DNI/NIE, búsqueda paginada, modificación y baja lógica con conservación del historial. |
| Contrataciones y pagos (US-07 a US-10 y US-21) | Contratación y pago único completo en una transacción, prevención de solapamientos, consulta de contratos y pagos, exportación CSV y cancelación con conservación del historial y los pagos. |
| Acceso manual (US-12 y US-14) | Comprobación de elegibilidad por documento de identidad y registro de entradas permitidas o denegadas. |

### Versión y limitaciones conocidas

- **Entrega en `main` · [`b8f1f81`](https://github.com/tania-herrera/gymnasio_crud/commit/b8f1f81e3806475bf1fd2fd68e9d3a73f1bab242).** La suite de SQLite registró 437 pruebas aprobadas y 8 advertencias.
- **Referencia separada en `develop` · [`b8ef399`](https://github.com/tania-herrera/gymnasio_crud/commit/b8ef399b5c2995f80830e64a32d90c7a1f2dfbd7).** Incluye un ajuste de autorización de recepción para US-14 y la validación del flujo integrado. Registró 439 pruebas aprobadas y 8 advertencias. Estos cambios quedaron fuera de la entrega.
- **Titularidad de los datos.** El criterio funcional confirmado limita a cada socio la consulta y exportación de sus propios pagos. El personal autorizado opera dentro de sus permisos. Queda pendiente su ratificación formal. La validación por titularidad en pagos y contrataciones sigue fuera de ambas referencias. Las pruebas anteriores no garantizan ese aislamiento.

### Funcionalidades fuera de la entrega

La entrega excluye la gestión de entrenadores, clases y reservas, la operación simultánea de varias sedes y el uso de tarjetas, pulseras o lectores físicos. Son posibles líneas de evolución sin compromiso de implementación. El [diagrama ER](https://github.com/tania-herrera/gymnasio_crud/wiki/Diagrama%E2%80%90ER) puede incluir entidades fuera del alcance operativo.

### Estructura del proyecto

La API utiliza Django 6.1.3 y Django Ninja 1.8.0. En `gym/config/` se definen la configuración y las URL de Django. En `gym/api/`, `api.py` registra los routers, `schemas/` define las entradas y salidas, y `services/` y `repositories/` agrupan reglas de negocio y acceso a datos. Los modelos y las migraciones están en `models/` y `migrations/`. Las pruebas de la aplicación están en `gym/tests/`.

## 2. Instalación y puesta en marcha

La guía principal [Instalación y puesta en marcha de Gymnasio CRUD](https://github.com/tania-herrera/gymnasio_crud/wiki/Instalación-y-puesta-en-marcha-de-Gymnasio-CRUD) detalla el procedimiento común, la configuración, las comprobaciones y la solución de problemas. Sus ejemplos parten de `develop`. Para reproducir la entrega, usa el commit y las variables de la opción elegida en este README.

Las guías de [Windows con WSL2](https://github.com/tania-herrera/gymnasio_crud/wiki/Preparación-del-entorno-de-desarrollo-en-Windows) y [macOS](https://github.com/tania-herrera/gymnasio_crud/wiki/Preparación-del-entorno-de-desarrollo-en-macOS) complementan la preparación de cada sistema.

**Elige una de las dos opciones.** Ambas ejecutan la API en el puerto 8000. Comparten la preparación del apartado 2.1 y la primera prueba del apartado 3. Cada una conserva sus propios datos.

| Opción | Requisitos específicos |
| --- | --- |
| A · Ejecución local con SQLite | [uv](https://docs.astral.sh/uv/) para instalar Python 3.13 y las dependencias. SQLite viene con Python. |
| B · Docker Compose con MySQL 8.4 | Docker en ejecución, el complemento Compose y el puerto 8080 libre para phpMyAdmin. La imagen incluye Python y uv. |

### 2.1. Preparación común

Usa Bash o Zsh con Git y curl. Clona el proyecto en un directorio nuevo.

```bash
git --version
curl --version
git clone https://github.com/tania-herrera/gymnasio_crud.git
cd gymnasio_crud
git switch --detach b8f1f81e3806475bf1fd2fd68e9d3a73f1bab242
git rev-parse HEAD
test -e .env || cp .env.example .env
```

Comprueba que el identificador empieza por `b8f1f81`. Desde la raíz del repositorio, edita `.env` y sustituye `SECRET_KEY` por una clave aleatoria larga. Mantén este archivo fuera de Git.

### 2.2. Opción A · Ejecución local con Python, uv y SQLite

Deja `DB_HOST` comentado o vacío en `.env`. Los comandos de Django también fijan `DB_HOST=` para usar SQLite aunque la terminal tenga otro valor. Las credenciales de MySQL quedan sin uso.

```bash
uv --version
uv python install 3.13
uv python find 3.13
uv sync --project gym --locked --group dev --python 3.13
uv run --project gym python --version
uv run --project gym python -m django --version
uv run --project gym pytest --version
```

Verifica Python 3.13.x, Django 6.1.3 y pytest 9.2.0. La sincronización respeta `gym/uv.lock` y `uv run` gestiona el entorno sin activar `.venv` manualmente.

```bash
DB_HOST= uv run --project gym python gym/manage.py check
DB_HOST= uv run --project gym python gym/manage.py migrate
DB_HOST= uv run --project gym python gym/manage.py load_initial_groups
# Crea el administrador de forma interactiva en el primer arranque.
DB_HOST= uv run --project gym python gym/manage.py createsuperuser
DB_HOST= uv run --project gym python gym/manage.py runserver
```

Con el servidor en marcha, abre otra terminal en la raíz y pasa al apartado 3. En los siguientes arranques basta con repetir la orden `runserver` si la versión y la configuración siguen iguales.

### 2.3. Opción B · Ejecución con Docker Compose y MySQL

```bash
docker version
docker compose version
```

Comprueba que Docker muestra cliente y servidor. Usa un entorno aislado porque Compose publica los puertos de la API y de phpMyAdmin en las interfaces del equipo.

En `.env`, descomenta `DB_HOST=db` y conserva `DB_ENGINE=django.db.backends.mysql`, `MYSQL_VERSION=8.4` y `DB_PORT=3306`. Revisa `DB_NAME`, `DB_USER`, `DJANGO_SUPERUSER_USERNAME` y `DJANGO_SUPERUSER_EMAIL`. Sustituye `DB_PASSWORD`, `DB_ROOT_PASSWORD` y `DJANGO_SUPERUSER_PASSWORD` por contraseñas distintas. Los valores hexadecimales evitan que Compose interprete el carácter `$`.

```bash
docker compose config --quiet
```

Si la validación termina sin errores, arranca los servicios.

```bash
docker compose up -d --build
docker compose ps -a
```

Espera a que `db` figure como `healthy` y que `api` y `phpmyadmin` estén en ejecución. Puedes consultar el arranque con `docker compose logs --tail=50 api`.

La imagen sincroniza las dependencias con el grupo `mysql`. Al arrancar, `api` ejecuta las migraciones, carga los grupos e intenta crear el superusuario de Django. Si falta, revisa las variables y ejecuta `docker compose exec api uv run --no-sync python manage.py createsuperuser`.

```bash
docker compose exec api uv run --no-sync python manage.py migrate --check
docker compose exec api uv run --no-sync python manage.py shell -c \
  "from django.db import connection; c=connection.cursor(); c.execute('SELECT DATABASE(), VERSION()'); print(connection.vendor, c.fetchone()); c.close()"
```

Comprueba que no quedan migraciones pendientes y que la consulta devuelve `mysql`, el nombre de `DB_NAME` y una versión 8.4.x.

## 3. Datos iniciales y primera prueba

En ambas opciones, las migraciones crean las tablas y los permisos. `load_initial_groups` configura los grupos `Socios`, `Empleados` y `Administrador`. **Una instalación nueva empieza sin datos de negocio.**

```bash
curl -fsS -o /dev/null -w 'OpenAPI HTTP %{http_code}\n' http://127.0.0.1:8000/api/openapi.json
```

Espera HTTP 200. [OpenAPI](http://127.0.0.1:8000/api/openapi.json) describe la API y [Django Admin](http://127.0.0.1:8000/admin/) usa el superusuario de Django. Solo la opción B incluye [phpMyAdmin](http://127.0.0.1:8080/), que usa las credenciales de MySQL.

1. Abre [Swagger](http://127.0.0.1:8000/api/docs), selecciona `POST /api/auth/login` y pulsa **Try it out**. Introduce el usuario y la contraseña de Django y pulsa **Execute**.
2. Copia únicamente el valor de `access_token` en **Authorize**. Swagger añade el prefijo Bearer.
3. Ejecuta `GET /api/company/`. En una instalación limpia, HTTP 200 con `[]` confirma la consulta autenticada.
4. Para ensayar una contratación, crea con datos ficticios una empresa (`POST /api/company/`), una sede (`POST /api/venues/`), un plan (`POST /api/instalment-plans/`) y un socio (`POST /api/members/`), en ese orden. Usa los identificadores devueltos en cada paso. Formaliza con `POST /api/contracts` y consulta `GET /api/members/{member_id}/payments`.

[Vamos a encender y probar la API](https://github.com/tania-herrera/gymnasio_crud/wiki/Vamos-encender-y-probar-Api) ofrece ejemplos por operación. Sigue el esquema de Swagger de esta versión para los campos y las barras finales. [Demo de contrataciones y pagos](https://github.com/tania-herrera/gymnasio_crud/wiki/Demo‐Contrataciones‐Pagos) describe los escenarios de ensayo. Su precarga requiere adaptar la asociación entre empresa y sede. El repositorio no incluye una carga de datos de demostración lista para ejecutar ni un volcado de la sesión original.

### Detener la aplicación y conservar los datos

- **Opción A.** Pulsa Ctrl+C en la terminal de `runserver`. SQLite conserva la base en `data/db.sqlite3`.
- **Opción B.** Ejecuta `docker compose down` desde la raíz. El volumen `db_data` se conserva. Evita `-v`, que elimina los volúmenes del proyecto.

## 4. Pruebas y evidencias

En SQLite se comprobaron las migraciones, los grupos, el arranque, Swagger, OpenAPI, Django Admin y la consulta autenticada. Para MySQL 8.4.13, el [PR #66](https://github.com/tania-herrera/gymnasio_crud/pull/66) comunicó 437 pruebas aprobadas, 8 advertencias y una comprobación de concurrencia en una base aislada. Queda por verificar el recorrido completo con Swagger y la descarga de CSV en Docker sobre el commit entregado.

Con las dependencias locales del apartado 2.2 y el servidor detenido, ejecuta desde la raíz la suite de SQLite y las comprobaciones auxiliares.

```bash
DB_HOST= uv run --project gym pytest gym/tests -q
uv run --project gym python -m unittest discover -s scripts/tests
DB_HOST= uv run --project gym python gym/manage.py makemigrations --check --dry-run
```

La imagen de la API se construye sin las dependencias de desarrollo. Las pruebas de MySQL requieren una base aislada y el grupo `mysql` además de `dev`. Consulta [Pruebas y validación técnica](https://github.com/tania-herrera/gymnasio_crud/wiki/Pruebas-y-validación-técnica) para los entornos, resultados y límites de la cobertura.

- [Descargar la matriz de trazabilidad y el inventario de pruebas v1.0 (ZIP)](https://github.com/tania-herrera/gymnasio_crud/releases/download/docs-pruebas-v1.0/pruebas-y-evidencias-gymnasio-crud-v1.0.zip)

## 5. Organización y documentación

El equipo organizó el proyecto con Scrum, dividió el alcance en historias de usuario y revisó los cambios mediante ramas y pull requests hacia `develop` y `main`.

- [Tablero Kanban con historias de usuario](https://github.com/users/tania-herrera/projects/2/views/1)
- [Inicio de la Wiki](https://github.com/tania-herrera/gymnasio_crud/wiki) · [Propuesta funcional](https://github.com/tania-herrera/gymnasio_crud/wiki/Propuesta-funcional) · [Contexto y reglas de negocio](https://github.com/tania-herrera/gymnasio_crud/wiki/Contexto-de-negocio-y-reglas-funcionales)
- [Historias de usuario](https://github.com/tania-herrera/gymnasio_crud/wiki/Historias-de-usuario) · [Contratos de datos y API](https://github.com/tania-herrera/gymnasio_crud/wiki/Contratos-de-datos-y-API) · [Registro de decisiones](https://github.com/tania-herrera/gymnasio_crud/wiki/Registro-de-decisiones-del-proyecto)

## 6. Equipo y créditos

- **Daniel Zamorano** (`danigue10`)
- **Karen** (`Karenbats`)
- **Leonardo J. Caballero G.** (`macagua`)
- **Tania Herrera** (`tania-herrera`)
