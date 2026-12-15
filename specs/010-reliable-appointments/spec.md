# Especificación: Citas confiables para negocios de servicios

**Creada:** 2026-11-19
**Estado:** decisiones de producto D01–D32 registradas; T001–T003 completadas como puertas de diseño/inventario; tareas de implementación aún pendientes de aprobación; sin implementación de producto
**Origen:** [auditoría integral](../../docs/AUDITORIA_INTEGRAL_CITAS_2026-11-18.md), [banco de decisiones](../../docs/BANCO_DECISIONES_CITAS_2026-11-18.md), `specs/000-project-baseline/`, constitución y estado de 007/008/009.

## Propósito y límites

Turno permite a un dueño de negocios de servicios administrar citas desde el panel y atender clientes por WhatsApp. En esta fase el bot usa **solo menús guiados, sin IA ni interpretación libre**; las reglas de disponibilidad y las acciones son deterministas. Esta especificación reúne las correcciones verificadas de la operación actual e incorpora varios negocios por dueño con una sola persona que atiende: **el dueño**. El código vigente todavía limita a un negocio y enruta cada número WhatsApp a un negocio; esa es la brecha que debe cerrarse. WhatsApp sigue activo y Telegram pausado. La generalización sectorial de 008 no equivale a prometer compatibilidad con cualquier operación de citas.

Este documento define **qué debe lograrse**. Las decisiones tomadas están registradas en el banco D01–D32. Los márgenes de preparación y traslado son valores que cada dueño elige al configurar su operación; no se impone una cifra comercial global. No se activan recordatorios, Telegram, planes o métodos de pago por esta spec. Tampoco se añaden empleados, salas ni equipos.

## Historias de usuario y pruebas independientes

### US1 — Ver una misma cita a la hora correcta (P0)

Como dueño y cliente, quiero que una cita mantenga su hora y fecha de negocio al crearla, consultarla, moverla y verla en panel o WhatsApp.

**Prueba independiente:** crear una cita en el horario del negocio desde cada canal y comprobar que la confirmación, agenda, detalle y filtro del día representan el mismo compromiso.

**Aceptación:** (1) la misma cita muestra la misma hora local independientemente de la zona del navegador; (2) un bloqueo o cierre se evalúa contra esa misma hora; (3) una fecha inválida produce error y no se convierte en hoy; (4) datos históricos de convenio incierto se clasifican antes de cualquier conversión.

### US2 — Reservar y cambiar sin solapamientos ni cruces de negocio (P0)

Como operador, quiero que una reserva o reprogramación respete la capacidad real, el horario, el servicio y el negocio, aun si llegan solicitudes simultáneas.

**Prueba independiente:** dos solicitudes concurrentes compiten por el mismo intervalo; solo se confirma la capacidad disponible y ninguna cita referencia un cliente o servicio de otro negocio.

**Aceptación:** (1) panel y WhatsApp aplican la misma política al crear y mover; (2) se comprueba el intervalo completo, incluida preparación según D07 y traslado entre negocios según D20; (3) cancelar libera capacidad sin perder historial; (4) una solicitud perdedora recibe alternativa o conflicto claro, sin doble confirmación; (5) una cita del dueño en otro negocio impide ofrecer un intervalo incompatible sin revelar datos de su cliente; (6) al reactivar por corrección una cita cancelada o completada se revalida la capacidad.

### US3 — Conservar compromisos al editar catálogo, clientes y calendario (P0)

Como dueño, quiero modificar mi operación sin destruir, ocultar o cambiar silenciosamente citas existentes.

**Prueba independiente:** archivar un cliente o servicio con citas y cerrar una franja ocupada; las citas permanecen trazables y el dueño ve el impacto antes de confirmar el cierre.

