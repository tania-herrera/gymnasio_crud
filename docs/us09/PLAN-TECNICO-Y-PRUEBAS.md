# US-09 · Plan técnico y de pruebas

> **Estado:** documento de trabajo inicial; no es una especificación aprobada ni evidencia de implementación.
> **Historia:** [Issue #24 · Consultar el estado de las cuotas de un socio](https://github.com/tania-herrera/gymnasio_crud/issues/24)
> **Rama:** `feat/US-09-consultar-contrataciones`
> **Base de la rama:** `develop`, commit `18457fa68f21686ed94cb2ebef8d934ae462cc7b` (consulta del 15/12/2026).  
> **Entorno local de trabajo:** Ubuntu (Linux), terminal Bash. Los comandos de trabajo deben expresarse para Bash/Ubuntu, no PowerShell.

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

## 5. Diseño técnico inicial

### 5.1. Operación y contrato HTTP

La matriz de Contratos de datos y API recoge como punto de partida:

`GET /members/{member_id}/contracts`

La ruta es una referencia inicial, no una declaración de que el contrato HTTP completo esté aprobado. La persona responsable de US-09 concretará durante la historia el método, la ruta, los parámetros, la validación, la respuesta y los errores, siguiendo las convenciones que estén realmente integradas en `develop`.

**Propuesta para US-09, pendiente de contrastar:**

- Método y ruta: `GET /members/{member_id}/contracts`.
- Paginación: reutilizar `LimitOffsetPagination` con los parámetros `limit` y `offset`. La documentación de Django Ninja permite configurar un límite máximo por operación con `@paginate(LimitOffsetPagination, max_limit=10)`; esta es la opción propuesta para que el cliente pueda solicitar menos de 10 registros, pero nunca más. Se deberá comprobar en la versión instalada (1.8.0) mediante una prueba de integración.
- Orden: establecer un orden determinista para que la paginación no cambie arbitrariamente entre consultas. El listado de socios en `develop` utiliza `.order_by("id")`; se tomará como patrón inicial y se confirmará con los modelos de contratación.
- Identificador: validar `member_id` conforme al tipo real del identificador.
- Parámetros de paginación: rechazar valores no válidos (por ejemplo, página menor que 1) con la respuesta de validación que aplique Django Ninja.
- Autenticación: respetar la autenticación JWT configurada globalmente en la API.
- Permisos adicionales: no inventar un 403 ni una regla de rol. Solo se documentarán si el backend o un acuerdo funcional establece permisos específicos para esta operación.

**Códigos HTTP propuestos, sujetos a comprobación con el comportamiento real del backend:**

| Código | Situación |
|---|---|
| 200 | Consulta correcta, tanto si hay contrataciones como si la colección está vacía. |
| 401 | Falta autenticación válida, conforme a la configuración JWT. |
| 404 | El socio solicitado no existe. |
| 422 | El identificador o los parámetros no superan la validación de entrada de Django Ninja. |
| 403 | Solo si se define e implementa una restricción de permisos específica para esta operación. |

No se añadirá un código por anticipado si la convención integrada del backend resuelve el caso de otra manera. Los errores deberán mantener el formato que utilicen las rutas existentes.

### 5.2. Consulta y composición de datos

La consulta tendrá que relacionar socio, contratación, plan, pago e historial de estados. El estado actual se resolverá a partir del evento más reciente de cada contratación. Para la cancelación se recuperará el evento `cancelled` y su observación.

Se revisará la consulta ORM para evitar consultas repetidas innecesarias y duplicación de contrataciones por relaciones de uno-a-muchos. La técnica concreta (por ejemplo, `select_related`, `prefetch_related`, subconsultas o composición en Python) se elegirá después de inspeccionar los modelos reales y medir la consulta; no se impone aquí una arquitectura adicional.

No se presupone que US-09 necesite un servicio o repositorio propio. Se seguirá la organización observada en el código integrado en `develop` y en los PR revisados que correspondan a dependencias de esta historia. Un PR abierto puede aportar una referencia de implementación, pero no se tratará como funcionalidad integrada ni como convención definitiva hasta comprobar su estado y contenido.

### 5.3. Forma de la respuesta

Se propone un esquema de salida específico para US-09, coherente con la separación de esquemas por recurso que ya existe en el backend. No se propone imponer un único JSON de respuesta para todos los recursos.

**Ejemplo inicial para discutir, alineado con la respuesta observada del paginador (no es un contrato aprobado):**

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

El ejemplo sirve para discutir los campos y su anidación. Antes de implementarlo se comprobará qué metadatos devuelve el paginador configurado en Django Ninja y se ajustará la envoltura a esa respuesta real, sin crear una segunda convención de paginación.

Criterios de los campos:

- `formalization_date` se obtiene de `PAYMENT.payment_date` cuando existe el pago confirmado. No representa una fecha independiente almacenada en `CONTRACT`.
- `start_date` y `end_date` proceden de `CONTRACT`.
- `current_status` procede del último evento de `CONTRACT_STATUS_HISTORY`.
- `payment` representa el pago asociado, con los campos permitidos por el contrato. Su nulabilidad debe respetar las invariantes de formalización de CT-03 y CT-04; no se debe asumir que una contratación persistida sin pago sea un caso válido.
- `cancellation` será `null` si no existe evento de cancelación. Si existe, incluirá los datos disponibles del evento `cancelled`, por ejemplo `changed_at` y `observation`.

**Formato temporal propuesto:** utilizar ISO 8601. Para campos cuyo tipo real sea fecha-hora, serializar con hora y zona horaria, por ejemplo `2026-12-10T10:30:00Z`. Para campos cuyo tipo sea únicamente fecha, conservar el formato de fecha `YYYY-MM-DD`; no añadir una hora artificial. Confirmar los tipos en los modelos reales antes de cerrar los esquemas.

### 5.4. Validaciones, errores y permisos

La implementación deberá validar el identificador del socio y los parámetros de consulta antes de ejecutar la composición de datos. Se utilizará la validación de Django Ninja/Pydantic y el manejo de errores ya presente en los routers integrados.

Como mínimo se comprobará:

- identificador con formato y tipo válidos;
- socio inexistente;
- número de página válido;
- tamaño de página conforme al límite de 10;
- autenticación JWT;
- permisos adicionales únicamente si existe una regla definida para este endpoint.

Los códigos de la tabla anterior son una propuesta de trabajo. Se verificarán mediante pruebas contra el comportamiento real del backend y se ajustarán si las convenciones integradas establecen otra respuesta.

### 5.5. Solo lectura e idempotencia

US-09 es una consulta. No debe crear, actualizar ni eliminar contrataciones, pagos o eventos de historial; tampoco debe provocar transiciones de estado.

La idempotencia de esta operación GET se entiende como ausencia de efectos secundarios: repetir la misma consulta no modifica el estado del sistema. Si los datos de origen no cambian, las respuestas deben ser equivalentes. No se necesita una clave de idempotencia para esta lectura.

La verificación incluirá comparar los registros relevantes antes y después de la consulta y comprobar que no aparecen nuevos pagos ni eventos en `CONTRACT_STATUS_HISTORY`.

## 6. Matriz de pruebas prevista

| ID | Escenario | Comprobación esperada |
|---|---|---|
| T09-01 | Socio existente con una contratación | Devuelve una contratación y sus datos relacionados. |
| T09-02 | Socio con varias contrataciones | Devuelve todas las contrataciones del socio sin duplicados. |
| T09-03 | Socio existente sin contrataciones | Devuelve colección vacía. |
| T09-04 | Socio inexistente | Devuelve el error HTTP acordado. |
| T09-05 | Identificador inválido | Devuelve respuesta de validación coherente. |
| T09-06 | Parámetros de paginación inválidos | Devuelve respuesta de validación coherente. |
| T09-07 | Más de 10 contrataciones | Respeta el tamaño de página de 10 y permite recorrer los resultados. |
| T09-08 | Historial con varios eventos | Muestra como actual el estado del evento más reciente. |
| T09-09 | Historial que conserva `pending_payment` inicial | No lo presenta como estado actual si existe un evento posterior. |
| T09-10 | Contratación cancelada | Incluye fecha y observación del evento `cancelled`. |
| T09-11 | Pago asociado | Devuelve el pago único y su fecha e importe, cuando exista. |
| T09-12 | Repetición de la misma consulta | Devuelve información equivalente sin escrituras ni efectos secundarios. |
| T09-13 | Solo lectura | Los registros y conteos de las entidades consultadas permanecen sin cambios. |
| T09-14 | Autenticación | Sin credenciales válidas devuelve el código establecido por la configuración JWT (actualmente 401 en las rutas revisadas). |
| T09-15 | Respuesta de paginación | La envoltura y sus metadatos coinciden con el paginador real de Django Ninja y permiten recorrer las páginas. |
| T09-16 | Orden estable | Los resultados mantienen un orden determinista al recorrer páginas sin cambios en los datos. |
| T09-17 | Formato temporal | Los campos fecha-hora se serializan en ISO 8601 con zona horaria; los campos Date conservan solo fecha. |
| T09-18 | Fecha de formalización | `formalization_date` coincide con `PAYMENT.payment_date` del pago confirmado asociado; no se deriva de un campo inexistente en `CONTRACT`. |
| T09-19 | Validación de paginación | Los valores inválidos reciben la respuesta de validación coherente con Django Ninja. |
| T09-20 | Repetición y solo lectura | Repetir el GET no modifica contrataciones, pagos ni historial de estados. |
| T09-21 | Permisos específicos (si aplican) | Si se define una regla de autorización adicional, se prueba el rechazo correspondiente; si no existe, no se inventa un escenario 403. |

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
- [x] Crear la rama de trabajo de US-09 desde el commit actual de `develop`.
- [x] Registrar el alcance funcional y los escenarios de prueba iniciales.
- [ ] Revisar el material local de pruebas de US-08 y seleccionar qué patrón auxiliar se puede adaptar.
- [ ] Preparar en el equipo local los fakes, mocks, fixtures y configuración temporal; verificar que quedan fuera de Git.
- [ ] Contrastar modelos y relaciones cuando estén disponibles en la rama de trabajo o en `develop`.
- [ ] Contrastar con el equipo el contrato HTTP propuesto: endpoint, parámetros, esquema de respuesta, fechas y errores.
- [x] Verificar en el listado de socios de `develop` la envoltura `items`/`count` y los parámetros `limit`/`offset`.
- [ ] Verificar mediante prueba que `@paginate(LimitOffsetPagination, max_limit=10)` funciona en la versión instalada (1.8.0), limita la respuesta a 10 registros y conserva `items`, `count`, `limit` y `offset`.
- [ ] Confirmar los tipos reales de los campos temporales y aplicar ISO 8601 con zona horaria solo a los campos fecha-hora.
- [ ] Concretar el contrato HTTP de US-09 y registrar posteriormente los aspectos compartidos validados en Contratos de datos y API.
- [ ] Implementar la consulta en la estructura existente del backend.
- [ ] Ejecutar pruebas unitarias, ORM y API que correspondan.
- [ ] Verificar solo lectura, paginación e idempotencia.
- [ ] Revisar diff y estado de Git para confirmar que no se incluyeron auxiliares locales.
- [ ] Ejecutar CI y registrar resultados reales.
- [ ] Solicitar revisión mediante PR hacia `develop`, cuando la implementación esté probada.

## 9. Estado y límites

- La rama se crea desde `develop`; no se modifica `develop`.
- No se integra código de US-08.
- Este commit incorpora únicamente documentación de trabajo; no implementa el endpoint.
- No se han ejecutado pruebas de US-09 todavía.
- No se abre Pull Request en esta etapa.
- Los detalles técnicos no definidos permanecen como pendientes, no como decisiones aprobadas.
