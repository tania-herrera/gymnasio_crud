# US-09 · Plan técnico y de pruebas

> **Estado en [e5d3dbc](https://github.com/tania-herrera/gymnasio_crud/commit/e5d3dbcd0759cc1df052a4609aeb0640603978da)** · La rama incluye los esquemas, la consulta ORM y la operación HTTP con modelos inyectados. La validación auxiliar posterior cubre SQLite y MySQL (§15). **La ruta aún no está registrada en la API del proyecto.**
>
> **Historia:** [Issue #24 · Consultar el estado de las cuotas de un socio](https://github.com/tania-herrera/gymnasio_crud/issues/24)
>
> **Rama:** `feat/US-09-consultar-contrataciones`

## 1. Objetivo

Consultar las contrataciones de un socio y devolver el plan, la vigencia, el estado actual y el pago asociado mediante una operación de solo lectura. El alcance se limita a la consulta. La formalización, el registro de pagos, la cancelación, las transiciones automáticas, el historial independiente de pagos y la exportación CSV quedan fuera de US-09.

## 2. Fuentes consultadas y jerarquía

- [Issue #24](https://github.com/tania-herrera/gymnasio_crud/issues/24) · Alcance y criterios de aceptación.
- [Contratos de datos y API](https://github.com/tania-herrera/gymnasio_crud/wiki/Contratos-de-datos-y-API), [Diagrama ER](https://github.com/tania-herrera/gymnasio_crud/wiki/Diagrama%E2%80%90ER) y [Registro de decisiones](https://github.com/tania-herrera/gymnasio_crud/wiki/Registro-de-decisiones-del-proyecto) · Reglas funcionales y de datos, en especial CT-03, CT-04 y CT-05.
- [Backend integrado en develop, 9a4e740](https://github.com/tania-herrera/gymnasio_crud/tree/9a4e74072c9f00603fb30ffd3530ef3e99c2d098/gym/api) · Referencia de arquitectura y convenciones para esta revisión. Las implementaciones de ramas pendientes se identifican en el apartado 10.

## 3. Contrato funcional aplicable

- El socio se identifica mediante `MEMBER.id`.
- Las contrataciones se obtienen mediante `CONTRACT.member_id`.
- El plan se obtiene mediante `CONTRACT.instalment_plan_id` → `INSTALMENT_PLAN.id`.
- El pago se obtiene mediante `PAYMENT.contract_id` → `CONTRACT.id`. CT-04 establece como máximo un pago por contratación.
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

## 4. Estado técnico de la rama

La rama partió de `develop` en `18457fa` el 15/12/2026. La incorporación de `9a4e740` mediante `0ed55f5` añadió `Member` y el listado de socios. El backend usa Django y Django Ninja con JWT global en [api.py](../../gym/api/api.py). Los routers de socios y sedes sirven de referencia para separar modelos, esquemas, operaciones y pruebas con `TestClient`.

El cambio de US-09 comprende los [esquemas de salida](../../gym/api/schemas/member_contracts.py), la [operación inyectable](../../gym/api/routers/member_contracts.py), sus [pruebas compartidas de serialización](../../gym/tests/test_member_contracts.py) y este plan. La integración depende de los modelos del apartado 10.

## 5. Contrato técnico de US-09

Las decisiones de este apartado se aplican a US-09. Se reutilizan la autenticación, las validaciones y la paginación existentes sin cambiar la configuración global. Las propuestas de respuesta, fechas, idempotencia y errores del [PR #33 de WikiSync](https://github.com/tania-herrera/gymnasio-wiki-sync/pull/33) siguen pendientes de acuerdo transversal.

### 5.1. Operación y contrato HTTP

- La ruta funcional `GET /members/{member_id}/contracts` toma el prefijo de `config/urls.py`. Registrar `GET /api/members/{member_id}/contracts` sin cuerpo en el router de socios al integrar los modelos definitivos.
- Heredar JWT. Antes de consultar los datos, validar con Django Ninja y Pydantic el identificador entero positivo `member_id` y los parámetros `limit` y `offset`. Comprobar que el socio existe antes de consultar sus contratos. Se conserva la autenticación existente sin añadir roles ni filtrar por socio activo.
- Filtrar por member_id y ordenar por id ascendente como el listado de socios. Usar `@paginate(LimitOffsetPagination, max_limit=10)`. Los parámetros opcionales son limit (entero positivo) y offset (entero desde 0, predeterminado 0).
- Tamaño efectivo predeterminado y máximo de 10. Se respetan límites menores y los superiores se reducen automáticamente a 10. `items` contiene la página y `count` el total del socio antes del corte, incluso fuera de rango.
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

La consulta verifica la existencia del socio, filtra sus contrataciones y recupera el plan y el pago mediante `select_related`. Las subconsultas correlacionadas evitan multiplicar las filas por cada evento del historial. El paginador aplica el corte en SQL antes de serializar los elementos de la página.

El evento más reciente se selecciona por `changed_at` descendente y, en caso de empate, por clave primaria descendente. El mismo criterio identifica la cancelación. El desempate queda sujeto a la secuencia del modelo definitivo. La lectura conserva las fechas y los estados registrados, sin recalcularlos ni ocultar inconsistencias. La implementación actual no requiere un servicio ni un repositorio adicional.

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
- `payment` representa el pago asociado, con los campos permitidos por el contrato. Su nulabilidad debe respetar las invariantes de formalización de CT-03 y CT-04. La representación defensiva no valida una formalización sin pago.
- `cancellation` es `null` si no existe cancelación. El estado terminal `cancelled` exige `changed_at` y una `observation` con contenido. Los demás estados excluyen los datos de cancelación.

El ER define start_date, end_date, payment_date y changed_at como DATETIME. Usar ISO 8601 con zona, sin forzar UTC. Si un modelo definitivo define una fecha simple, conservar YYYY-MM-DD. La duración se expresa en meses. Los importes Decimal se serializan como cadenas sin float ni escala impuesta. Una cancelación exige fecha y observación. En ausencia defensiva de pago se devuelven payment y formalization_date a null. Si la integración exige el pago y su ausencia impide cumplir el contrato, aplicar 5.4.

### 5.4. Inconsistencias internas

Un historial vacío, inválido o solo transitorio impide determinar el estado actual. Si una fila de la página incumple el esquema, la operación devuelve `HttpError(500, "Internal server error")` con `{"detail":"Internal server error"}`. Se utiliza el registro estándar del módulo sin añadir un manejador global. El registro técnico se limita a la clave primaria, la ubicación y el tipo de error. Se excluyen datos personales, tokens, observaciones y cargas completas. El tratamiento es local, sin capturas generales, reparaciones ni eventos nuevos. La ausencia permitida de campos opcionales no genera un 500.

### 5.5. Solo lectura e idempotencia

US-09 es una consulta. No debe crear, actualizar ni eliminar contrataciones, pagos o eventos de historial. Tampoco debe provocar transiciones de estado.

El GET es idempotente porque repetir la consulta no modifica el estado del sistema. Si los datos de origen no cambian, las respuestas deben ser equivalentes. No se necesita una clave de idempotencia para esta lectura.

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

## 7. Aislamiento de las pruebas auxiliares

Los modelos de soporte reproducen solo las relaciones necesarias del ER. Se mantienen separados de los modelos y migraciones de producción. Los datos se generan en bases efímeras sin conexión a entornos de desarrollo. Las configuraciones, fábricas, datos y pruebas que requieren estos modelos quedan fuera del repositorio y de la recopilación general de pytest. Los dobles unitarios autocontenidos y reproducibles en CI sí son compatibles con las pruebas compartidas.

## 8. Plan de trabajo

- [x] Revisar la Issue #24, el ER, los contratos y las dependencias integradas. Definir los escenarios T09-01 a T09-25.
- [x] Implementar los esquemas de salida, la consulta y la operación con modelos inyectados.
- [x] Validar la serialización compartida, la paginación nativa y la compatibilidad con el listado de socios.
- [x] Verificar en SQLite auxiliar las relaciones y la operación HTTP, incluidos JWT, errores, orden, idempotencia y ausencia de escrituras.
- [x] Comprobar el aislamiento de los auxiliares, la regresión local y la CI pre-commit de la rama publicada.
- [x] Validar la misma suite auxiliar en MySQL mediante Docker (apartado 15).
- [x] Verificar el arranque limpio de Compose y las migraciones de la versión publicada en una pila temporal (§15).
- [ ] Contrastar con el equipo los aspectos compartidos de la ruta, parámetros, respuesta, fechas, permisos y errores. Registrar los acuerdos en Contratos de datos y API.
- [ ] Confirmar tipos, claves y relaciones de los modelos definitivos y registrar la operación en el router de socios.
- [ ] Incorporar pruebas de integración versionadas y ejecutar la matriz aplicable con los modelos y migraciones reales en **SQLite y MySQL**, incluida la verificación de consultas y efectos secundarios.
- [ ] Verificar la CI de integración y completar la revisión técnica antes de fusionar en `develop`.

## 9. Resultados y límites de la evidencia

| Validación de referencia | Resultado | Alcance |
|---|---|---|
| Pruebas unitarias compartidas de US-09 | **15/15** | Esquemas, validación y serialización con Django Ninja, sin ORM ni ruta registrada. |
| ORM auxiliar con SQLite en memoria | **7/7** | Relaciones, último estado, cancelación, socio sin contratos, pago opcional, unicidad y conteos estables. |
| HTTP/ORM auxiliar con SQLite | **11/11** | Operación aislada con JWT y modelos inyectados. Incluye una comprobación de OpenAPI sin SQL. |
| Contraste posterior en SQLite | **17/17** | Casos que acceden a datos con las comprobaciones ampliadas. Se omitió OpenAPI. |
| Suite auxiliar en MySQL 8.4.13 | **18/18** | Los mismos 17 casos con datos y OpenAPI sin SQL. Véase §15. |
| Paginación auxiliar | **12/12** | 24 solicitudes por pares sobre 23 elementos en memoria, sin base de datos. |
| Arranque limpio de Compose | **19/19 migraciones aplicadas** | Modelos reales disponibles en `e5d3dbc`. Verifica servicios y esquema base, sin la ruta de US-09. |
| Integración definitiva de US-09 | **Pendiente** | Requiere los cuatro modelos del §10, sus migraciones y la operación registrada en la API con pruebas en SQLite y MySQL. |
| Regresión general local | **63/63** | Incluye las 15 pruebas compartidas. Excluye la suite auxiliar. |
| [CI remota pre-commit #153](https://github.com/tania-herrera/gymnasio_crud/actions/runs/49697156119) | **Satisfactoria** | Ejecución por push en `e5d3dbc`. No valida los modelos auxiliares ni la integración definitiva. |

La ejecución ORM auxiliar del 15/12/2026 duró 3,21 s. Los resultados corresponden a ejecuciones con coberturas solapadas y no se suman. Los apartados 10 y 11 conservan la evolución de las pruebas.

- **Paginación aislada (16/12/2026)**. 12/12 escenarios con TestClient, 24 solicitudes repetidas por pares, 23 elementos. Sin parámetros, limit=10 y limit=100 devolvieron 10, limit=5 devolvió 5. Con offset 10, 20 y 30 se obtuvieron 10, 3 y 0 elementos respectivamente. HTTP 200 con count=23 y recorrido completo sin duplicados. HTTP 422 para limit 0, -1 o abc y offset -1 o abc. Respuestas estables y colección intacta, sin abrir la base de datos.
- **OpenAPI auxiliar.** En Django Ninja 1.8.0, `PAGINATION_PER_PAGE=100` y `PAGINATION_MAX_LIMIT` es infinito. El esquema toma 100 de `Input().limit`. La instancia carece de `default_limit` y aplica `min(limit, max_limit)`. El esquema auxiliar declara 200 con `items` y `count`. El 422 observado debe quedar documentado en la ruta definitiva.

## 10. Revisión de dependencias y adaptación ORM (16/12/2026)

En [develop, 9a4e740](https://github.com/tania-herrera/gymnasio_crud/tree/9a4e74072c9f00603fb30ffd3530ef3e99c2d098/gym/api/models) y en la rama US-09 está disponible Member con id entero. Faltan las cuatro clases siguientes. Las ramas citadas sirven para preparar la consulta y no acreditan integración.

| Modelo | Evidencia y relación requerida |
|---|---|
| InstalmentPlan | [US-02, PR #40 en revisión](https://github.com/tania-herrera/gymnasio_crud/pull/40), [modelo b7d8606](https://github.com/tania-herrera/gymnasio_crud/blob/b7d86067ea0eb88d2d3f3de15eb0a68befc7e527/gym/api/models/instalment_plan.py). PK automática BigAutoField en la migración del PR, name único, duration entero positivo en meses y price Decimal(10,2). Compatible con ContractPlanOut. No filtrar planes históricos por status. |
| Contract | Sin clase localizada. ER y CT-03 requieren id, FK member_id e instalment_plan_id (varias contrataciones por socio y por plan), start_date y end_date DATETIME. El protocolo de US-08 usa contract.instalment_plan.price. Confirmar nombres Django y DateTimeField con zona. No añadir status. |
| Payment | [Repositorio de US-08, 79c7d92](https://github.com/tania-herrera/gymnasio_crud/blob/79c7d929d5c66ca6289177c38a752200de6f3de9/gym/api/repositories/payment_repository.py) inyecta el modelo y espera contract_id único. [Servicio](https://github.com/tania-herrera/gymnasio_crud/blob/79c7d929d5c66ca6289177c38a752200de6f3de9/gym/api/services/payment_service.py) usa amount Decimal y payment_date datetime con zona. Falta la clase con id, restricción de unicidad y acceso inverso para 0..1 pago por contrato (CT-04). |
| ContractStatusHistory | Sin clase localizada. ER y CT-03/05 requieren id, FK contract_id (varios eventos), status, changed_at DATETIME y observation obligatoria en cancelled. Confirmar tipo temporal y PK de desempate. |

No hay nombres inversos confirmados para las FK de Contract ni para pagos o eventos. El método has_contracts de US-02 recorre relaciones dinámicamente. No asumir related_name, OneToOneField ni nombres de tablas como atributos Python.

### Estrategia inicial para la integración con los modelos reales

1. Una vez disponibles clases y migraciones en esta rama, verificar con _meta las FK, unicidad, tipos y accesores. Preparar datos válidos con pago por el precio íntegro del plan. Las escalas e importes distintos de las pruebas de serialización solo ejercitan el formato.
2. Empezar por T09-01/02/03/08/22 y T09-25. En el router existente comprobar Member y filtrar Contract por member_id. Usar select_related para instalment_plan y para el pago si existe relación uno a uno. Si es FK única, precargar los pagos de la página en una sola consulta. Mapear instalment_plan a plan.
3. Anotar con subconsultas correlacionadas por contract_id y OuterRef("pk") el estado del último evento ordenado por -changed_at, -id y los datos del último cancelled con el mismo orden. Evitar joins que multipliquen filas. Mantener el QuerySet ordenado por id hasta el corte del paginador. Comprobar el coste con páginas de uno y diez elementos.
4. Validar las filas de la página antes de producir la respuesta. En T09-10 y T09-24 cubrir también cancelación contradictoria con el estado terminal. Aplicar el 500 y logging de 5.4 sin delegar el error HTTP en el validador del esquema. T09-12/13/20 deben verificar datos, eventos y SQL sin escrituras. Confirmar T09-17/18 con valores ORM reales y T09-23 con OpenAPI de la ruta definitiva.

### Evolución de las pruebas de salida

La primera ejecución aislada superó 11 casos sin ORM sobre estados, cancelación, zona horaria, precisión, nulabilidad y formalización, entre ellos T09-09 a T09-11 y T09-17 a T09-18 de forma parcial. El contrato define cancelled como terminal. La selección de cuatro casos nuevos detectó tres fallos al aceptar cancellation con pending_start, active o expired. Se corrigió el validador para exigir coherencia en ambas direcciones. El cuarto caso utilizó NinjaAPI.create_response y verificó en el JSON la igualdad de formalization_date y payment.payment_date con su zona y los importes como cadenas. No se registró ninguna ruta. Los cuatro casos se incorporaron a la suite compartida de 15. La comprobación de `formalization_date` en la respuesta paginada se realizó posteriormente con la API auxiliar.

## 11. Consulta y HTTP con dependencias auxiliares · 16/12/2026

### Contraste documental

El [PR #50 de código](https://github.com/tania-herrera/gymnasio_crud/pull/50) describe el cambio de cuenta entre persona y socio. El [PR #36 documental](https://github.com/tania-herrera/gymnasio-wiki-sync/pull/36) recoge la propuesta de actualización del ER y los contratos. La comparación se refiere al estado de ambos al revisar `e5d3dbc`. La referencia funcional sigue siendo la Wiki publicada del apartado 2.

- El Diagrama ER pasa de 0.6 a 0.7. El registro de decisiones (base 1.3) aplica DEC-016 en la documentación de trabajo. La cuenta única y opcional pasa a Person y es obligatoria para el perfil Member. Member mantiene person_id único. En `develop` (9a4e740) la cuenta estaba en Member. La consulta depende de Member.pk y no de la cuenta del socio. JWT identifica al solicitante. En la revisión de referencia estaban pendientes la publicación y la integración de ese cambio.
- La versión 1.2 de Contratos de datos y API del 16/12 precisa CT-01 y CT-02 frente al 14/12. Se protegen nombre, duración y precio de planes contratados, se permite desactivar el plan y se excluye payment_frequency aunque aún figure en PR #40. US-09 consulta el plan histórico sin filtrar por status ni devolver payment_frequency.
- Se comprobó igualdad textual de CT-03 a CT-05. Las entidades de contratación, plan, pago e historial mantienen las relaciones y tipos necesarios. Sin cambios en vigencia, importes, formalización, estados ni cancelación para esta lectura.

### Implementación y aislamiento

El módulo `gym/api/routers/member_contracts.py` expone `register_member_contracts(router, member_model, contract_model, history_model)`. Siguiendo el modelo inyectado de US-08, la misma función sirve para pruebas e integración. No importa auxiliares ni se invoca desde la API de producción. La API local monta un Router bajo /api/members con JWTAuth heredado y el cliente de Ninja. La ruta relativa es /{member_id}/contracts.

Los entornos aislados usan SQLite en memoria o MySQL efímero, sin migraciones auxiliares. La persona con perfil de socio tiene cuenta en los datos de prueba. El alta de cuentas queda fuera de alcance. Los pagos de las pruebas ORM coinciden con el precio del plan.

Suposiciones locales que deberán contrastarse:
- Member y plan tienen relación inversa contracts. Contract tiene FK member, instalment_plan y venue. Solo se usan member_id e instalment_plan. Payment.contract es OneToOne con inversa payment. ContractStatusHistory.contract usa status_history, pero la consulta solo depende de contract_id.
- Las PK son enteras. Vigencia, eventos y pago usan DateTimeField con zona. Precio e importe auxiliares usan DecimalField(10,2). Confirmar la escala real del pago sin imponerla en la salida.
- select_related carga plan y pago. Tres subconsultas correlacionadas seleccionan el estado y la fecha y observación del último cancelled, sin multiplicar filas. _ContractPageSource ofrece len y corte al paginador nativo para contar en SQL y validar exclusivamente las filas de la página. Un error en una fila de esa página falla la respuesta completa.
- Los esquemas exigen texto no vacío en nombre del plan y observación de cancelación. Solo se captura ValidationError al construir la salida. Se registra PK, ubicación y tipo del fallo sin incluir valores ni trazas y se lanza HttpError(500, "Internal server error"). La ausencia permitida de pago da dos nulos.

### Evolución de la validación auxiliar

La primera ejecución falló por la ausencia del módulo. Tras implementar el registro inyectable pasaron tres pruebas de acceso, aislamiento, historial y pago opcional. Al incorporar paginación, OpenAPI e inconsistencias hubo dos éxitos y cinco fallos. Cuatro errores de validación se propagaban sin traducirse a HTTP 500 y se aceptaba una observación en blanco. La corrección incluyó el rechazo de planes sin nombre.

La ejecución histórica con 26 casos superados reunió las 15 pruebas compartidas como regresión por cambios en dos campos y los 11 casos HTTP/ORM auxiliares del apartado 9. Los siete casos ORM previos quedaron fuera de esa ejecución.

| Matriz | Evidencia en HTTP aislado con SQLite y MySQL |
|---|---|
| T09-01 a 07, 14, 15, 16, 19, 22 | JWT válido, ausente e inválido, 401/404/422, socio vacío, separación entre socios, 23 contratos, orden y conteo. Tamaño omitido, 1, 100 y desplazamientos 10, 20, 30. |
| T09-08 a 11, 17 y 18 | Historial transitorio, empate por PK, evento insertado después con fecha anterior, cancelación, zona, decimales, formalización igual al pago y representación defensiva sin pago. |
| T09-12, 13, 20, 25 | GET repetido equivalente. Instantáneas de cinco tablas sin cambios. Cuatro SELECT por petición medida (usuario JWT, existencia de socio, página con LIMIT y total), con 1 o 10 resultados y sin consultas por fila. |
| T09-23 | OpenAPI de prueba incluye seguridad, parámetros, descripción del recorte, items/count y formalization_date. Permanece la diferencia de valor predeterminado documentada en 5.1. |
| T09-24 | Seis respuestas 500 genéricas con logging y sin escrituras. Historial vacío, estado desconocido, solo estado transitorio como actual, evento posterior a cancelación, observación en blanco y plan sin nombre. |
| T09-21 | Condicionado a permisos adicionales. No se ha añadido una regla 403. |

### Paso a integración

Confirmar las relaciones de §10 y adaptar select_related si cambia el acceso inverso de pago. Si se exige pago obligatorio, cambiar su tratamiento defensivo. Registrar una vez en el router de socios pasando Member, Contract y ContractStatusHistory definitivos. Trasladar las comprobaciones locales a pruebas versionadas con fábricas de modelos reales. Verificar en la API integrada la matriz completa, precisión temporal, seguridad, efectos secundarios y rendimiento de las subconsultas en MySQL y CI. El recuento de SELECT en ambos motores no mide el coste de las subconsultas.

## 12. Propuestas de compatibilidad entre historias

Las configuraciones Django siguientes son propuestas de compatibilidad de US-09. Si ya existe una implementación compatible, se conserva y se adapta la lectura. Los apartados 10 y 11 identifican el código observado y las hipótesis de las pruebas.

### Fuentes y alcance

1. **ER publicado 0.6 y CT-02 a CT-05**. Definen entidades, claves, cardinalidades, significado de los datos y transiciones. No fijan los nombres de los accesores Django. El ER 0.7 de trabajo conserva las relaciones necesarias para esta lectura.
2. **Integrado en develop (9a4e740)**. Member, Person, Venue, JWT y router de socios. Reutilizar Member.pk y la autenticación existente.
3. **Trabajo pendiente**. PR #50 de código y #36 documental sobre la cuenta, PR #40 sobre InstalmentPlan y rama de US-08 con servicio y repositorio de pago inyectable. No se localizaron Contract ni ContractStatusHistory definitivos.
4. **Auxiliares**. Los nombres de §11 han funcionado con SQLite y MySQL. Los cuatro SELECT medidos dependen del acceso uno a uno al pago. La prueba no acredita el rendimiento con MySQL.
5. **Propuestas**. Aplicar los siguientes criterios solo donde falte una implementación. Las referencias a _id son atributos de FK Django y columnas del ER. Declarar la relación como member, por ejemplo, evita generar member_id_id.

### US-03 y US-06 · Identificación de Member

- **Configuración y motivo.** Reutilizar Member.pk entero como identificador de ruta. Separar el solicitante JWT del socio consultado. La FK del contrato apunta a Member, aunque cambie la ubicación de la cuenta.
- **Evidencia y estado.** Member y el router están integrados. DEC-016 mueve el vínculo a Person en la documentación de trabajo. La consulta probada solo comprueba la existencia de Member y filtra por member_id.
- **Beneficia a** US-03, US-06, US-07 y US-09. **Adaptación.** Si se integra PR #50, ajustar la creación de personas y socios en las pruebas. No cambiar la consulta por el traslado de user_id.

### US-02 · InstalmentPlan y condiciones históricas

- **Configuración y motivo.** Reutilizar id, name único, duration entero positivo en meses y price Decimal del plan. No filtrar por status ni depender de payment_frequency. Preservar el acceso histórico a planes desactivados.
- **Evidencia y estado.** CT-02 y PR #40 en revisión. El modelo propuesto usa DecimalField(10, 2). El esquema admite Decimal sin fijar una escala general.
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
- **Evidencia y estado.** CT-04, servicio y repositorio de US-08 (79c7d92) con contract_id único esperado. Modelo Payment pendiente. El auxiliar acredita unicidad y acceso inverso.
- **Beneficia a** US-07, US-08, US-09 y US-10. **Adaptación.** Si la inversa cambia, ajustar conjuntamente select_related y la lectura del pago. Si hay FK con restricción única e inversa de colección, precargar pagos para la página o consultarlos en bloque por contract_id. Verificar la unicidad real y repetir T09-11, 18 y 25. Nunca elegir arbitrariamente el primero de varios pagos.

### US-07 y US-21 · ContractStatusHistory, estados y cancelación

- **Configuración y motivo.** PK entera propia, contract como FK obligatoria de varios eventos a un contrato. Proponer related_name="status_history". Usar status con los valores de CT-03 mediante TextChoices o choices, changed_at DateTimeField con zona y observation TextField obligatorio con contenido para cancelled. Conservar los eventos históricos. No definir unicidad por contrato ni por el par contrato y fecha.
- **Selección.** pending_payment es transitorio. Los estados de salida son pending_start, active, expired y cancelled. Cancelled es terminal. Para leer el último evento usar el orden explícito siguiente sin imponer un orden global al modelo.

```python
events = ContractStatusHistory.objects.filter(contract_id=contract_id)
latest = events.order_by("-changed_at", "-pk").first()
```

- **Evidencia y estado.** CT-03 y CT-05, desempate y errores probados en SQLite y MySQL. El ejemplo ilustra el criterio para un contrato. El listado de US-09 usa subconsultas correlacionadas para no consultar una vez por fila. El modelo definitivo sigue pendiente.
- **Beneficia a** US-07, US-08, US-09 y US-21. **Adaptación.** Si existe una secuencia de negocio autorizada, usarla como desempate en ambas subconsultas y en T09-08. Una inversa distinta no afecta a US-09. Si cambian los códigos internos, mapearlos explícitamente sin inventar estados. Comprobar la precisión temporal y el plan de ejecución por contract_id, changed_at e id en MySQL antes de proponer índices adicionales.

## 13. Controles de aislamiento para la revisión

El control inicial en `0ed55f5` identificó seis archivos auxiliares excluidos, sin entradas en el índice ni en el historial revisado. No se detectaron migraciones de soporte ni importaciones locales en los candidatos. Las exclusiones locales no protegen archivos ya versionados. En cada entrega se contrastan con el índice, el historial y el contenido del cambio. Si cambian las rutas, las fixtures o los patrones de pytest, se revisa también el descubrimiento.

- [x] Los archivos publicados en `e5d3dbc` excluyen modelos provisionales, configuraciones auxiliares, migraciones de soporte, datos y evidencias privadas. El código de la aplicación y las pruebas compartidas no importan esos módulos.
- [x] Las 15 pruebas compartidas pasaron también en una copia sin auxiliares. Esta comprobación de independencia corresponde a los mismos casos del apartado 9.
- [x] El descubrimiento general excluye la suite local (apartado 14).
- [ ] En cada cambio de dependencias, verificar las exclusiones y los archivos efectivamente versionados, incluidos los cambios intermedios. Comprobar la independencia de los imports y repetir la validación afectada en un entorno limpio.
- [ ] Antes de integrar, verificar que la ruta usa los modelos definitivos, que las pruebas versionadas funcionan en CI sin auxiliares y que los resultados distinguen motor, ejecución y alcance. Conservar las evidencias privadas con control de integridad fuera del repositorio.

## 14. Descubrimiento de pruebas y compatibilidad con US-08

La exclusión de Git no impide que pytest recopile archivos con nombres de prueba. La suite ORM provisional se trasladó a un paquete local con nombre fuera de los patrones generales. Se conservaron las 13 funciones y sus 18 casos, con importación explícita de las fixtures de usuario y autenticación.

El control histórico de `pytest --collect-only` identificó 63 casos compartidos, incluidos los 15 de US-09, y ningún auxiliar. Tras el traslado se ejecutaron dos casos representativos (relaciones ORM y acceso HTTP/JWT) con resultado satisfactorio. Los otros 16 quedaron deseleccionados. El resultado de la regresión general ejecutada figura por separado en el apartado 9.

El [servicio y repositorio de US-08](https://github.com/tania-herrera/gymnasio_crud/commit/79c7d929d5c66ca6289177c38a752200de6f3de9) usan `contract.instalment_plan.price` y esperan unicidad de `contract_id`. La comparación auxiliar coincidió en `Payment.contract` como `OneToOneField`, inversa `payment`, `PROTECT`, `amount` como `DecimalField(10, 2)` y `payment_date` como `DateTimeField`. El commit de US-08 documenta el código compartido, pero no contiene los modelos provisionales. La configuración definitiva sigue pendiente de contraste.

## 15. Contraste entre motores y validación de Compose (16/12/2026)

### Integración auxiliar

Sobre el código de `e5d3dbc` se reutilizaron los modelos inyectados y los casos del §11. SQLite en memoria superó los 7 casos ORM y los 10 HTTP con datos. MySQL superó esos mismos casos y la comprobación de OpenAPI independiente del motor. Las pruebas de esquemas y paginación en memoria conservan la evidencia anterior.

La configuración auxiliar desactiva la carga de dotenv y descarta el host heredado. Con `DB_HOST=db` en el entorno de partida se verificaron SQLite en memoria y MySQL 8.4.13 mediante socket Unix privado, sin red ni puertos publicados. El servidor temporal usó almacenamiento en memoria, esquema exclusivo inicialmente vacío, InnoDB, `utf8mb4` y modo estricto. Django 6.1.3 y PyMySQL 1.2.4 mantuvieron la configuración temporal del proyecto (`USE_TZ`, `Europe/Madrid`).

En el primer intento, InnoDB rechazó la clave foránea a `auth_user` antes de que existiera la tabla (1824). Falló la preparación de los 17 casos con datos. OpenAPI pasó. El lanzador aplica primero las migraciones existentes en el esquema temporal verificado y después permite crear las tablas auxiliares. La ejecución completa posterior fue satisfactoria. Los contenedores temporales se retiraron.

| Comprobación | Resultado y alcance |
|---|---|
| T09-11 · Importes | Plan y pago coinciden en `119.95`. El ORM conserva los céntimos y ambos valores se serializan como cadenas con dos decimales. |
| T09-08/17 · Historial y fechas | Se seleccionó el último evento incluso con una inserción posterior fechada un microsegundo antes. En empate exacto prevaleció la PK mayor. El ORM conservó 654321 µs y el JSON emitió 654000 µs en ambos motores. La ordenación se resuelve antes de serializar. |
| Integridad | Ambos motores rechazaron un pago duplicado y un pago sin contrato válido. En SQLite se comprobó explícitamente la restricción diferida dentro de la transacción. |
| Intercalación | En el filtro ORM, `active` y `ACTIVE` fueron distintos en SQLite e iguales en MySQL con `utf8mb4_0900_ai_ci`. La igualdad SQL usada para buscar `cancelled` puede aceptar variantes de caja en MySQL. Deben confirmarse los códigos canónicos y su validación en el modelo real. |
| T09-12/13/20/25 · Lectura | Las seis consultas HTTP de paginación sobre 23 contratos mantuvieron el orden y ejecutaron cuatro SELECT por petición, sin escrituras ni consultas por fila. La repetición devolvió el mismo resultado y las instantáneas de cinco tablas coincidieron. Queda por medir el coste con índices y volúmenes definitivos. |

### Primera comprobación del entorno habitual de Docker Compose

La configuración efectiva seleccionó `db` y la imagen `mysql:8.4`. La instancia ya activa pertenecía a otro proyecto Compose del mismo repositorio. MySQL estaba saludable y coincidía con el auxiliar en versión, motor, intercalación y modo estricto. La API y phpMyAdmin estaban en ejecución. La sesión de diagnóstico de Django verificó el servidor por DNS e identidad y consultó las migraciones en modo de solo lectura.

| Contexto | Comprobaciones |
|---|---|
| Imagen activa | 18 migraciones aplicadas y ninguna pendiente para ese código. OpenAPI, documentación y los dos GET de ejemplo respondieron 200. Socios y sedes devolvieron 404 y sus rutas no figuraban en el esquema. |
| Código de US-09 | Un proceso temporal de Compose usó la red existente sin iniciar dependencias. La imagen carecía de `debug_toolbar`, importado por los ajustes del proyecto. Con código y dependencias locales montados en solo lectura, Django detectó 18 migraciones aplicadas y **una pendiente**, `api.0001_initial`. El cliente de Django obtuvo 200 en OpenAPI y 401 sin JWT en socios y sedes. |

La ruta de US-09 no figuraba en ninguno de los dos esquemas. El arranque ordinario de la API ejecuta migraciones automáticamente, por lo que se evitó reiniciar los servicios o levantar una segunda pila. La comprobación no acredita un arranque limpio de la imagen del checkout ni lecturas autenticadas sobre el esquema actualizado. No se aplicaron migraciones de desarrollo ni se sustituyeron volúmenes.

### Arranque limpio según la guía común (16/12/2026)

Se contrastaron los apartados 5, 6, 7, 8.12 y 9 de la [guía de instalación](https://github.com/tania-herrera/gymnasio-wiki-sync/blob/main/docs/wiki-editable/pendientes/Instalación-y-puesta-en-marcha-de-Gymnasio-CRUD.md) en Ubuntu 26.04.1 LTS sobre WSL2 con Docker 29.9.2 y Compose 5.6.1. La guía de Windows sitúa la ejecución en Ubuntu. La de macOS comparte el procedimiento de Compose, pero no se ha ejecutado en Darwin. El resultado corresponde a `e5d3dbc` y no certifica una instalación de `develop`.

| Referencia | Validación anterior | Arranque limpio |
|---|---|---|
| §5 y §8.12 | `docker compose config --format json` permitió comprobar servicios y host. El inventario con `docker ps` cubrió los contenedores activos. | `config --services` identificó db, phpmyadmin y api. `config --quiet` finalizó sin errores. Se ejecutó `up -d --build db phpmyadmin`, se confirmó MySQL saludable y se ejecutó `up -d --build api`. Se revisaron `ps -a` y los últimos 100 registros de db y api con salida filtrada. |
| §6 | La conexión de Django y las consultas de identidad del servidor acreditaron conectividad. El cliente Django del checkout no probó el servidor HTTP completo. | El shell de Django confirmó MySQL 8.4.13, `SELECT 1` devolvió `(1,)` y se verificaron esquema y servidor. phpMyAdmin, acceso a Admin tras redirección, Swagger y OpenAPI respondieron 200. Socios y sedes devolvieron 401 sin JWT. |
| §7.3 | La consulta del grafo de migraciones permitió detectar diferencias sin aplicarlas. | `showmigrations` mostró 19 migraciones aplicadas. `makemigrations --check --dry-run` indicó `No changes detected`. Tras el arranque automático, `migrate` indicó `No migrations to apply`. |

El contexto de construcción incluyó el Dockerfile y el código versionado, sin auxiliares. Se usaron un proyecto nuevo, imagen de API propia, red y volumen exclusivos, credenciales efímeras y puertos dinámicos en loopback. MySQL no publicó puertos. Se omitió el borrado inicial de §8.12. Solo se retiraron los recursos de la pila temporal al finalizar. La suite auxiliar del §15 usa otro procedimiento porque requiere modelos inyectados, un esquema vacío y un socket sin red. No se repitieron pytest ni los hooks. No se crearon cuentas ni se validaron operaciones autenticadas en la pila nueva.

**Orden de creación.** La dependencia intercambiable del usuario en `api.0001_initial` se respetó. Primero se aplicaron `contenttypes.0001_initial` y `auth.0001_initial`. Después de las migraciones de administración se aplicó `api.0001_initial` y se comprobaron las tablas `auth_user`, `api_company`, `person`, `api_venue` y `member`. La diferencia anterior de 18 frente a 19 migraciones corresponde a versiones distintas. El error 1824 se limitó a la sincronización de modelos auxiliares sin migraciones. No se justifica alterar las migraciones compartidas.

### Clasificación y seguimiento de los hallazgos

El error 1824 queda resuelto en el lanzador auxiliar y el funcionamiento de `api.0001_initial` queda comprobado. Los siguientes hallazgos se gestionan fuera del alcance de implementación de US-09.

- **Debug Toolbar · Defecto transversal confirmado, pendiente de PR independiente.** El Dockerfile ejecuta `uv sync --frozen --no-dev --group mysql`. La imagen resultante carece de `django-debug-toolbar`, declarado en `dev`. Los ajustes cargan la aplicación y el middleware y las URL importan la barra incluso con `DEBUG=False`. Se reprodujo el fallo de importación al inicializar Django directamente. En Compose, `uv run` instaló 17 paquetes durante el arranque y la barra quedó disponible. Para un PR independiente se propone condicionar conjuntamente aplicación, middleware e importación de URL a un modo de depuración con la dependencia disponible. Verificar el arranque sin sincronización ni red de descarga y la barra en desarrollo. Si se quiere evitar la sincronización implícita de Compose, comprobar por separado `uv run --no-sync` con las dependencias de MySQL incluidas en la imagen.
- **Recursos estáticos · Advertencia confirmada, pendiente de revisión independiente.** Django emitió `staticfiles.W004`. La configuración resuelve `/assets` en la imagen y el Dockerfile solo copia el árbol de la aplicación. Revisar la inclusión de los recursos versionados en esa ruta. El aviso no impidió iniciar los servicios.
- **Estados (CT-03 y CT-05) · Riesgo pendiente de contraste con los modelos definitivos y de propuesta transversal.** El historial definitivo no existe en la referencia integrada. La salida de US-09 valida literales exactos. Un evento histórico escrito como `CANCELLED` podría entrar en la subconsulta de cancelaciones solo en MySQL y provocar una incoherencia con un estado posterior válido. Es un riesgo de integración. Al incorporar el historial, proponer un PR que centralice los cinco códigos de CT-03, valide entradas y transiciones y rechace escrituras no canónicas. `pending_payment` solo es transitorio. Ni `TextChoices` ni un simple `CHECK IN` con igualdad insensible a mayúsculas garantizan el formato. Evaluar una restricción de pertenencia con comparación exacta por motor, incluida longitud, sin cambiar la intercalación global. Probar escrituras directas, masivas y actualizaciones con variantes de caja y espacios en ambos motores.
- **Precisión JSON · Comportamiento identificado sin incumplimiento funcional de US-09.** Con el mismo instante, el ORM recuperó los seis dígitos almacenados y la comparación distinguió un microsegundo. En una comprobación sin SQL, Pydantic 2.14.4 mantuvo `.654321` en Python y en su JSON directo. El `JSONRenderer` de Django Ninja 1.8.0 usa `NinjaJSONEncoder`, que hereda de `DjangoJSONEncoder` de Django 6.1.3. Este último trunca la fracción a `.654`. Se confirmó el resultado con el renderizador de la API. US-09 ordena en SQL y no exige seis dígitos en JSON. Dos eventos distintos pueden compartir marca visible.
- **Ampliación propuesta de [PTEC-002](https://github.com/tania-herrera/gymnasio-wiki-sync/pull/33).** Documentar por separado precisión de persistencia, comparación y transporte. Mantener fecha simple o fecha-hora ISO 8601 con zona según el tipo. Acordar por contrato los dígitos fraccionarios y el tratamiento de la fracción descartada. No deducir unicidad ni orden total de la marca serializada. Incluir ejemplos con fracción, empate visible y conversión de zona antes de valorar cambios globales.

### Integración definitiva en ambos motores

Cuando estén disponibles los modelos y migraciones compartidos, se ejecutarán en SQLite y MySQL las pruebas versionadas de la matriz aplicable sobre la API registrada. Se contrastarán los resultados y se documentarán las diferencias de integridad, precisión y rendimiento. La CI de integración deberá verificarse sobre esa versión.