**Aceptación:** (1) retirar una ficha de uso ordinario conserva citas y datos acordados cuando constan; (2) editar nombre, duración, preparación o precio no altera retrospectivamente compromisos nuevos o históricos verificados; cuando el término original de una cita anterior no puede demostrarse, se indica como no comprobado, nunca se presenta el catálogo actual como acuerdo histórico; las citas futuras activas con intervalo incierto requieren revisión explícita del dueño antes de ofrecer nuevas reservas en las fechas afectadas; (3) el cierre detecta toda cita que se solape, aunque empiece antes; (4) se exige la acción explícita definida en D05 para citas afectadas; (5) cambiar la dirección del negocio no cambia silenciosamente el lugar comunicado en citas futuras: el dueño ve las citas afectadas y elige si conserva el lugar anterior para ellas o aplica el nuevo con aviso al cliente.

### US4 — Continuar conversaciones y respetar suspensión (P0)

Como cliente y administrador, quiero que un reintento de WhatsApp no pierda ni duplique una reserva y que un negocio suspendido deje de operar.

**Prueba independiente:** simular fallo y reintento antes/después de crear la cita o enviar respuesta; comprobar un solo resultado de negocio y estado recuperable. Suspender un negocio y probar ingreso del canal.

**Aceptación:** (1) una suspensión impide nuevas acciones y envíos programados del negocio; (2) cada evento repetido recupera su resultado o termina de procesarse; (3) un error transitorio no queda registrado como éxito final; (4) el cliente recibe una respuesta compatible con el estado real, sin confirmar dos veces.

### US5 — Elegir una hora válida con claridad (P1)

Como cliente, quiero elegir mediante menús el servicio y luego una fecha/hora disponible, sin depender de interpretación libre de mensajes.

**Prueba independiente:** entrar por WhatsApp, elegir negocio si aparece el menú, servicio, fecha y hora mediante opciones explícitas; probar franja agotada y texto libre inesperado.

**Aceptación:** (1) el servicio precede a la oferta de horas; (2) fecha y hora se eligen con opciones explícitas y se confirma la selección antes de reservar; (3) texto libre inesperado conduce al paso guiado correspondiente sin inferir una fecha u hora; (4) una franja agotada se comunica como tal; (5) sin horario configurado no se anuncian cupos ficticios.

### US6 — Operar estados, avisos, límites y listados sin sorpresas (P1)

Como dueño, quiero que los estados, cambios, límites de uso y listados reflejen lo que realmente ocurre.

**Prueba independiente:** cambiar/cancelar una cita, corregir un estado erróneo y revisar el aviso y resumen; alcanzar un límite durante un flujo y consultar una agenda con muchos registros.

**Aceptación:** (1) estados y transiciones son válidos, una cita futura no se completa y una corrección deja auditoría; (2) el campo de notas desaparece de los formularios mientras no exista soporte; (3) el dueño sabe si el cliente fue avisado o necesita contacto manual; (4) las cuotas no confunden protección técnica con límite comercial ni cortan silenciosamente un turno; (5) los listados admiten paginación y filtros, sin imponer tope arbitrario de citas; (6) el acceso del dueño limita intentos por cuenta y origen.

**Avisos de citas:** las respuestas a acciones iniciadas por el cliente identifican el negocio y usan la dirección guardada en la cita. Un cambio/cancelación iniciado por el dueño solo se marca como enviado cuando exista una ruta de salida y evidencia del proveedor; si el canal no está probado o no hay una plantilla aprobada/configurada para una conversación fuera de ventana, el sistema indica que no envió aviso y solicita contacto manual. Nunca se reutiliza una plantilla de recordatorio como plantilla de cambio sin comprobar su aprobación y contenido.

### US7 — Saber cuándo el negocio está listo (P1)

Como dueño, quiero distinguir preparación para citas manuales de preparación para atenderlas por WhatsApp.

**Prueba independiente:** completar perfil, servicio y horario sin canal probado; el panel permite identificar preparación manual y no declara listo el canal. Luego completar un intercambio real de entrada y salida por el número vinculado, registrar su resultado y comprobar que solo el negocio probado obtiene el estado correspondiente.

