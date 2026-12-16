# US-09 · Plan técnico y de pruebas

> **Estado** · Contrato de trabajo autorizado para US-09 el 16/12/2026. Consulta ORM y operación HTTP verificadas con modelos auxiliares. Registro en producción pendiente.
> **Historia:** [Issue #24 · Consultar el estado de las cuotas de un socio](https://github.com/tania-herrera/gymnasio_crud/issues/24)
> **Rama:** `feat/US-09-consultar-contrataciones`
> **Base de la rama:** `develop`, commit `18457fa68f21686ed94cb2ebef8d934ae462cc7b` (consulta del 15/12/2026).

## Entorno de trabajo

- **Sistema operativo local:** Ubuntu (Linux).
- **Terminal/shell:** Bash.
- Las instrucciones y comandos locales de este plan deben utilizar sintaxis Bash/Ubuntu. No asumir PowerShell.
- Este dato describe el equipo de trabajo; no determina el sistema operativo de los contenedores ni el entorno de CI. Las versiones concretas de herramientas se anotarán solo después de verificarlas.

## 1. Objetivo

Preparar el análisis técnico y la estrategia de pruebas de US-09 para implementar una consulta de solo lectura que devuelva las contrataciones de un socio, su plan, vigencia, estado actual y pago asociado, de acuerdo con la Issue #24 y los contratos compartidos.

Este documento registra el trabajo específico de la historia. No sustituye la Issue, el Diagrama ER, Contratos de datos y API ni Diseño técnico.

## 2. Fuentes consultadas y jerarquía

1. **Issue #24:** alcance y criterios de aceptación vigentes.
2. **Wiki del proyecto en `gymnasio-wiki-sync`, rama `main`:** contratos CT-03, CT-04 y CT-05, Diagrama ER y Registro de decisiones.
3. **Repositorio `gymnasio_crud`, rama `develop`:** estructura real del backend y convenciones existentes.
4. **Rama de US-08:** referencia de trabajo separada; sus cambios no se consideran integrados en `develop`.
5. **ZIP local de pruebas US-08:** referencia para preparar pruebas auxiliares locales; no se incorporan sus modelos ni datos a esta rama.

La documentación de la Wiki es la referencia funcional y de datos; el código de `develop` es la referencia de implementación integrada. Una rama abierta no equivale a una funcionalidad integrada.

## 3. Contrato funcional aplicable

- El socio se identifica mediante `MEMBER.id`.
- Las contrataciones se obtienen mediante `CONTRACT.member_id`.
- El plan se obtiene mediante `CONTRACT.instalment_plan_id` → `INSTALMENT_PLAN.id`.
- El pago se obtiene mediante `PAYMENT.contract_id` → `CONTRACT.id`; CT-04 establece como máximo un pago por contratación.
- El estado actual procede del evento más reciente de `CONTRACT_STATUS_HISTORY`.
- `CONTRACT` no debe incorporar un campo `status`.
- La fecha de formalización se obtiene de `PAYMENT.payment_date`, cuando exista el pago confirmado.
- La vigencia procede de `CONTRACT.start_date` y `CONTRACT.end_date`.
- Para una contratación cancelada se consulta la fecha y observación del evento `cancelled`.
- Si el socio existe y no tiene contrataciones, la respuesta será una colección vacía.
- La paginación debe admitir 10 registros por página.
- La operación no crea ni modifica datos, no registra pagos, no cancela contratos ni ejecuta transiciones de estado.
- Repetir la consulta no debe producir efectos secundarios. Se verificará la idempotencia propia de una operación GET de solo lectura.

### Tratamiento de `pending_payment`

Conforme a CT-03, es un estado inicial transitorio durante la formalización. Puede conservarse como primer evento histórico de una contratación confirmada, pero no es su estado actual. Si la formalización no se confirma, la transacción se revierte. US-09 debe obtener el estado actual del último evento histórico y no mostrar `pending_payment` como estado actual de una contratación formalizada.

## 4. Estado técnico observado en la base de trabajo

Consulta de `develop` del 15/12/2026:

- Backend Django + Django Ninja.
- La API se configura en `gym/api/api.py` y utiliza autenticación JWT.
- La API registra routers de autenticación, compañías y sedes.
- La estructura existente separa `gym/api/routers/`, `gym/api/schemas/` y `gym/api/models/`.
- Se revisaron como ejemplos el router de sedes, sus esquemas y las pruebas con `ninja.testing.TestClient`.
- En el árbol de `develop` consultado todavía no aparecen modelos ni routers de socios, contrataciones o historial de estados.

La rama `feat/us-08-register-payment` existe, pero no está integrada en `develop`. En esa rama, el archivo `gym/api/models.py` consultado está vacío; el servicio y repositorio de pago trabajan con interfaces y un modelo inyectado. Por tanto, no se presupone que US-08 aporte ya los modelos compartidos que necesita US-09.

**Consecuencia:** podemos preparar el diseño y los escenarios ahora. La implementación ORM definitiva y las pruebas de integración contra los modelos del proyecto deben ajustarse cuando los modelos reales estén disponibles en la rama de trabajo o se integre el contrato correspondiente. Esto no impide avanzar con datos auxiliares locales.

## 5. Contrato técnico de US-09

La fotografía del apartado 4 es histórica. El merge local 0ed55f5 incluye 9a4e740 con Member y el listado de socios. Reutilizar el router, JWT, validación y paginador existentes para minimizar el impacto. Evitar capas, dependencias y cambios globales. Las decisiones siguientes se limitan a US-09. El PR #33 de WikiSync propone convenciones de respuesta, fechas, idempotencia y errores que siguen pendientes de acuerdo transversal.

### 5.1. Operación y contrato HTTP

- La ruta funcional `GET /members/{member_id}/contracts` toma el prefijo de `config/urls.py`. Registrar `GET /api/members/{member_id}/contracts` sin cuerpo en el router de socios al integrar los modelos definitivos.
- Heredar JWT. Antes de consultar los datos, validar con Django Ninja y Pydantic el identificador entero positivo `member_id` y los parámetros `limit` y `offset`. Comprobar que el socio existe antes de consultar sus contratos. Sin roles nuevos ni filtro implícito por socio activo.
- Filtrar por member_id y ordenar por id ascendente como el listado de socios. Usar `@paginate(LimitOffsetPagination, max_limit=10)`. Los parámetros opcionales son limit (entero positivo) y offset (entero desde 0, predeterminado 0).
- Tamaño efectivo predeterminado y máximo de 10. Se respetan límites menores y los superiores se reducen automáticamente a 10. items contiene la página y count el total del socio antes del corte, incluso fuera de rango.
- Documentar en OpenAPI el recorte, orden, autenticación, respuesta y errores. El esquema auxiliar muestra limit=100 antes del recorte, sin máximo de entrada. Mantener el comportamiento nativo sin paginador personalizado.

| Código | Situación |
|---|---|
| 200 | Consulta correcta, tanto si hay contrataciones como si la colección está vacía. |
| 401 | Falta autenticación válida, conforme a la configuración JWT. |
| 404 | El socio solicitado no existe. |
| 422 | El identificador o los parámetros no superan la validación de entrada de Django Ninja. |
| 403 | Solo si se define e implementa una restricción de permisos específica para esta operación. |
| 500 | Inconsistencia interna que impide construir la respuesta, como historial sin estado actual válido. |

Conservar `detail` de Ninja. Para 401 se espera "Unauthorized", para 404 "Member not found" y para 422 la lista de errores con ubicación del parámetro. El socio existente sin contratos recibe `{"items":[],"count":0}`.

### 5.2. Consulta y composición de datos

La consulta tendrá que relacionar socio, contratación, plan, pago e historial de estados. El estado actual se resolverá a partir del evento más reciente de cada contratación. Para la cancelación se recuperará el evento `cancelled` y su observación.

Se revisará la consulta ORM para evitar consultas repetidas innecesarias y duplicación de contrataciones por relaciones de uno-a-muchos. La técnica concreta (por ejemplo, `select_related`, `prefetch_related`, subconsultas o composición en Python) se elegirá después de inspeccionar los modelos reales y medir la consulta; no se impone aquí una arquitectura adicional.

No se presupone que US-09 necesite un servicio o repositorio propio. Se seguirá la organización observada en el código integrado en `develop` y en los PR revisados que correspondan a dependencias de esta historia. Un PR abierto puede aportar una referencia de implementación, pero no se tratará como funcionalidad integrada ni como convención definitiva hasta comprobar su estado y contenido.

Seleccionar el evento por changed_at descendente y, en empate, id descendente tras confirmar las claves reales. No recalcular fechas ni estados. Recuperar la cancelación del evento correspondiente. No ocultar filas inconsistentes.

### 5.3. Forma de la respuesta

Los esquemas propios de US-09 describen cada elemento. Ninja aporta la envoltura paginada compatible con socios.

```json
{
  "items": [
    {
      "id": 25,
      "plan": {
        "id": 2,
        "name": "Plan trimestral",
        "duration": 3,
        "price": "120.00"
      },
      "formalization_date": "2026-12-10T10:30:00Z",
      "start_date": "2026-12-10T10:30:00Z",
      "end_date": "2027-03-10T10:30:00Z",
      "current_status": "active",
      "payment": {
        "id": 18,
        "amount": "120.00",
        "payment_date": "2026-12-10T10:30:00Z"
      },
      "cancellation": null
    }
  ],
  "count": 1
}
```

- `formalization_date` se obtiene de `PAYMENT.payment_date` cuando existe el pago confirmado. No representa una fecha independiente almacenada en `CONTRACT`.
- `start_date` y `end_date` proceden de `CONTRACT`.
- `current_status` procede del último evento de `CONTRACT_STATUS_HISTORY`.
- `payment` representa el pago asociado, con los campos permitidos por el contrato. Su nulabilidad debe respetar las invariantes de formalización de CT-03 y CT-04; no se debe asumir que una contratación persistida sin pago sea un caso válido.
- `cancellation` será `null` si no existe evento de cancelación. Si existe, incluirá los datos disponibles del evento `cancelled`, por ejemplo `changed_at` y `observation`.

El ER define start_date, end_date, payment_date y changed_at como DATETIME. Usar ISO 8601 con zona, sin forzar UTC. Si un modelo definitivo define una fecha simple, conservar YYYY-MM-DD. La duración se expresa en meses. Los importes Decimal se serializan como cadenas sin float ni escala impuesta. Una cancelación exige fecha y observación. En ausencia defensiva de pago se devuelven payment y formalization_date a null. Si la integración exige el pago y su ausencia impide cumplir el contrato, aplicar 5.4.

### 5.4. Inconsistencias internas (pendiente de integración)

Los routers integrados usan HttpError (por ejemplo, el 404 de socios). No se identificó un manejador específico de inconsistencias en las rutas revisadas. Para un historial vacío, inválido o solo transitorio, registrar con logging.getLogger(__name__).error el tipo de incidencia y una referencia técnica mínima sin datos personales, tokens, observaciones ni cargas completas. Emitir `HttpError(500, "Internal server error")` con respuesta genérica `{"detail":"Internal server error"}`. Comprobar la invariante antes de serializar. No capturar indiscriminadamente errores, inventar estados, reparar registros ni emitir eventos. La ausencia permitida de campos opcionales no genera 500. No crear un manejador global.

### 5.5. Solo lectura e idempotencia

US-09 es una consulta. No debe crear, actualizar ni eliminar contrataciones, pagos o eventos de historial; tampoco debe provocar transiciones de estado.

La idempotencia de esta operación GET se entiende como ausencia de efectos secundarios: repetir la misma consulta no modifica el estado del sistema. Si los datos de origen no cambian, las respuestas deben ser equivalentes. No se necesita una clave de idempotencia para esta lectura.

La verificación incluirá comparar los registros relevantes antes y después de la consulta y comprobar que no aparecen nuevos pagos ni eventos en `CONTRACT_STATUS_HISTORY`.

## 6. Matriz de pruebas del endpoint (cobertura auxiliar en §11, integración definitiva pendiente)

| ID | Escenario | Comprobación esperada |
|---|---|---|
| T09-01 | Socio existente con una contratación | Devuelve una contratación y sus datos relacionados. |
| T09-02 | Socio con varias contrataciones | Devuelve todas las contrataciones del socio sin duplicados. |
| T09-03 | Socio existente sin contrataciones | Devuelve colección vacía. |
| T09-04 | Socio inexistente | 404 con Member not found. |
| T09-05 | Identificador inválido | 422 para texto, cero y negativos. |
| T09-06 | Parámetros de paginación inválidos | 422 para limit cero o negativo y offset negativo. |
| T09-07 | Más de 10 contrataciones | Con 23 contratos probar límite omitido, 5, 10 y 100 y desplazamientos 10, 20 y 30. |
| T09-08 | Historial con varios eventos | Selecciona el más reciente y desempata por id cuando coincide changed_at. |
| T09-09 | Historial que conserva `pending_payment` inicial | No lo presenta como estado actual si existe un evento posterior. |
| T09-10 | Contratación cancelada | Incluye fecha y observación del evento cancelled. Sin cancelación devuelve null. |
| T09-11 | Pago asociado | Devuelve el pago único y su fecha e importe decimal exacto, cuando exista. |
| T09-12 | Repetición de la misma consulta | Devuelve información equivalente sin escrituras ni efectos secundarios. |
| T09-13 | Solo lectura | Comparar campos y conteos antes y después, detectar INSERT, UPDATE o DELETE. |
| T09-14 | Autenticación | JWT ausente o inválido devuelve 401. Verificar acceso válido. |
| T09-15 | Respuesta de paginación | items y count conservan el total incluso con página vacía fuera de rango. |
| T09-16 | Orden estable | Los resultados mantienen orden ascendente de id sin omisiones al recorrer páginas sin cambios en los datos. |
| T09-17 | Formato temporal | Los campos fecha-hora se serializan en ISO 8601 con zona horaria; los campos Date conservan solo fecha. |
| T09-18 | Fecha de formalización | `formalization_date` coincide con `PAYMENT.payment_date` del pago confirmado asociado; no se deriva de un campo inexistente en `CONTRACT`. |
| T09-19 | Validación de paginación | Con texto no numérico en cada parámetro comprobar 422 y la ubicación en detail. |
| T09-20 | Repetición y solo lectura | Verificar ausencia de nuevas transiciones y de cambios en pagos e historial tras varios GET. |
| T09-21 | Permisos específicos (si aplican) | Si se define una regla de autorización adicional, se prueba el rechazo correspondiente; si no existe, no se inventa un escenario 403. |
| T09-22 | Aislamiento entre socios | Con dos socios, ni items, pagos y estados ni count incluyen datos del otro socio. |
| T09-23 | OpenAPI | Revisar en el esquema final la descripción del tamaño efectivo, recorte, items/count, formalization_date y errores. |
| T09-24 | Historial inconsistente | Sin estado válido, HTTP 500 controlado con detail genérico y registro técnico seguro. Sin detalles internos, modificaciones, omisiones ni eventos nuevos. |
| T09-25 | Coste y cardinalidad ORM | Con varios eventos por contrato, verificar el conteo sin multiplicar filas y medir que las consultas no crecen por elemento de la página. |

Los escenarios no sustituyen los criterios de aceptación de la Issue. Cualquier ajuste funcional deberá coordinarse con las fuentes responsables.

## 7. Datos auxiliares locales: regla de aislamiento

Los datos ficticios necesarios para avanzar antes de disponer de todos los modelos reales se crearán únicamente en el equipo local.

**No se subirán a GitHub ni se incluirán en commits o PR:**

- registros ficticios;
- fixtures con datos de prueba;
- mocks y factories auxiliares;
- modelos temporales de soporte;
- configuraciones temporales de Django;
- bases de datos SQLite generadas durante las pruebas.

La estrategia local podrá adaptar el patrón utilizado en el material de US-08, previa revisión de sus archivos:

1. Usar modelos auxiliares mínimos que representen las relaciones del ER vigente necesarias para US-09.
2. Mantenerlos separados de `gym/api/models/` y de las migraciones de producción.
3. Ejecutar las pruebas con configuración temporal y base SQLite en memoria o equivalente aislado.
4. No conectarse a MySQL compartido ni modificar datos de desarrollo.
5. Mantener los archivos auxiliares fuera del control de versiones: preferentemente fuera del repositorio o excluidos localmente mediante `.git/info/exclude`. No añadirlos al `.gitignore` compartido.
6. Comprobar antes de cada commit que no se ha incluido ningún archivo local auxiliar.
7. Distinguir resultados de pruebas auxiliares locales de las pruebas contra modelos reales, MySQL y CI.

Los tests versionados de la funcionalidad definitiva deberán ejecutarse contra los modelos reales del proyecto. Los datos ficticios que se utilicen para esos tests se generarán en el entorno de pruebas, no se incorporarán como archivos de fixtures compartidos.

## 8. Plan de trabajo

- [x] Revisar Issue #24.
- [x] Consultar el estado de `develop` y la estructura real del backend.
- [x] Comprobar que US-08 sigue en una rama separada y no está integrada en `develop`.
- [x] Crear la rama de trabajo de US-09 desde el commit inicial indicado de `develop`.
- [x] Registrar el alcance funcional y los escenarios de prueba iniciales.
- [x] Adaptar el aislamiento local de US-08 y mantener fuera de Git los auxiliares de US-09.
- [ ] Contrastar modelos y relaciones cuando estén disponibles en la rama de trabajo o en `develop`.
- [ ] Contrastar con el equipo los aspectos compartidos del contrato HTTP: endpoint, parámetros, esquema de respuesta, fechas y errores.
- [x] Verificar en el listado de socios de `develop` la envoltura `items`/`count` y los parámetros `limit`/`offset`.
- [x] Comprobar la paginación aislada en Ninja 1.8.0 y revisar OpenAPI.
- [ ] Confirmar los tipos reales de los campos temporales y aplicar ISO 8601 con zona horaria solo a los campos fecha-hora.
- [x] Concretar el contrato de US-09 y probar los esquemas de salida sin ORM.
- [ ] Registrar en Contratos de datos y API los aspectos compartidos tras validación del equipo.
- [x] Implementar consulta y operación reutilizables con modelos inyectados.
- [ ] Conectar los modelos definitivos y registrar la operación en el router de socios.
- [ ] Ejecutar pruebas unitarias, ORM y API que correspondan.
- [ ] Verificar solo lectura, paginación e idempotencia.
- [ ] Revisar diff y estado de Git para confirmar que no se incluyeron auxiliares locales.
- [ ] Ejecutar CI y registrar resultados reales.
- [ ] Solicitar revisión mediante PR hacia `develop`, cuando la implementación esté probada.

## 9. Evidencias y límites

- **ORM auxiliar (15/12/2026)**. 7/7 en 3,21 s con SQLite en memoria, config.settings_us09_test y tests/test_us09_orm_local.py. Relaciones socio, plan y sede, último estado, cancelación, socio sin contratos, representación sin pago, unicidad de pago y conteos estables. Solo modelos auxiliares.
- **Paginación aislada (16/12/2026)**. 12/12 escenarios con TestClient, 24 solicitudes repetidas por pares, 23 elementos. Sin parámetros, limit=10 y limit=100 devolvieron 10, limit=5 devolvió 5. Con offset 10, 20 y 30 se obtuvieron 10, 3 y 0 elementos respectivamente. HTTP 200 con count=23 y recorrido completo sin duplicados. HTTP 422 para limit 0, -1 o abc y offset -1 o abc. Respuestas estables y colección intacta, sin abrir la base de datos.
- **OpenAPI auxiliar**. LimitOffsetPagination usa PAGINATION_PER_PAGE=100 y PAGINATION_MAX_LIMIT infinito. Input().limit es 100, la instancia carece de default_limit y aplica min(limit, max_limit). El esquema declara 200 con items y count como en socios, sin declarar el 422 observado. Véase 5.1. Evidencias locales de paginación y OpenAPI en `~/.local/share/gymnasio/us09/evidencias/2026-12-16-paginacion/` con SHA256SUMS. No versionar.
- **Serialización (16/12/2026)**. 11 casos superados en tests/test_member_contracts.py con configuración Django aislada, sin ORM. Incluyen estados, cancelación, zona horaria, precisión, nulabilidad defensiva y fecha de formalización derivada. Cubren partes de T09-09 a T09-11 y T09-17 a T09-18, sin acreditar la selección de eventos ni el endpoint.
- **Integración pendiente**. Confirmar modelos y relaciones de Contract, InstalmentPlan, Payment y ContractStatusHistory. Integrar la consulta real en el router de socios y validar JWT, errores, ausencia de escrituras, OpenAPI, MySQL y CI. Esta fase no modifica develop, no integra US-08 ni abre PR.

## 10. Revisión de dependencias y adaptación ORM (16/12/2026)

En [develop, 9a4e740](https://github.com/tania-herrera/gymnasio_crud/tree/9a4e74072c9f00603fb30ffd3530ef3e99c2d098/gym/api/models) y en el worktree US-09 está disponible Member con id entero. Faltan las cuatro clases siguientes. Las ramas citadas sirven para preparar la consulta y no acreditan integración.

| Modelo | Evidencia y relación requerida |
|---|---|
| InstalmentPlan | [US-02, PR #40 abierto](https://github.com/tania-herrera/gymnasio_crud/pull/40), [modelo b7d8606](https://github.com/tania-herrera/gymnasio_crud/blob/b7d86067ea0eb88d2d3f3de15eb0a68befc7e527/gym/api/models/instalment_plan.py). PK automática BigAutoField en la migración del PR, name único, duration entero positivo en meses y price Decimal(10,2). Compatible con ContractPlanOut. No filtrar planes históricos por status. |
| Contract | Sin clase localizada. ER y CT-03 requieren id, FK member_id e instalment_plan_id (varias contrataciones por socio y por plan), start_date y end_date DATETIME. El protocolo de US-08 usa contract.instalment_plan.price. Confirmar nombres Django y DateTimeField con zona. No añadir status. |
| Payment | [Repositorio de US-08, ee92541](https://github.com/tania-herrera/gymnasio_crud/blob/ee92541afbb6c0f7d417171a57dc6ae5a21e9a6a/gym/api/payment_repository.py) inyecta el modelo y espera contract_id único. [Servicio](https://github.com/tania-herrera/gymnasio_crud/blob/ee92541afbb6c0f7d417171a57dc6ae5a21e9a6a/gym/api/payment_service.py) usa amount Decimal y payment_date datetime con zona. Falta la clase con id, restricción de unicidad y acceso inverso para 0..1 pago por contrato (CT-04). |
| ContractStatusHistory | Sin clase localizada. ER y CT-03/05 requieren id, FK contract_id (varios eventos), status, changed_at DATETIME y observation obligatoria en cancelled. Confirmar tipo temporal y PK de desempate. |

No hay nombres inversos confirmados para las FK de Contract ni para pagos o eventos. El método has_contracts de US-02 recorre relaciones dinámicamente. No asumir related_name, OneToOneField ni nombres de tablas como atributos Python.

### Estrategia inicial para la integración con los modelos reales

1. Una vez disponibles clases y migraciones en esta rama, verificar con _meta las FK, unicidad, tipos y accesores. Preparar datos válidos con pago por el precio íntegro del plan. Las escalas e importes distintos de las pruebas de serialización solo ejercitan el formato.
2. Empezar por T09-01/02/03/08/22 y T09-25. En el router existente comprobar Member y filtrar Contract por member_id. Usar select_related para instalment_plan y para el pago si existe relación uno a uno. Si es FK única, precargar los pagos de la página en una sola consulta. Mapear instalment_plan a plan.
3. Anotar con subconsultas correlacionadas por contract_id y OuterRef("pk") el estado del último evento ordenado por -changed_at, -id y los datos del último cancelled con el mismo orden. Evitar joins que multipliquen filas. Mantener el QuerySet ordenado por id hasta el corte del paginador. Comprobar el coste con páginas de uno y diez elementos.
4. Validar las filas de la página antes de producir la respuesta. En T09-10 y T09-24 cubrir también cancelación contradictoria con el estado terminal. Aplicar el 500 y logging de 5.4 sin delegar el error HTTP en el validador del esquema. T09-12/13/20 deben verificar datos, eventos y SQL sin escrituras. Confirmar T09-17/18 con valores ORM reales y T09-23 con OpenAPI de la ruta definitiva.

### Evidencia adicional de esquemas (sin ruta ni ORM)

El contrato define cancelled como terminal. La selección de cuatro casos nuevos detectó tres fallos al aceptar cancellation con pending_start, active o expired. Se corrigió el validador para exigir coherencia en ambas direcciones. El cuarto caso utilizó NinjaAPI.create_response y verificó en el JSON la igualdad de formalization_date y payment.payment_date con su zona y los importes como cadenas. No se registró ninguna ruta.

Resultado tras la corrección: 15/15 en tests/test_member_contracts.py (incluye los 11 anteriores). Se cargaron pyproject.toml, config.settings y los conftest normales con entorno vacío salvo PATH, PYTHON_DOTENV_DISABLED=1 y valores de prueba para SECRET_KEY, DEBUG y ALLOWED_HOSTS. Sin fixtures de base de datos. En esa fase quedaron pendientes la operación paginada, JWT, HTTP 500 y efectos secundarios. Véase el avance auxiliar del apartado 11.

## 11. Consulta y HTTP con dependencias auxiliares · 16/12/2026

### Contraste documental

El enlace a WikiSync #50 respondió 404. La [PR #50 de código](https://github.com/tania-herrera/gymnasio_crud/pull/50) y la [PR #36 documental](https://github.com/tania-herrera/gymnasio-wiki-sync/pull/36) están abiertas. Se comparó [docs/wiki-editable/pendientes en f67eddc](https://github.com/tania-herrera/gymnasio-wiki-sync/tree/f67eddca8900d16b7c0e5c359e9da91235a9002e/docs/wiki-editable/pendientes), rama docs/pr50-person-user-member-impact, con [publicados de main](https://github.com/tania-herrera/gymnasio-wiki-sync/tree/main/docs/wiki-editable/publicados).

- Diagrama‐ER.md pasa de 0.6 a 0.7. Registro-de-decisiones-del-proyecto.md (base 1.3) aplica DEC-016 en la documentación de trabajo. La cuenta única y opcional pasa a Person y es obligatoria para el perfil Member. Member mantiene person_id único. En develop la cuenta todavía está en Member. La consulta depende de Member.pk y no de la cuenta del socio. JWT identifica al solicitante. La publicación y la integración del cambio siguen pendientes.
- Contratos-de-datos-y-API.md 1.2 del 16/12 precisa CT-01 y CT-02 frente al 14/12. Se protegen nombre, duración y precio de planes contratados, se permite desactivar el plan y se excluye payment_frequency aunque aún figure en PR #40. US-09 consulta el plan histórico sin filtrar por status ni devolver payment_frequency.
- Se comprobó igualdad textual de CT-03 a CT-05. Las entidades de contratación, plan, pago e historial mantienen las relaciones y tipos necesarios. Sin cambios en vigencia, importes, formalización, estados ni cancelación para esta lectura.

### Implementación y aislamiento

El módulo gym/api/routers/member_contracts.py expone register_member_contracts(router, member_model, contract_model, history_model). Siguiendo el modelo inyectado de US-08, la misma función sirve para pruebas e integración. No importa auxiliares ni se invoca desde la API de producción. La API local monta un Router bajo /api/members con JWTAuth heredado y el cliente de Ninja. La ruta relativa es /{member_id}/contracts.

Se reutilizaron sin cambios gym/us09_test_support/models.py y gym/config/settings_us09_test.py con SQLite en memoria sin migraciones auxiliares. Se amplió gym/tests/test_us09_orm_local.py conservando sus fábricas y siete pruebas. Los tres recursos siguen en .git/info/exclude. Person.user es obligatorio en los auxiliares, suficiente para las personas con perfil Member. No se simulan las altas. Los pagos ficticios de la prueba ORM igualan el precio del plan.

Suposiciones locales que deberán contrastarse:
- Member y plan tienen relación inversa contracts. Contract tiene FK member, instalment_plan y venue. Solo se usan member_id e instalment_plan. Payment.contract es OneToOne con inversa payment. ContractStatusHistory.contract usa status_history, pero la consulta solo depende de contract_id.
- Las PK son enteras. Vigencia, eventos y pago usan DateTimeField con zona. Precio e importe auxiliares usan DecimalField(10,2). Confirmar la escala real del pago sin imponerla en la salida.
- select_related carga plan y pago. Tres subconsultas correlacionadas seleccionan el estado y la fecha y observación del último cancelled, sin multiplicar filas. _ContractPageSource ofrece len y corte al paginador nativo para contar en SQL y validar exclusivamente las filas de la página. Un error en una fila de esa página falla la respuesta completa.
- Los esquemas exigen texto no vacío en nombre del plan y observación de cancelación. Solo se captura ValidationError al construir la salida. Se registra PK, ubicación y tipo del fallo sin incluir valores ni trazas y se lanza HttpError(500, "Internal server error"). La ausencia permitida de pago da dos nulos.

### Evidencia TDD local

1. Fallo inicial por módulo ausente. Tras el registro inyectable pasaron tres pruebas de acceso, aislamiento, historial y pago opcional.
2. Al añadir paginación, OpenAPI e inconsistencias hubo dos éxitos y cinco fallos esperados (cuatro errores de validación sin traducir y observación en blanco aceptada). Se corrigieron y se añadió la ausencia de nombre del plan.
3. Resultado final en el entorno virtual del proyecto: **26 passed, 7 deselected**. Incluye las 15 pruebas de esquemas como regresión por cambios en dos campos y 11 casos locales de HTTP/ORM, no 26 pruebas de integración definitiva. Las siete pruebas ORM anteriores no se repitieron.

Desde gym en Bash, sin leer .env y con clave exclusivamente ficticia:

```bash
env -i PATH="$PATH" PYTHON_DOTENV_DISABLED=1 SECRET_KEY=us09-placeholder-local-ephemeral-key-0000 DEBUG=False ALLOWED_HOSTS=localhost \
  .venv/bin/python -B -m pytest -q -p no:cacheprovider --ds=config.settings_us09_test \
  us09_test_support/member_contracts_orm_local.py tests/test_member_contracts.py -k 'us09_http or test_member_contracts' --tb=short
```

| Matriz | Evidencia en HTTP aislado con SQLite |
|---|---|
| T09-01 a 07, 14, 15, 16, 19, 22 | JWT válido, ausente e inválido, 401/404/422, socio vacío, separación entre socios, 23 contratos, orden y conteo. Tamaño omitido, 1, 100 y desplazamientos 10, 20, 30. |
| T09-08 a 11, 17 y 18 | Historial transitorio, empate por PK, evento insertado después con fecha anterior, cancelación, zona, decimales, formalización igual al pago y representación defensiva sin pago. |
| T09-12, 13, 20, 25 | GET repetido equivalente. Instantáneas de cinco tablas sin cambios. Cuatro SELECT por petición medida (usuario JWT, existencia de socio, página con LIMIT y total), con 1 o 10 resultados y sin consultas por fila. |
| T09-23 | OpenAPI de prueba incluye seguridad, parámetros, descripción del recorte, items/count y formalization_date. Permanece la diferencia de valor predeterminado documentada en 5.1. |
| T09-24 | Seis respuestas 500 genéricas con logging y sin escrituras. Historial vacío, estado desconocido, solo estado transitorio como actual, evento posterior a cancelación, observación en blanco y plan sin nombre. |
| T09-21 | Condicionado a permisos adicionales. No se ha añadido una regla 403. |

### Paso a integración

Confirmar las relaciones de §10 y adaptar select_related si cambia el acceso inverso de pago. Si se exige pago obligatorio, cambiar su tratamiento defensivo. Registrar una vez en el router de socios pasando Member, Contract y ContractStatusHistory definitivos. Trasladar las comprobaciones locales a pruebas versionadas con fábricas de modelos reales. Verificar en la API integrada la matriz completa, precisión temporal, seguridad, efectos secundarios y rendimiento de las subconsultas en MySQL y CI. El número de SELECT medido en SQLite no acredita el coste en MySQL. No se ha modificado la evidencia persistente anterior de paginación.

## 12. Propuestas de compatibilidad entre historias

Material para revisión con responsables y posterior traslado a WikiSync. Las configuraciones Django sugeridas son locales a US-09 hasta que se acuerden. Si ya hay una implementación compatible, se conserva y se adapta la lectura de US-09. Referencias y revisiones exactas en §§10–11.

### Fuentes y alcance

1. **ER publicado 0.6 y CT-02 a CT-05**. Definen entidades, claves, cardinalidades, significado de los datos y transiciones. No fijan los nombres de los accesores Django. El ER 0.7 de trabajo conserva las relaciones necesarias para esta lectura.
2. **Integrado en develop (9a4e740)**. Member, Person, Venue, JWT y router de socios. Reutilizar Member.pk y la autenticación existente.
3. **Trabajo pendiente**. PR #50 de código y #36 documental sobre la cuenta, PR #40 sobre InstalmentPlan y rama de US-08 con servicio y repositorio de pago inyectable. No se localizaron Contract ni ContractStatusHistory definitivos.
4. **Auxiliares**. Los nombres de §11 han funcionado con SQLite. Los cuatro SELECT medidos dependen del acceso uno a uno al pago. La prueba no acredita el rendimiento con MySQL.
5. **Propuestas**. Aplicar los siguientes criterios solo donde falte una implementación. Las referencias a _id son atributos de FK Django y columnas del ER. Declarar la relación como member, por ejemplo, evita generar member_id_id.

### US-03 y US-06 · Identificación de Member

- **Configuración y motivo.** Reutilizar Member.pk entero como identificador de ruta. Separar el solicitante JWT del socio consultado. La FK del contrato apunta a Member, aunque cambie la ubicación de la cuenta.
- **Evidencia y estado.** Member y el router están integrados. DEC-016 mueve el vínculo a Person en la documentación de trabajo. La consulta probada solo comprueba la existencia de Member y filtra por member_id.
- **Beneficia a** US-03, US-06, US-07 y US-09. **Adaptación.** Si se integra PR #50, ajustar la creación de personas y socios en las pruebas. No cambiar la consulta por el traslado de user_id.

### US-02 · InstalmentPlan y condiciones históricas

- **Configuración y motivo.** Reutilizar id, name único, duration entero positivo en meses y price Decimal del plan. No filtrar por status ni depender de payment_frequency. Preservar el acceso histórico a planes desactivados.
- **Evidencia y estado.** CT-02 y PR #40 abierto. El modelo propuesto usa DecimalField(10, 2). El esquema admite Decimal sin fijar una escala general.
- **Beneficia a** US-02, US-07, US-08 y US-09. **Adaptación.** Si cambian nombres, mapearlos a ContractPlanOut en la composición. Mantener la precisión real y comprobarla con el modelo integrado.

### US-07 · Contract y relaciones de formalización

- **Configuración y motivo.** PK entera BIGINT. Cada contratación pertenece a un socio, un plan y una sede de formalización. Cada destino admite varias contrataciones. Proteger las referencias históricas y no imponer unicidad a estas FK. La sede procede del contrato, aunque difiera de la sede de referencia del socio. start_date y end_date son DateTimeField con zona, con fin exclusivo. Conservar los valores almacenados sin recalcular la vigencia. No añadir status ni duplicar condiciones del plan.
- **Evidencia y estado.** ER y CT-03, protocolo de US-08 que usa contract.instalment_plan.price y pruebas auxiliares de US-09. Modelo definitivo pendiente.
- **Beneficia a** US-02, US-07, US-08, US-09 y US-21. **Adaptación.** Ajustar el filtro por socio, select_related y el mapeo de campos si cambian los nombres directos. Las inversas contracts no se usan en la consulta.

```python
# Propuesta para Contract, solo si aún no existen estas relaciones.
member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="contracts")
instalment_plan = models.ForeignKey(InstalmentPlan, on_delete=models.PROTECT, related_name="contracts")
venue = models.ForeignKey(Venue, on_delete=models.PROTECT, related_name="contracts")
```

### US-08 · Payment y acceso inverso desde Contract

- **Configuración y motivo.** Payment.id propio y contract_id obligatorio, FK única en base de datos. Cada pago pertenece a una contratación que admite 0..1 pago. Propuesta Django para obtener contract.payment en una sola consulta junto al plan:

```python
contract = models.OneToOneField(Contract, on_delete=models.PROTECT, related_name="payment")
```

- **Tipos.** amount Decimal compatible con price y payment_date DateTimeField con zona. Usar la fecha de pago confirmado para formalization_date. Los nulos defensivos del lector no autorizan formalizaciones sin pago. La transacción fallida debe revertirse conforme a CT-03.
- **Evidencia y estado.** CT-04, servicio y repositorio ee92541 con contract_id único esperado. Modelo Payment pendiente. El auxiliar acredita unicidad y acceso inverso.
- **Beneficia a** US-07, US-08, US-09 y US-10. **Adaptación.** Si la inversa cambia, ajustar conjuntamente select_related y la lectura del pago. Si hay FK con restricción única e inversa de colección, precargar pagos para la página o consultarlos en bloque por contract_id. Verificar la unicidad real y repetir T09-11, 18 y 25. Nunca elegir arbitrariamente el primero de varios pagos.

### US-07 y US-21 · ContractStatusHistory, estados y cancelación

- **Configuración y motivo.** PK entera propia, contract como FK obligatoria de varios eventos a un contrato. Proponer related_name="status_history". Usar status con los valores de CT-03 mediante TextChoices o choices, changed_at DateTimeField con zona y observation TextField obligatorio con contenido para cancelled. Conservar los eventos históricos. No definir unicidad por contrato ni por el par contrato y fecha.
- **Selección.** pending_payment es transitorio. Los estados de salida son pending_start, active, expired y cancelled. Cancelled es terminal. Para leer el último evento usar el orden explícito siguiente sin imponer un orden global al modelo.

```python
events = ContractStatusHistory.objects.filter(contract_id=contract_id)
latest = events.order_by("-changed_at", "-pk").first()
```

- **Evidencia y estado.** CT-03 y CT-05, desempate y errores probados en SQLite. El ejemplo ilustra el criterio para un contrato. El listado de US-09 usa subconsultas correlacionadas para no consultar una vez por fila. El modelo definitivo sigue pendiente.
- **Beneficia a** US-07, US-08, US-09 y US-21. **Adaptación.** Si existe una secuencia de negocio autorizada, usarla como desempate en ambas subconsultas y en T09-08. Una inversa distinta no afecta a US-09. Si cambian los códigos internos, mapearlos explícitamente sin inventar estados. Comprobar la precisión temporal y el plan de ejecución por contract_id, changed_at e id en MySQL antes de proponer índices adicionales.

## 13. Checklist obligatorio de aislamiento antes de commit y push

Repetir para cada entrega de US-09. El control de una versión anterior no sustituye la revisión del contenido actual. No eliminar los auxiliares mientras se necesiten.

### Antes de preparar un commit o push

- [ ] Confirmar rama, destino y autorización para la operación. Revisar `git --no-optional-locks status --short --branch` e inventariar modelos, configuraciones, migraciones, pruebas, fixtures, bases de datos, guías y evidencias locales nuevas.
- [ ] Verificar con `git check-ignore -v --no-index -- <rutas>` las reglas locales. Contrastar con `git ls-files -- <rutas>`, `git ls-tree -r --name-only HEAD -- <rutas>`, `git log HEAD -- <rutas>` y `git diff --cached --name-status`. Una exclusión no protege archivos ya versionados. Investigar coincidencias antes de continuar, sin deshacer cambios ajenos.
- [ ] Incluir en el inventario gym/us09_test_support/ completo, gym/config/settings_us09_test.py y gym/US09_PRUEBAS_LOCALES.md. Confirmar que no reaparezca gym/tests/test_us09_orm_local.py. Revisar también migraciones compartidas por si se generaron cambios accidentales. Mantener fuera de Git las evidencias locales.
- [ ] Revisar imports y configuración en producción y pruebas compartidas, incluidos archivos nuevos. No depender de aplicaciones, rutas o ajustes locales excluidos. Un mock unitario acotado y reproducible en CI, construido en la propia prueba, es admisible. Los modelos Django provisionales, sus fábricas, migraciones y configuraciones auxiliares permanecen locales.
- [ ] Ejecutar las pruebas compartidas en una copia limpia del conjunto candidato sin auxiliares ni .env. Usar el entorno virtual instalado y valores de prueba. Verificar los cambios posteriores contra el contenido exacto del índice o del commit a enviar.
- [ ] Conservar evidencias y resultados diferenciados en un directorio privado nuevo bajo ~/.local/share/gymnasio/us09/evidencias/ con permisos 700/600 y SHA256SUMS verificado. Evitar credenciales y datos reales.
- [ ] Antes de integrar en develop, confirmar que los modelos definitivos están disponibles, la ruta está registrada con ellos y las pruebas de integración versionadas funcionan sin soporte local. Si falta alguna dependencia, mantener la operación fuera de la API integrada.

- [ ] Antes de cada commit y push, ejecutar el descubrimiento general del §14 sin settings auxiliares. Confirmar cero casos locales, presencia de las pruebas compartidas y ausencia de imports de soporte local. Revisar la selección explícita si cambian rutas, fixtures o patrones.

### Preparación y comprobación del commit autorizado

- [ ] Usar staging selectivo por archivo o fragmento revisado. Evitar git add global, inclusiones forzadas y commit -a. Preservar el staging ajeno.
- [ ] Revisar el índice completo con `git diff --cached --name-status`, `git diff --cached --check` y `git diff --cached`, sin filtros de ruta. Verificar archivos nuevos y binarios. Detenerse ante contenido inesperado.
- [ ] Solo con autorización de commit, confirmar después el SHA, archivos y parche con `git show --format=fuller --name-status HEAD` y `git show --format= --patch HEAD`. Verificar de nuevo el árbol del commit y el estado local.

### Antes y después del push autorizado

- [ ] Confirmar rama remota y punta actual mediante lectura. Revisar todos los commits salientes y sus parches, incluso auxiliares agregados y borrados en commits intermedios. El índice vacío no acredita que el historial esté limpio.
- [ ] Solo con autorización de push, verificar después en GitHub la rama, SHA, archivos y contenido remoto frente al conjunto revisado. Registrar el resultado y cualquier discrepancia. No asumir que confirmar un commit autoriza su envío.

### Control inicial del 16/12/2026

En HEAD 0ed55f5 los seis archivos auxiliares de US-09 estaban excluidos, sin entradas en el índice ni en el historial consultado. No se localizaron migraciones auxiliares ni referencias a estos módulos en el código candidato. Las 15 pruebas compartidas de test_member_contracts.py pasaron en una copia temporal que contenía archivos versionados y los tres módulos Python candidatos, sin auxiliares. Los 11 casos HTTP/ORM locales del §11 siguen fuera de CI. No hubo staging, commit ni push. La revisión del índice definitivo y la verificación remota quedan pendientes de la operación correspondiente.

### Cierre preventivo del aislamiento · 16/12/2026

El módulo vigente es `gym/us09_test_support/member_contracts_orm_local.py`. La ruta anterior `gym/tests/test_us09_orm_local.py` ya no existe. Se conservan los 11 casos HTTP/ORM y los 7 ORM originales. El paquete, la configuración auxiliar y la guía están excluidos mediante `.git/info/exclude` y no están versionados.

Se mantiene el resultado histórico de `pytest --collect-only` del 16/12/2026 (63 generales, 15 compartidos de US-09, cero auxiliares). El módulo, los modelos y los settings coinciden con la copia de `~/.local/share/gymnasio/us09/evidencias/2026-12-16-descubrimiento-pytest/`. No se detectaron cambios que invalidaran el control. No se repitieron las pruebas ni la recopilación. SQLite se fija explícitamente en `:memory:` y la carga de dotenv se desactiva antes de importar los settings base.

Coincidencia con el informe auxiliar de US-08 en los siete puntos revisados: `Payment.contract` es `OneToOneField` con `related_name="payment"` y `PROTECT`, `amount` es `DecimalField(10, 2)`, `payment_date` es `DateTimeField` y el precio se obtiene mediante `contract.instalment_plan.price`. Sin diferencias auxiliares detectadas. Queda el contraste con los modelos definitivos.

El cierre preventivo no marca como realizados el staging ni los controles del futuro commit o push.

## 14. Aislamiento del descubrimiento de pytest · 16/12/2026

**Referencia.** El procedimiento retrospectivo facilitado para US-08 y el [commit 79c7d92](https://github.com/tania-herrera/gymnasio_crud/commit/79c7d929d5c66ca6289177c38a752200de6f3de9) separan los dobles unitarios compartibles de los modelos ORM provisionales. El commit permite comprobar las exclusiones, el servicio en gym/api/services/payment_service.py y el repositorio en gym/api/repositories/payment_repository.py. La configuración ORM excluida de US-08 se conoce por el informe, no por el árbol publicado.

**Organización vigente.** Las referencias anteriores a tests/test_us09_orm_local.py describen su ubicación histórica. Git ignora el archivo pero pytest descubre nombres test_*.py. Se trasladó a gym/us09_test_support/member_contracts_orm_local.py junto a __init__.py, apps.py y models.py. La única línea añadida importa las fixtures user y auth_headers de tests.conftest, que dejaron de heredarse. Al retirar esa línea de la comparación, el módulo coincide byte a byte con la copia histórica (SHA-256 2dc8086ec79f2da6b4b1ea33ac4fcf55c80b4672913c57d05cb940ba6b9de665). Se preservan las 13 funciones y los 18 casos parametrizados y simples.

**Aislamiento.** gym/config/settings_us09_test.py desactiva python-dotenv antes de importar la base, neutraliza DB_HOST y sustituye DATABASES explícitamente por SQLite :memory:. Verificado con un DB_HOST ficticio externo y sin abrir conexión. El nombre de prueba resuelto es file:memorydb_default?mode=memory&cache=shared. El mensaje de carga de .env del módulo base es incondicional tras la llamada. Con PYTHON_DOTENV_DISABLED=1 la biblioteca instalada retorna antes de leer el archivo. Usar un proceso con entorno limpio. No se modificaron hooks, settings compartidos ni patrones de pytest.

**Control desde gym/** (Bash, sin ejecutar casos durante el descubrimiento general):

```bash
env -i PATH="$PATH" PYTHON_DOTENV_DISABLED=1 SECRET_KEY=us09-local-placeholder-for-isolated-run DEBUG=False ALLOWED_HOSTS=localhost .venv/bin/python -B -m pytest -p no:cacheprovider --collect-only -q
```

Resultado observado: 63 casos generales, incluidos 15 compartidos de US-09, cero auxiliares. La cifra total puede variar. Antes de ejecutar ORM comprobar el motor y la base de prueba como indica gym/US09_PRUEBAS_LOCALES.md. Con el mismo entorno y ejecutable, sustituir --collect-only -q por lo siguiente para comprobar el traslado:

```bash
--ds=config.settings_us09_test -q us09_test_support/member_contracts_orm_local.py -k 'test_contract_relations_expose_member_plan_venue_and_payment or test_us09_http_access' --tb=short
```

Resultado: 2 superadas (relaciones ORM y acceso HTTP/JWT), 16 deseleccionadas. No se repitieron las demás pruebas. El descubrimiento general no equivale a ejecución de la suite. Las evidencias previas del §11 se mantienen separadas.

**Compatibilidad de pagos.** Coinciden con el auxiliar descrito de US-08 la clase Payment, contract como OneToOneField, related_name="payment", PROTECT, amount DecimalField(10, 2), payment_date DateTimeField y contract.instalment_plan.price. No hay discrepancia auxiliar en estos puntos. La unicidad por contract_id y el acceso al precio son coherentes con el código publicado. Confirmar los nombres, tipos y restricciones con los modelos definitivos conforme a §§10–12 antes de registrar la operación. Siguen pendientes la integración definitiva, MySQL y CI.

**Git.** Las reglas existentes de .git/info/exclude cubren el paquete completo, el overlay y la guía local. Se conserva la exclusión antigua como precaución, pero no evita el descubrimiento si reaparece el módulo. No hay auxiliares versionados ni en staging. Aplicar siempre §13. Los dobles unitarios autocontenidos pueden versionarse. Las clases ORM temporales y sus pruebas permanecen locales.
