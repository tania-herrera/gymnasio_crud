# US-21 · Plan técnico y de pruebas

> **Estado local (16/12/2026 sobre `origin/develop` `9255215`, actualizado desde `d7ea504`)** · Implementación local completa del servicio de dominio, repositorio ORM inyectable, esquemas y operación HTTP registrable (`POST /{contract_id}/cancellations`), revalidada sobre `9255215` con 59 pruebas unitarias/HTTP compartibles, regresión local de 229 pruebas y validación auxiliar externa (SQLite en memoria + concurrencia multihilo en SQLite temporal + compatibilidad con US-08, US-09, US-10, US-12/14, US-22 e Issue #38). **Archivos preparados para commit manual (sin commit, sin push, sin PR y sin montaje todavía en `gym/api/api.py`)** a la espera de los modelos definitivos de US-07 y de autorización expresa.
>
> **Historia:** [Issue #36 · [US-21] Cancelar una cuota](https://github.com/tania-herrera/gymnasio_crud/issues/36)
>
> **Rama local:** `feat/US-21-cancelar-cuota` (worktree aislado `../gymnasio-us21`, base actual `origin/develop` `9255215`; corte inicial documentado en `d7ea504`)

## 1. Objetivo y alcance

Permitir que una persona administradora cancele una contratación formalizada concreta registrando un único evento terminal `cancelled` en `CONTRACT_STATUS_HISTORY` con su marca temporal (`changed_at`) y motivo obligatorio (`observation`), preservando intactos la contratación, sus fechas originales de vigencia, sus pagos asociados, el historial previo de estados, el perfil del socio y el resto de contrataciones.

Fuera del alcance de US-21:

- Creación o migración de los modelos definitivos `Contract` y `ContractStatusHistory` (US-07, Issue #22).
- Modificación de `Payment` o devoluciones/reembolsos (fuera de alcance en CT-04 y CT-05).
- Baja de socios (US-22) o alteración automática de otras contrataciones.
- Generación del endpoint de informe CSV de cancelaciones (Issue #38); US-21 solo garantiza que los datos necesarios queden persistidos y consultables.
- Inserción automática de eventos `expired` (transición de ciclo de vida fuera de US-21).
- Introducción de una arquitectura global nueva de errores, permisos o tabla de idempotencia.

## 2. Fuentes consultadas, referencias y clasificación de estado

| Fuente | Referencia | Clasificación / estado | Uso en US-21 |
|---|---|---|---|
| Issue #36 (`gymnasio_crud`) | [Issue #36](https://github.com/tania-herrera/gymnasio_crud/issues/36) | Requisito funcional confirmado | Alcance, actor administrador, conservación de contratación y pagos, datos para CSV (#38). |
| Issue #38 (`gymnasio_crud`) | [Issue #38](https://github.com/tania-herrera/gymnasio_crud/issues/38) | Requisito funcional confirmado | Campos mínimos esperados para el futuro CSV de cancelaciones. |
| Contratos de datos y API | WikiSync PR #36 (`docs/pr50-person-user-member-impact`) | Copia de trabajo (CT-03 a CT-06 iguales a publicados) | Reglas de CT-03, CT-04, CT-05, CT-06 y ruta propuesta `POST /contracts/{contract_id}/cancellations`. |
| Diagrama ER y Registro de decisiones | WikiSync PR #36 | Copia de trabajo / decisiones DEC-001 a DEC-016 | Estructura `CONTRACT`, `CONTRACT_STATUS_HISTORY` y `PAYMENT`; ausencia de campo `status` o campos de cancelación en `CONTRACT`. |
| Historias de usuario | WikiSync PR #24 (`docs/align-us02-us07-us08-contracts`) | Copia de trabajo (PR abierto) | Contraste de redacción US-21 y relaciones con US-12, US-14 y US-22. |
| Propuestas técnicas transversales | WikiSync PR #33 (`docs/propuestas-tecnicas-transversales`) | Propuestas pendientes (PTEC-001 a PTEC-005, no aprobadas) | Referencia para esquemas, fechas ISO 8601, idempotencia, códigos HTTP, `500` seguro y compatibilidad. |
| Skill de desarrollo de historias | WikiSync PR #32 (`docs/desarrollo-historias-gymnasio-crud`) | Propuesta en validación | Flujo de trabajo, TDD, aislamiento de auxiliares, validación y handoff. |
| Procedimiento y plantilla de contexto | WikiSync PR #38 (`docs/ai-attribution-historical-sources`) | Copia de trabajo (PR abierto) | Trazabilidad de fuentes y plantilla de contexto. |
| Guía de entorno y estado del proyecto | WikiSync PR #39 (`docs/actualizacion-entorno-y-estado-20261216`) | Copia de trabajo (PR abierto) | Uso de `uv run`, SQLite/MySQL y estado reciente de integraciones. |
| Código integrado en `develop` | `origin/develop` `9255215` (16/12/2026; corte anterior `d7ea504`) | Convención implementada en `develop` | `ContractStatus` (PR #55), US-08 (PR #56), US-09 (PR #54), US-10 (PR #60), US-14 (PR #44), US-22 (PR #43), selector pytest (PR #58), migración reconciliada `0001` (PR #59 + `7d6020d`) e i18n de `Person`/`Member` con migración `0002` (`9255215`). |
| Trabajo local de US-07 | Worktree `../gymnasio-us07` (`feat/US-07-formalizar-contratacion`, sin integrar) | Dependencia no disponible en `develop` (solo lectura) | Verificación de nombres de campos y restricciones de `Contract` y `ContractStatusHistory` sin modificar archivos ajenos. |

## 3. Requisitos funcionales y criterios de aceptación (CT-03 / CT-05)

1. La cancelación se representa exclusivamente mediante una nueva fila en `CONTRACT_STATUS_HISTORY` con `contract_id`, `status = ContractStatus.CANCELLED`, `changed_at` (fecha-hora con zona horaria asignada por el servidor) y `observation` obligatoria.
2. No se añaden campos de estado ni de cancelación a `CONTRACT`, ni una entidad adicional de cancelaciones.
3. Solo puede cancelarse una contratación formalizada en estado actual `pending_start` o `active` dentro de su vigencia (`now < end_date`, siendo `end_date` límite exclusivo según CT-03 §4.5.6).
4. `pending_payment` es un estado transitorio de formalización y no admite cancelación independiente (`409 Conflict`).
5. Una contratación vencida —tanto por último evento `expired` como por haber alcanzado `end_date`— no puede cancelarse retroactivamente (`409 Conflict`) y no genera escrituras `expired` no solicitadas.
6. Una contratación `cancelled` conserva ese estado de forma terminal aunque se supere `end_date`:
   - Un reintento equivalente (mismo motivo tras `strip()`) devuelve el evento de cancelación original (`200 OK`) sin modificar `id`, `changed_at` ni `observation` ni insertar nuevas filas.
   - Un reintento con un motivo incompatible devuelve conflicto (`409 Conflict`) y conserva el evento original.
7. El motivo (`observation`) es obligatorio, no vacío ni compuesto solo por espacios; los motivos de CT-05 son orientativos, no un ENUM cerrado.
8. Se conservan sin cambios las fechas originales (`start_date`, `end_date`), relaciones (`member`, `instalment_plan`, `venue`), pagos (`PAYMENT`), eventos históricos anteriores, el perfil del socio (`Member`, `Person`) y sus demás contrataciones.
9. No se admiten nuevos pagos sobre una contratación cancelada ni se reactiva la contratación.
10. Una contratación cancelada deja de habilitar el acceso en US-12/US-14 y conserva sus datos consultables por US-09, US-10 y el futuro informe CSV de Issue #38.

## 4. Decisiones técnicas y justificación

### 4.1. Arquitectura por capas de mínima complejidad

Se adopta la separación ya presente en `develop` (US-08, US-09 y US-10), sin capas ni abstracciones redundantes:

- **Servicio (`gym/api/services/contract_cancellation_service.py`):** concentra las reglas de negocio de CT-03/CT-05, validación de dominio (`contract_id`, `observation`, `now` con zona horaria), evaluación de estado y vigencia, idempotencia de reintentos y recuperación ante señal concurrente `DuplicateCancellationError`. Opera sobre protocolos tipados (`ContractCancellationStore`).
- **Repositorio (`gym/api/repositories/contract_cancellation_repository.py`):** `DjangoContractCancellationStore` recibe `contract_model` y `history_model` inyectados (mismo patrón de integración diferida que US-08, US-09 y US-10), abre `transaction.atomic()`, bloquea la fila padre mediante `contract_model.objects.select_for_update().filter(pk=contract_id).first()`, consulta el último evento con `order_by("-changed_at", "-pk")` (idéntico criterio de desempate que US-09 y US-14) y crea el evento con `status=ContractStatus.CANCELLED`.
- **Esquemas (`gym/api/schemas/contract_cancellations.py`):** `ContractCancellationIn` valida y normaliza `observation.strip()`; `ContractCancellationEventOut` hereda directamente de `ContractCancellationOut` (US-09), exponiendo `id`, `contract_id`, `status="cancelled"`, `changed_at` (`AwareDatetime`) y `observation`.
- **Router (`gym/api/routers/contract_cancellations.py`):** `register_contract_cancellations(router, contract_model, history_model, *, can_cancel=is_admin_operator, ...)` registra `POST /{contract_id}/cancellations` para montar bajo `/contracts` al integrar US-07.

### 4.2. Contrato HTTP, autorización y OpenAPI

- **Método y ruta:** `POST /contracts/{contract_id}/cancellations` (bajo prefijo `/api` → `/api/contracts/{contract_id}/cancellations`).
- **Identificador:** `contract_id: int = Path(..., gt=0)` (`422` si es `<= 0` o no entero).
- **Autenticación y autorización del actor administrador:** hereda `JWTAuth` de la API y valida `request.auth` (`401`) y `can_cancel(request.auth)` (`403`) **antes** de consultar la contratación (siguiendo US-10 para evitar enumeración). Como política por defecto sin introducir un sistema global nuevo, `is_admin_operator` comprueba `user.is_active and (user.is_staff or user.is_superuser)`; puede sustituirse por la política común de permisos al integrarse cuando el equipo la defina.
- **Códigos HTTP documentados explícitamente en OpenAPI:**

| Código | Situación |
|---|---|
| `201 Created` | Primera cancelación aplicada; se devuelve el nuevo evento `CONTRACT_STATUS_HISTORY`. |
| `200 OK` | Reintento idempotente equivalente sobre contratación ya cancelada; devuelve el evento original (mismo patrón `201`/`200` que `POST /members`). |
| `401 Unauthorized` | Sin autenticación JWT válida. |
| `403 Forbidden` | Usuario autenticado sin permiso de administrador. |
| `404 Not Found` | La contratación no existe. |
| `409 Conflict` | Estado `pending_payment`, contratación vencida (`expired` o `now >= end_date`), o reintento con `observation` distinta a la original. |
| `422 Unprocessable Entity` | `contract_id` inválido o `observation` ausente, vacía o solo espacios (validación nativa de Django Ninja). |
| `500 Internal Server Error` | Inconsistencia interna de datos (historial vacío, estado no canónico, fechas inválidas o evento cancelado corrupto); devuelve `{"detail": "Internal server error"}` y registra solo `contract_id` y código/tipo de error (sin exponer `observation` ni datos personales, siguiendo US-09 y US-10). |

### 4.3. Idempotencia, concurrencia y atomicidad

No se añaden columnas, tablas ni cabeceras `Idempotency-Key`, ya que una contratación admite como máximo una cancelación terminal y el criterio natural `(contract_id, status=cancelled, observation)` más el control transaccional cubren el contrato CT-05:

1. **Idempotencia del servicio:** comprobación del último evento; si ya es `cancelled`, se compara `observation.strip()` (incluso si ya pasó `end_date`) devolviendo `created=False` con el evento original o lanzando `CancellationConflictError`.
2. **Concurrencia y atomicidad en base de datos:** toda la operación se ejecuta en `transaction.atomic()` bloqueando `Contract` con `select_for_update()`. En MySQL InnoDB esto serializa las transacciones concurrentes por contrato. Si una restricción única parcial o de BD dispara `IntegrityError` durante la inserción, el repositorio utiliza un savepoint (`transaction.atomic()`), verifica si el último estado ya es `cancelled` y traduce la carrera a `DuplicateCancellationError`, que el servicio resuelve idempotente o conflictivamente.
3. **Diferencia comprobada SQLite vs MySQL:** en SQLite, Django ignora `select_for_update()` (`has_select_for_update = False`) y con `BEGIN DEFERRED` dos hilos simultáneos que leen y luego insertan producen `OperationalError: database is locked`. Con SQLite en modo `IMMEDIATE` + WAL (equivalente al bloqueo al inicio de la transacción), la prueba multihilo valida la serialización completa sin duplicados. La validación específica de `SELECT ... FOR UPDATE` sobre MySQL InnoDB queda identificada como comprobación de integración/Docker (sujeta a plan de aislamiento y autorización).

### 4.4. Coordinación de vigencia con CT-03

Si una contratación conserva como último evento `active` o `pending_start` pero `now >= contract.end_date`, US-21 rechaza la cancelación con `409 Conflict` para impedir cancelaciones retroactivas, **sin insertar un evento `expired` en el historial**. La transición automática a `expired` corresponde al coordinador del ciclo de vida de contrataciones, evitando que US-21 produzca escrituras fuera de su responsabilidad.

## 5. Componentes existentes reutilizados

- `api.models.contract_status.ContractStatus` y `contract_status_constraint` (PR #55).
- `api.schemas.member_contracts.ContractCancellationOut` (US-09, PR #54).
- `api.routers.member_contracts.register_member_contracts` (validación cruzada US-09).
- `api.routers.member_payments.register_member_payments` (validación cruzada US-10, PR #60).
- `api.services.payment_service.register_payment` y `api.repositories.payment_repository.DjangoPaymentStore` (validación cruzada US-08, PR #56).
- `api.routers.access_control._evaluate_access_eligibility` (validación cruzada US-12/US-14, PR #44).
- `api.auth.JWTAuth` y `_create_token`.
- `scripts/check_pytest_selection.py` (PR #58).

## 6. Dependencias y pendientes de integración

| Dependencia | Estado en `develop` (`9255215`) | Pendiente para integración definitiva |
|---|---|---|
| `Contract` y `ContractStatusHistory` (US-07, Issue #22) | No integrados (WIP local en `../gymnasio-us07`) | Montar un router `/contracts` en `gym/api/api.py` registrando `register_contract_cancellations(contracts_router, Contract, ContractStatusHistory)`. |
| Política transversal de permisos de administrador | No definida en Diseño técnico | Confirmar si se mantiene `is_admin_operator` (`is_active` + `is_staff`/`is_superuser`) o se inyecta una política común de grupos/perfiles `Employee`. |
| Validación integrada en MySQL / Docker | No ejecutada (requiere plan previo y autorización) | Verificar `SELECT ... FOR UPDATE` en InnoDB con los modelos definitivos y migraciones aplicadas desde cero. |
| Pruebas manuales Swagger y CI remota | Pendientes tras commit/push/PR autorizados | Comprobar ejecución manual en `/api/docs` y run de GitHub Actions del commit publicado. |

## 7. Archivos creados (alcance local, sin commit)

### Compartibles en worktree `../gymnasio-us21` (rama `feat/US-21-cancelar-cuota`)

- `gym/api/services/contract_cancellation_service.py`
- `gym/api/repositories/contract_cancellation_repository.py`
- `gym/api/schemas/contract_cancellations.py`
- `gym/api/routers/contract_cancellations.py`
- `gym/tests/test_contract_cancellation_service.py`
- `gym/tests/test_contract_cancellation_repository.py`
- `gym/tests/test_contract_cancellations.py`
- `docs/us21/PLAN-TECNICO-Y-PRUEBAS.md`

### Auxiliares exclusivamente locales fuera del repositorio Git (`../gymnasio-us21-local/`)

- `../gymnasio-us21-local/probe_us21_orm_http.py` (sonda auxiliar ORM/HTTP/concurrencia/compatibilidad; no rastreada por Git ni descubierta por pytest)
- `../gymnasio-us21-local/evidencias/aux_probe.log` (registro histórico de ejecución sobre `d7ea504`)
- `../gymnasio-us21-local/evidencias/d7ea504-pre-publicacion/SHA256SUMS` y `us21-files.tar.gz` (respaldo e integridad histórica previa al fast-forward)
- `../gymnasio-us21-local/evidencias/9255215-validacion-final/` (registros detallados de revalidación y manifiesto `SHA256SUMS` final sobre `9255215`)

## 8. Matriz de casos de prueba (T21-01 a T21-19)

| ID | Escenario | Capas ejecutadas | Resultado |
|---|---|---|---|
| T21-01 | Cancelación en `pending_start` | Servicio, HTTP auxiliar, ORM auxiliar SQLite | Aprobado (`201`, 1 evento `cancelled`) |
| T21-02 | Cancelación en `active` | Servicio, HTTP auxiliar, ORM auxiliar SQLite | Aprobado (`201`, 1 evento `cancelled`) |
| T21-03 | Contratación inexistente | Servicio, HTTP auxiliar, ORM auxiliar SQLite | Aprobado (`404`) |
| T21-04 | Cancelación en `pending_payment` | Servicio, HTTP auxiliar, ORM auxiliar SQLite | Aprobado (`409`, sin escrituras) |
| T21-05 | Contratación vencida (`expired` y límite `now >= end_date`) | Servicio, HTTP auxiliar, ORM auxiliar SQLite | Aprobado (`409`, sin insertar `expired`) |
| T21-06 | Repetición equivalente (incl. tras `end_date` y espacios) | Servicio, HTTP auxiliar, ORM auxiliar SQLite | Aprobado (`200`, evento original intacto) |
| T21-07 | Repetición incompatible con motivo original | Servicio, HTTP auxiliar, ORM auxiliar SQLite | Aprobado (`409`, evento original intacto) |
| T21-08 | Motivo ausente, vacío, espacios o `contract_id` inválido | Esquema, Servicio, HTTP auxiliar, ORM auxiliar | Aprobado (`422` / `InvalidCancellationDataError`) |
| T21-09 | Conservación de fecha y observación originales | Servicio, HTTP auxiliar, ORM auxiliar SQLite | Aprobado (`id`, `changed_at`, `observation` idénticos) |
| T21-10 | Conservación de contratación, relaciones, fechas, pagos e historial | ORM auxiliar SQLite (instantánea antes/después) | Aprobado |
| T21-11 | Ausencia de cambios en socio y otras contrataciones | ORM auxiliar SQLite | Aprobado (`Member.status`, `Person.status` y otro contrato intactos) |
| T21-12 | Rechazo de nuevos pagos después de cancelar (US-08 real) | ORM auxiliar + `register_payment` / `DjangoPaymentStore` | Aprobado (0 pagos nuevos; ver nota de coordinación US-08 en §10) |
| T21-13 | Rollback ante error de persistencia | Servicio + ORM auxiliar SQLite (`transaction.atomic`) | Aprobado (0 filas parciales) |
| T21-14 | Cancelaciones concurrentes | Servicio (`DuplicateCancellationError`), Repositorio (`select_for_update`), SQLite temporal multihilo (`IMMEDIATE` + WAL + índice único parcial auxiliar) | Aprobado (1 único evento `cancelled`; pendiente MySQL InnoDB real) |
| T21-15 | Consulta posterior mediante US-09 real | ORM/HTTP auxiliar + `register_member_contracts` | Aprobado (`current_status="cancelled"`, `cancellation` y `payment` íntegros) |
| T21-16 | Conservación del historial de pagos en US-10 real (JSON + CSV) | ORM/HTTP auxiliar + `register_member_payments` | Aprobado (pago presente en JSON y CSV) |
| T21-17 | Efecto sobre elegibilidad de acceso (US-12 / US-14 real) | ORM auxiliar + `_evaluate_access_eligibility` | Aprobado (`allowed` antes → `denied` tras cancelar) |
| T21-18 | Autenticación JWT, permisos admin, `500` seguro y OpenAPI | HTTP auxiliar + JWT real sobre `NinjaAPI(auth=JWTAuth())` | Aprobado (`401`, `403`, `500` sin fugas, OpenAPI completo) |
| T21-19 | Disponibilidad de datos para futuro CSV de cancelaciones (#38) | Consulta ORM auxiliar (`Contract` + `Member` + `InstalmentPlan` + `ContractStatusHistory`) | Aprobado (todos los campos disponibles sin duplicar exportación CSV) |

## 9. Evidencias de comandos y validaciones ejecutadas (16/12/2026)

### 9.1. Corte histórico inicial sobre `d7ea504` (conservado sin modificar)

Entorno: Linux WSL2 (`6.18.58.1-microsoft-standard-WSL2`), Python `3.13.18`, `uv 0.13.12`, Django `6.1.3`, Django Ninja `1.8.0`, worktree `/mnt/c/Users/TH/Proyectos/Bootcamp-IA/gymnasio.py/gymnasio-us21` en commit base `d7ea504`, `SECRET_KEY` temporal en proceso (sin `.env` en worktree), `DEBUG=False`, `DB_HOST` ausente.

1. **Línea base (antes de escribir código US-21):**
   - `uv run --project gym python gym/manage.py check` → `System check identified no issues (0 silenced).`
   - `uv run --project gym python scripts/check_pytest_selection.py --run` → `170 passed` (67.39s).
2. **Ciclo TDD rojo:**
   - `uv run --project gym python -m pytest -q gym/tests/test_contract_cancellation_service.py gym/tests/test_contract_cancellation_repository.py gym/tests/test_contract_cancellations.py` → `3 errors during collection` (`ModuleNotFoundError` de los módulos todavía inexistentes).
3. **Ciclo TDD verde (pruebas específicas US-21):**
   - `uv run --no-sync --project gym python -m pytest -q gym/tests/test_contract_cancellation_service.py gym/tests/test_contract_cancellation_repository.py gym/tests/test_contract_cancellations.py` → **`59 passed in 0.85s`** (0 advertencias).
4. **Sonda auxiliar externa (ORM + HTTP + JWT + concurrencia + compatibilidad):**
   - `uv run --no-sync --project gym python ../gymnasio-us21-local/probe_us21_orm_http.py` → **`[ALL PASS]`** en los 19 escenarios. Motor/base verificados explícitamente con `PRAGMA database_list` → `[(0, 'main', '')]` (SQLite en memoria) y archivo temporal aislado en `tempfile.TemporaryDirectory` para concurrencia multihilo. Evidencia guardada en `../gymnasio-us21-local/evidencias/aux_probe.log`.
5. **Recopilación de pruebas y exclusión de auxiliares:**
   - `uv run --no-sync --project gym python -m pytest --collect-only -q gym/tests/` → **`229 tests collected in 0.69s`** (170 base + 59 US-21; 0 auxiliares descubiertos).
6. **Regresión completa compartida:**
   - `uv run --no-sync --project gym python -m pytest -q gym/tests/` → **`229 passed, 8 warnings in 62.61s`** (las 8 advertencias son preexistentes de `test_instalment_plans.py`; 0 advertencias en US-21).
7. **Django, migraciones, selector automático PR #58, Ruff y pre-commit:**
   - `manage.py check` → `System check identified no issues (0 silenced).`
   - `manage.py makemigrations --check --dry-run` → `No changes detected`
   - `MigrationLoader(None).detect_conflicts()` → `{}`; `leaf_nodes('api')` → `[('api', '0001_initial')]` (conflicto previo resuelto por PR #59 + `7d6020d`).
   - `scripts/check_pytest_selection.py` → salida `0`; `pytest -q scripts/tests/test_check_pytest_selection.py` → `12 passed, 3 subtests passed in 0.50s`.
   - `pre-commit run ruff`, `ruff-format`, `trailing-whitespace`, `end-of-file-fixer`, `debug-statements` sobre los archivos US-21 y `check-pytest-selection --all-files` → **Passed**.

### 9.2. Revalidación final sobre `9255215` (sincronizado con `origin/develop`)

**Impacto de los cambios incorporados desde `develop` (`d7ea504..9255215`):** el commit `9255215` (*fix: Fixed the i18n support for Person and Member models*) actualiza metadatos de internacionalización (`verbose_name` y `Meta.verbose_name`/`verbose_name_plural`) en `gym/api/models/person.py`, `gym/api/models/member.py` y `locale/es/LC_MESSAGES/django.po`, incorporando la migración `0002_alter_member_options_alter_person_options_and_more.py`. No modifica columnas, tipos, claves foráneas ni restricciones de negocio; impacto funcional y estructural sobre US-21 nulo.

**Comprobaciones previas e integridad:**
- `git fetch origin` → `HEAD...origin/develop` = `0 0` (sin nuevos avances remotos).
- `sha256sum -c ../gymnasio-us21-local/evidencias/d7ea504-pre-publicacion/SHA256SUMS` → **8/8 OK**.
- Revisión completa de los 4 módulos de producción, 3 archivos de pruebas y este plan: 0 defectos detectados.

**Revalidación ejecutada sobre `9255215`** (`env -u DB_HOST`, `SECRET_KEY` temporal en proceso de ≥32 bytes, `DEBUG=False`, SQLite aislado; registros literales en `../gymnasio-us21-local/evidencias/9255215-validacion-final/`):

1. **Base de datos efectiva, grafo de migraciones y Django checks (`db_and_migrations.log`, salida `0`):**
   - `DB_HOST_set: False`, `vendor: sqlite`, `engine: django.db.backends.sqlite3`.
   - `MigrationLoader(None).detect_conflicts()` → `{}`; `api_leaves` → `[('api', '0002_alter_member_options_alter_person_options_and_more')]`.
   - `manage.py check` → `System check identified no issues (0 silenced).`
   - `manage.py makemigrations --check --dry-run` → `No changes detected`.
2. **Suites específicas US-21 (`us21_unit_tests.log`, salida `0`):**
   - `pytest -v gym/tests/test_contract_cancellation_service.py gym/tests/test_contract_cancellation_repository.py gym/tests/test_contract_cancellations.py` → **`59 passed in 1.08s`** (0 fallidas, 0 advertencias).
3. **Sonda auxiliar externa ORM/HTTP/concurrencia/compatibilidad (`aux_probe_9255215.log`, salida `0`):**
   - `uv run --no-sync --project gym python ../gymnasio-us21-local/probe_us21_orm_http.py` → **`[ALL PASS]`** en los 19 escenarios con `PRAGMA database_list == [(0, 'main', '')]` (SQLite en memoria) y SQLite temporal aislado (`IMMEDIATE` + WAL) aplicando hasta `api.0002`.
4. **Colección completa y regresión del proyecto (`pytest_collect.log`, `full_regression.log`, salida `0`):**
   - `pytest --collect-only -q gym/tests/` → **`229 tests collected in 1.16s`** (170 base + 59 US-21; 0 auxiliares descubiertos).
   - `pytest -q gym/tests/` → **`229 passed, 8 warnings in 61.67s`** (0 fallidas; 8 advertencias preexistentes en `test_instalment_plans.py`, 0 advertencias en US-21).
5. **Selector automático PR #58 (`selector_tests.log`, salida `0`):**
   - `scripts/check_pytest_selection.py` → salida `0`; `pytest -q scripts/tests/test_check_pytest_selection.py` → **`12 passed, 3 subtests passed in 0.58s`**.
   - Verificación post-staging prevista en el índice Git para confirmar descubrimiento automático de los 3 archivos nuevos de US-21 y ejecución de `pytest-fast` sin modificar `.pre-commit-config.yaml`.
6. **Ruff y hooks de higiene pre-commit (salida `0`):**
   - `ruff`, `ruff-format`, `trailing-whitespace`, `end-of-file-fixer` y `debug-statements` → **Passed** sobre los archivos de US-21.

### Limitaciones explícitas de estas evidencias

- Las pruebas ORM/HTTP/concurrencia de `probe_us21_orm_http.py` usan modelos auxiliares `AuxContract`, `AuxContractStatusHistory` y `AuxPayment` sobre SQLite, no los modelos definitivos de US-07 ni MySQL en Docker.
- La ruta `POST /api/contracts/{contract_id}/cancellations` aún no está montada en `gym/api/api.py` (bloqueado por integración de US-07).
- No se han ejecutado CI remota en GitHub Actions ni pruebas manuales en Swagger.

## 10. Compatibilidad con otras historias y propuestas para PTEC-005

> **Aviso:** los puntos siguientes son **observaciones y propuestas opcionales para PTEC-005**, no acuerdos aprobados del equipo ni peticiones de retrabajo sobre historias ya avanzadas.

| Historia / componente | Observación de compatibilidad / recomendación opcional para PTEC-005 | Estado |
|---|---|---|
| **US-07 (`ContractStatusHistory`)** | Compatibilidad verificada en solo lectura con el WIP local de `../gymnasio-us07` (`contract`, `status`, `changed_at`, `observation`, `contract_status_constraint()`, `contract_cancelled_requires_observation`). Como mejora opcional futura: valorar si `observation` en BD debe impedir cadenas solo de espacios y documentar la estrategia de bloqueo/unicidad en MySQL InnoDB (`SELECT ... FOR UPDATE` sobre `Contract` ya implementado en US-21). | Propuesta opcional, sin requerir cambios previos en US-07. |
| **US-08 (`payment_service.py`)** | En `register_payment`, la comprobación de pago existente (`payment_store.get_by_contract_id`) se evalúa antes que `current_status != PENDING_PAYMENT`. Tras cancelar con US-21: sin pago previo lanza `PaymentNotAllowedError`; con pago previo e importe distinto lanza `PaymentConflictError`; con pago previo y el mismo importe exacto devuelve el pago existente (0 pagos nuevos creados). Conviene contrastar al integrar US-07/US-08/US-21 si ese tercer caso debe mantenerse como respuesta idempotente o rechazarse explícitamente con `PaymentNotAllowedError` al estar `cancelled`. | Observación de coordinación; US-08 no se modifica. |
| **Ciclo de vida (`expired` por fechas)** | Cuando `now >= contract.end_date` y el último evento sigue en `active`/`pending_start`, US-21 rechaza la cancelación (`409`) sin insertar `expired`. Conviene coordinar en PTEC-005 qué componente o tarea del ciclo de vida registra las transiciones a `active` y `expired` para mantener coherencia con US-09 y US-14. | Pendiente de definición transversal. |
| **US-09 / US-10 / US-12-14 / US-22 / #38** | Compatibilidad comprobada en sonda auxiliar sin cambios necesarios: US-09 lee `ContractCancellationOut`, US-10 conserva pagos en JSON y CSV, US-14 deniega acceso de contratos cancelados, US-22 queda desacoplada de US-21 y los datos requeridos para el futuro CSV de Issue #38 son directamente consultables. | Validado con modelos auxiliares; revalidar tras integrar US-07. |