**Aceptación:** el panel distingue configuración guardada, conexión probada y operación comprobada; el estado «WhatsApp comprobado» requiere evidencia persistida de un intercambio real de entrada y salida asociado al número y negocio correctos, y se invalida si cambia el vínculo relevante. No afirma entrega de mensajes ni gasto real cuando falta evidencia. La aceptación comercial pendiente T033 de 007 se ejecuta con datos de prueba identificados antes de cerrar esa fase.

### US8 — Administrar varios negocios con una agenda compartida del dueño (P0)

Como dueño que atiende personalmente en varios lugares, quiero crear y configurar mis negocios y evitar compromisos incompatibles entre ellos. Como cliente, quiero elegir el negocio correcto desde el mismo número de WhatsApp cuando haya varios.

**Prueba de integración tras US1 y US2:** crear dos negocios para el mismo dueño con horarios, servicios y direcciones diferentes; entrar por un mismo WhatsApp, elegir uno y reservar; intentar otra cita incompatible en el segundo; probar traslado, suspensión y edición de horarios. El alta, aislamiento y menú pueden comprobarse antes, pero no cierran US8 sin la reserva y el traslado entre negocios.

**Aceptación:** (1) un dueño puede crear varios negocios sin máximo comercial fijo; cada negocio conserva sus datos y citas aislados; puede reutilizar el mismo teléfono público de contacto en varios de sus negocios sin que ese dato determine el dueño ni el enrutamiento del canal; (2) con un solo negocio activo, WhatsApp entra directamente al flujo normal; con varios, muestra nombre y dirección cuando está registrada, e indica claramente cuando falta; exige elegir uno antes de consultar servicios u horas y no ofrece opciones indistinguibles sin que el dueño corrija sus datos visibles; si no hay ninguno activo, informa que no hay negocios disponibles y no ofrece servicios, horarios ni reservas; (3) una cita en cualquier negocio del dueño bloquea solapamientos y respeta el traslado único configurable entre lugares; para abrir reservas del segundo negocio primero debe elegir ese margen; al aumentar ese margen, se muestran incompatibilidades con citas futuras y el valor anterior sigue vigente hasta resolverlas explícitamente; (4) horarios de negocio superpuestos muestran advertencia y requieren corrección o confirmación explícita, sin autorizar dobles reservas; (5) negocios suspendidos no aparecen como reservables; (6) el dueño puede cambiar el negocio que administra en el panel sin mezclar datos; (7) empleados, recursos independientes y turnos que cruzan medianoche quedan fuera; (8) el administrador de plataforma puede vincular y reasignar el número al dueño con control de permisos, conflicto y trazabilidad, sin exponer identificadores técnicos al dueño.

## Requisitos funcionales

