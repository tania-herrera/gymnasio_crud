# US-09 · Plan técnico y de pruebas

> **Estado:** documento de trabajo inicial; no es una especificación aprobada ni evidencia de implementación.
> **Historia:** [Issue #24 · Consultar el estado de las cuotas de un socio](https://github.com/tania-herrera/gymnasio_crud/issues/24)
> **Rama:** `feat/US-09-consultar-contrataciones`
> **Base de la rama:** `develop`, commit `18457fa68f21686ed94cb2ebef8d934ae462cc7b` (consulta del 15/12/2026).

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

### 5.1. Operación

La matriz de Contratos de datos y API recoge como punto de partida:

`GET /members/{member_id}/contracts`

La Issue #24 establece que durante el desarrollo se debe concretar y documentar el endpoint definitivo. Antes de darlo por cerrado se contrastarán en Contratos de datos y API y Diseño técnico:

- ruta y método definitivos;
- parámetros de paginación;
- orden de los resultados;
- estructura de la respuesta;
- validación del identificador y de los parámetros;
- autenticación y permisos;
- códigos y estructura de error.

La ruta anterior es una referencia de partida, no una declaración de que el contrato HTTP completo esté aprobado.

### 5.2. Consulta y composición de datos

La consulta tendrá que relacionar socio, contratación, plan, pago e historial de estados. El estado actual se resolverá a partir del evento más reciente de cada contratación. Para la cancelación se recuperará el evento `cancelled` y su observación.

Se revisará la consulta ORM para evitar consultas repetidas innecesarias y duplicación de contrataciones por relaciones de uno-a-muchos. La técnica concreta (por ejemplo, `select_related`, `prefetch_related`, subconsultas o composición en Python) se elegirá después de inspeccionar los modelos reales y medir la consulta; no se impone aquí una arquitectura adicional.

No se presupone que US-09 necesite un servicio o repositorio propio. Se seguirá la organización del backend y Diseño técnico, evitando capas sin responsabilidad real.

### 5.3. Forma de la respuesta

La respuesta debe permitir identificar la contratación y consultar el plan, sus fechas, el estado actual y los datos del pago; si está cancelada, debe incluir la fecha y observación del evento de cancelación.

No se fija todavía un JSON definitivo: debe contrastarse con el contrato HTTP compartido y los esquemas existentes antes de implementarlo.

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
| T09-14 | Autenticación | Respeta la configuración de autenticación y permisos acordada para el endpoint. |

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
- [ ] Concretar el contrato HTTP con las fuentes documentales responsables.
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