| ID | Requisito comprobable | Hallazgos |
|---|---|---|
| FR-01 | Entrada, almacenamiento, lectura y filtros de cita usan un contrato horario único y la zona operativa del negocio; el histórico se clasifica antes de corregirse. | A01 A09 A22 |
| FR-02 | Crear y mover una cita comprueba en una operación consistente el intervalo, la capacidad global del dueño, horario, cierres, traslado y pertenencia de cliente/servicio al negocio elegido. | A02 A03 A08 A24 |
| FR-03 | Cancelar conserva historial y libera el intervalo para una nueva reserva. | A30 |
| FR-04 | Archivar o retirar clientes y servicios de la operación normal conserva citas. Las citas nuevas guardan los términos acordados; las anteriores solo se etiquetan como verificadas si existe evidencia de esos términos. Si no existe, se muestran como no comprobados; una cita futura activa sin intervalo verificado impide ofrecer nuevas reservas que puedan coincidir con el día local de esa cita, también desde otros negocios del dueño y considerando traslado, hasta revisión explícita. | A04 A05 A11 |
| FR-05 | Antes de un cierre se muestran las citas afectadas por solapamiento total o parcial y se aplica la decisión explícita del dueño. | A08 |
| FR-06 | Suspensión bloquea ingreso de conversación, mutaciones y trabajos de salida del negocio. | A06 |
| FR-07 | Reintentos del canal recuperan un resultado idempotente y distinguen procesando, procesando vencido, completado, recuperable y entrega desconocida. El operador autorizado puede consultar conteos agregados sin contenido de mensajes ni identificadores de clientes; una falla transitoria no se presenta como éxito. | A07 |
| FR-08 | La antelación mínima/máxima es configurable por negocio; inicialmente no hay límites salvo horario, capacidad y no reservar en el pasado. El calendario permite navegar fechas futuras sin corte arbitrario y no hay tope comercial de citas. | A10 A23 |
| FR-09 | Los inicios se ofrecen cada 15 minutos inicialmente, con incremento editable por negocio; cada servicio exige elegir su margen de preparación, que ocupa capacidad y debe terminar dentro del horario. Los servicios existentes sin elección verificable requieren revisión explícita del dueño antes de ofrecer nuevas reservas; las citas anteriores conservan los términos verificables y señalan los desconocidos, sin asignar un margen histórico por suposición. | A17 |
| FR-10 | Estados, transiciones y permisos están definidos; una corrección de cancelada/completada es explícita y auditable, y revalida capacidad si vuelve a ocupar agenda. Una cita futura no se completa; fechas inválidas se rechazan. | A12 A15 |
| FR-11 | El flujo conversacional solo usa menús guiados para negocio, servicio, fecha y hora; primero se selecciona el servicio y después se consultan horas compatibles. No hay desvío a NLU/IA ni atajos de texto libre para reservar. Texto inesperado vuelve al menú o conserva el paso activo con una respuesta segura, sin inferir fecha/hora. El límite diario no interrumpe un flujo ya iniciado; una franja agotada informa el estado y ofrece otra fecha navegable. Antes de crear, se revalida el horario y la operación transaccional es la autoridad final. | A18 A19 |
| FR-12 | Sin horario semanal confirmado el sistema no ofrece cupos ficticios: una regla ausente se distingue de un día cerrado, una excepción de apertura explícita sí puede habilitar su fecha y el alta del perfil conduce a configurar el horario. El estado de preparación del negocio refleja perfil, catálogo, horario y canal. | A16 A28 |
| FR-13 | Clientes se identifican por teléfono normalizado dentro del negocio. La normalización solo quita formato, no infiere prefijo de país; `tg:` se preserva. Antes de crear, reactivar o cambiar un teléfono, el dueño ve las fichas coincidentes y no se crea una ficha paralela. La unión exige que el dueño elija la principal, traslada citas y lista de espera, archiva las secundarias y deja trazabilidad; el canal no elige silenciosamente la primera coincidencia. | A20 |
| FR-14 | El campo de notas se retira de los formularios de citas en esta fase para no aparentar una persistencia inexistente. | A21 |
| FR-15 | Cambios/cancelaciones del dueño muestran al operador el resultado de comunicación; recordatorios, cuando se autoricen, se vinculan a la versión vigente de la cita. | A13 A14 |
| FR-16 | Protección de acceso y cuotas usa límites adecuados por cuenta, negocio y origen; los listados grandes tienen paginación/filtros. | A23 A27 A31 |
| FR-17 | El panel distingue “listo para citas manuales”, “canal configurado” y “WhatsApp comprobado”; este último estado exige evidencia persistida de un intercambio real de entrada y salida del número y negocio vinculados y deja de ser válido si cambia ese vínculo. T033 de 007 conserva su puerta de cierre propia. | A28 A29 |
| FR-18 | El dueño puede administrar varios negocios con datos aislados y una sola agenda personal de capacidad uno; no se exige plan de pago ni máximo comercial fijo. | A24 A25 |
| FR-19 | El mismo número de WhatsApp de un dueño puede atender sus negocios: sin menú si solo uno está activo; con menú de nombre y dirección cuando exista si hay varios. Si falta la dirección se indica sin inventarla; si dos opciones no se distinguen con sus datos visibles, se bloquea su selección hasta que el dueño las diferencie. Si no hay negocios activos, informa la indisponibilidad y no consulta ni modifica datos de negocio. La selección precede a cualquier consulta o mutación del negocio cuando hay varios. | A24 A25 |
| FR-20 | El dueño configura un margen único de traslado para cambiar entre cualquiera de sus negocios antes de abrir reservas en el segundo; disponibilidad y reprogramación lo consideran en ambas direcciones y zonas horarias. Al editarlo, se previsualizan las citas futuras afectadas; si el nuevo margen las vuelve incompatibles, no se activa hasta resolver esas citas mediante acciones explícitas. Las citas nunca se mueven ni cancelan automáticamente. | A24 A01 |
| FR-21 | Al editar horarios de negocios del mismo dueño se advierten superposiciones y citas afectadas; la confirmación del horario no permite solapar citas confirmadas. | A08 A24 |
| FR-22 | La UI del dueño permite seleccionar el negocio administrado; servicios, clientes, horarios, agenda, métricas y configuraciones se mantienen por negocio. | A25 A27 |
| FR-23 | Soporte para empleados, salas/equipos, pagos y citas que cruzan medianoche queda expresamente fuera de esta fase. | A24 A26 |
| FR-24 | Toda confirmación o aviso por el número compartido identifica claramente el negocio elegido y la dirección de esa cita cuando consta, no una dirección actual del negocio que pueda diferir. Una dirección histórica no comprobable se indica al dueño para revisión, sin inventarla en avisos al cliente. | A14 A25 |
| FR-25 | Solo el administrador de plataforma asigna o reasigna el Phone Number ID al dueño desde `/admin`; la operación comprueba permisos y conflictos, migra o retira el vínculo anterior de forma trazable y muestra el estado sin presentar IDs técnicos al dueño. | A24 A25 |
| FR-26 | El teléfono público de contacto del negocio puede repetirse entre negocios del mismo dueño; no se usa como identidad de dueño, clave única de negocio ni destino del webhook. El enrutamiento WhatsApp usa el Phone Number ID vinculado por el administrador y conserva el aislamiento por negocio. | A24 A25 |
| FR-27 | Cada cita nueva conserva la dirección comunicada al reservar, si existe. Al cambiar la dirección de un negocio, el dueño ve las citas futuras afectadas y elige conservar su dirección previa o aplicar la nueva a esas citas; si la aplica, se intenta avisar a cada cliente y se muestra el resultado o la necesidad de contacto manual. Las citas antiguas sin dirección verificable requieren revisión antes de afirmar un lugar anterior. | A14 A24 |

## Entidades y reglas de dominio

- **Cita:** negocio, cliente, servicio, instante, estado, dirección comunicada cuando exista y términos acordados con procedencia verificable; los términos o la dirección histórica que no puedan demostrarse quedan marcados como no comprobados. El intervalo ocupado depende de duración/preparación y de D01/D07; una cita futura activa con intervalo incierto bloquea nuevas reservas en las fechas afectadas hasta revisión del dueño.
- **Agenda del dueño:** capacidad uno compartida por sus negocios; los horarios y servicios de cada negocio delimitan dónde puede ofrecer citas, mientras el traslado impide transiciones imposibles entre lugares.
- **Horario y cierre:** reglas y excepciones de negocio; su efecto sobre citas existentes depende de D05.
- **Evento de canal:** identificador de origen, estado de procesamiento y resultado recuperable para reintentos.
- **Identidad de cliente:** teléfono normalizado por negocio; reconciliación de duplicados según D12.
- **Negocio y pertenencia:** un dueño tiene varios negocios; cada uno mantiene identidad, dirección opcional, teléfono público de contacto reutilizable, zona, horario, catálogo, clientes y citas aislados. El dueño selecciona contexto en el panel. El teléfono público no es clave de identidad ni de enrutamiento.
- **Vínculo WhatsApp:** un número pertenece al alcance del dueño y puede mostrar sus negocios activos. La selección del cliente fija el negocio de la conversación antes de operar.
- **Traslado:** margen único configurable por dueño para cambiar entre sus negocios, requerido antes de ofrecer citas en un segundo negocio.

## Decisiones registradas y detalles pendientes

Las elecciones y su evidencia están en el [banco de decisiones](../../docs/BANCO_DECISIONES_CITAS_2026-11-18.md). D01–D10 y D12–D15 siguen la opción A; D11 es solo menús guiados sin IA; D16-B está acotada al dueño como único prestador; D17-B permite varios negocios ahora sin pago; D18-A excluye turnos nocturnos. D19–D30 fijan número compartido, selección de negocio, traslado único requerido para un segundo negocio, advertencia de horarios, ausencia de máximo comercial, pago diferido, antelación inicialmente libre, incremento de 15 minutos por negocio, preparación elegida por servicio y contenida en horario, retiro de notas y corrección auditable de estados. D31–D32 fijan el tratamiento de citas futuras al cambiar traslado o dirección. D02/D03 exigen inventario verificable de datos existentes antes de migrar. El plan técnico debe detallar la matriz de transiciones, validaciones y migraciones sin cambiar estas políticas.

El aviso único alrededor de 24 horas se implementa por versión de cita en T035; reprogramar una cita deja pendiente el aviso de su nueva versión. Esto no reactiva el cron. La aceptación T033 de 007 ya se verificó; la prueba real de WhatsApp en #3 sigue abierta. Ninguna tarea de esta spec activa producción.

## Fuera de alcance

Pagos, facturación, empleados que atienden, salas/equipos con capacidad propia, citas entre medianoches, inventario, historia clínica, reglas sectoriales, reactivar Telegram, activar recordatorios, borrar datos históricos o de producción, soporte universal de todos los negocios con citas. 008 y 009 conservan su propio alcance actual; 010 cambia el enrutamiento del número cuando se implemente.

## Criterios de éxito y verificación

- **SC-01:** 100 % de escenarios de creación, edición y lectura probados entre panel y WhatsApp conservan la misma hora local de negocio y fecha de agenda.
- **SC-02:** 0 dobles confirmaciones o referencias entre negocios en escenarios concurrentes, de reintento y de pertenencia de dos negocios.
- **SC-03:** 100 % de retiros ordinarios de clientes/servicios con citas preservan esas citas; los términos verificables permanecen intactos y los históricos no demostrables se indican como no comprobados, sin inventar acuerdos.
- **SC-04:** 100 % de cierres con citas afectadas muestran el impacto y exigen la decisión definida; ningún cierre silencioso modifica compromisos.
- **SC-05:** 100 % de escenarios de suspensión y reintento ejercitados producen un resultado trazable y coherente con el estado del negocio.
- **SC-06:** el recorrido de preparación, selección de servicio/hora, cambio y cancelación se completa sin ofrecer cupos ficticios ni declarar verificado un canal solo por guardar identificadores.
- **SC-07:** con cero, uno y varios negocios activos del mismo dueño, el 100 % de escenarios probados muestran el menú solo cuando corresponde, indican dirección ausente sin inventarla, impiden opciones indistinguibles, informan indisponibilidad si no hay ninguno, conservan el negocio elegido y aíslan sus datos.
- **SC-08:** el 100 % de escenarios probados de dos negocios rechazan citas incompatibles por solapamiento o traslado; una advertencia de horario o una edición rechazada del margen no cambia esa garantía.
- **SC-09:** un negocio nuevo ofrece inicios cada 15 minutos hasta que el dueño cambie el incremento; ningún servicio nuevo o existente sin margen de preparación elegido se ofrece para nuevas reservas y ningún segundo negocio acepta reservas sin margen de traslado elegido. Las citas existentes conservan sus términos verificables; los términos históricos no demostrables se indican como desconocidos, sin inventarlos.

Estos criterios son de **aceptación futura**, no resultados medidos hoy. Se verificarán con pruebas de comportamiento y recorridos guiados, sin atribuir la frecuencia real de incidentes a producción.
