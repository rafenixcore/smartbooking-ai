# Banco de decisiones para Turno — 18 de noviembre de 2026

Este banco acompaña `AUDITORIA_INTEGRAL_CITAS_2026-11-18.md`. **No es una autorización de implementación.** Las opciones originales se conservan como historial de la deliberación; la tabla siguiente registra las respuestas del dueño del producto el 19/11/2026. La especificación propuesta está en `specs/010-reliable-appointments/`. Los valores que configura cada dueño se elegirán en su operación; los contratos técnicos se completarán en T001–T003 antes de programar, sin imponer una cifra comercial arbitraria.

## Decisiones adoptadas el 19/11/2026

| ID | Elección | Alcance preciso |
|---|---|---|
| D01 | A, ampliada | Un solo prestador por dueño; cada negocio tiene horario propio y la capacidad del dueño se comprueba globalmente entre todos sus negocios. No hay empleados ni recursos compartidos en esta fase. |
| D02 | A | Zona IANA por negocio; citas nuevas como instantes reales y presentación local. |
| D03 | A | Inventariar y clasificar datos antiguos antes de decidir cada conversión; no desplazar todo por igual. |
| D04 | A | Una operación transaccional común para crear y mover desde panel y WhatsApp. |
| D05 | A | Un cierre muestra citas afectadas y exige decisión explícita. |
| D06 | A | Antelación mínima/máxima configurables por negocio, sin límites iniciales salvo horario, capacidad y no reservar en el pasado; límite diario solo si representa capacidad real. |
| D07 | A | Incremento de inicios configurable **por negocio**, inicialmente 15 minutos; preparación configurable **por servicio**, elegida al crearlo y contenida dentro del horario. No implica ejecutar un cron cada minuto. |
| D08 | A | La cita conserva términos acordados del servicio. |
| D09 | A | Archivar/desactivar en uso normal sin borrar citas. |
| D10 | A | Estados cerrados, transiciones y reglas temporales; una cancelación o finalización errónea se corrige mediante acción explícita, auditoría y nueva comprobación de disponibilidad si vuelve a ocupar agenda. |
| D11 | Respuesta propia | Solo menús guiados en esta etapa; no usar IA ni interpretación libre para el bot. Seleccionar negocio, servicio, fecha y hora con opciones explícitas. |
| D12 | A | Normalizar teléfonos por negocio y unir duplicados de forma guiada, conservando citas. |
| D13 | A | Aviso de cambio/cancelación con resultado visible; contacto manual si WhatsApp no está probado. |
| D14 | A | Preparación manual separada de canal configurado/probado. |
| D15 | A | Límites técnicos separados y recuperables; listados paginados. |
| D16 | B, acotada | En esta fase el dueño es el único prestador y puede atender en varios de sus negocios/lugares. Su agenda global impide choques; no se incluyen empleados, salas ni equipos. |
| D17 | B, acotada | Un dueño puede crear varios negocios en esta fase. Cada uno conserva servicios, horario, dirección y citas; mismo número WhatsApp para sus negocios. Plan y método de pago van a otra fase. |
| D18 | A | No se prometen citas que crucen medianoche en esta fase. |

### Reglas adicionales decididas durante las preguntas

- **D19 — Entrada por WhatsApp:** un número sirve a los negocios de un mismo dueño. Si hay **uno** activo, se entra directo; si hay **varios**, un menú guiado muestra nombre y dirección y el cliente elige antes de ver servicios/horas. El estado de conversación conserva la selección; solo se muestran negocios activos del dueño.
- **D20 — Traslado:** el dueño configura **un margen único** de traslado entre cualquiera de sus negocios. Al añadir un segundo negocio debe elegirlo antes de abrir reservas en él. La comprobación global de citas incluye ese margen al cambiar de lugar.
- **D21 — Horarios superpuestos:** antes de guardar horarios de negocios distintos, advertir qué se superpone y permitir corregir o confirmar explícitamente. Esa confirmación no autoriza citas simultáneas ni elimina el margen de traslado.
- **D22 — Cantidad de negocios:** sin máximo comercial fijo en esta fase; mantener controles técnicos contra abuso y navegación que funcione con muchos negocios.
- **D23 — Pago:** plan de pago, precios y método de pago se difieren a otra fase. No condicionan activar multi-negocio; la constitución se enmendó el 19/11/2026.
- **D24 — Antelación inicial:** ningún mínimo/máximo al crear el negocio; el dueño puede configurarlos después. La navegación del calendario no debe cortar arbitrariamente fechas futuras.
- **D25 — Incremento inicial:** 15 minutos por negocio, editable. Define la rejilla de horas ofrecidas, no la duración ni el margen de preparación y no altera el cron.
- **D26 — Traslado inicial:** no asumir 0 minutos para un segundo negocio; pedir al dueño su margen único antes de habilitar allí nuevas reservas.
- **D27 — Preparación por servicio:** al crear un servicio, el dueño elige explícitamente su margen; puede ser cero si lo decide. El margen ocupa capacidad además de la duración.
- **D28 — Cierre:** duración y preparación deben finalizar dentro del horario del negocio.
- **D29 — Notas:** retirar el campo de notas de citas de esta fase, pues hoy parece guardarse y se descarta. No almacenar notas hasta un alcance posterior explícito.
- **D30 — Corrección de estado:** permitir corregir una cancelación o finalización errónea con acción explícita, rastro de auditoría y revalidación atómica si la cita vuelve a ocupar agenda. Una cita futura nunca puede marcarse como completada.

### Reglas incorporadas el 19/11/2026 al cerrar discrepancias finales

El dueño del producto pidió resolver estas reglas antes de implementar; se documenta la elección aplicada sin atribuirle una opción de respuesta que no seleccionó expresamente.

- **D31 — Edición del traslado:** antes de activar un margen distinto se muestran incompatibilidades con citas futuras activas de todos los negocios. Si el aumento genera conflictos, el margen anterior sigue vigente hasta que el dueño resuelva esas citas mediante acciones explícitas; ninguna cita se mueve o cancela automáticamente.
- **D32 — Edición de dirección:** una cita nueva conserva la dirección comunicada, si existe. Al cambiar el perfil se muestran las citas futuras afectadas; el dueño elige cuáles conservan su lugar y cuáles reciben la dirección nueva, con aviso de resultado visible o contacto manual. Una dirección histórica sin evidencia no se presenta como lugar originalmente acordado.

**Estado de detalle:** la dirección de producto está decidida. Las cantidades que cada dueño elige para antelación, preparación y traslado son datos de configuración; no hay que fijarlas globalmente aquí. El plan técnico debe explicitar la matriz de transiciones, las validaciones de valores y el tratamiento de datos históricos antes de implementar, sin cambiar estas decisiones.

## Decisiones necesarias para diseñar reservas correctas

### D01. ¿Qué representa la capacidad reservable en la primera versión confiable? — A02, A24

- **A (recomendada):** una agenda de capacidad uno por negocio en el MVP, con un modelo de intervalos preparado para asignar profesionales o recursos más adelante.
- **B:** profesionales/recursos desde esta fase; cada cita asigna una persona o recurso concreto.
- **C:** capacidad numérica configurable por servicio, sin asignación individual.

**Motivo:** hoy la unicidad por `(service_id,date)` no representa ninguna de las tres reglas. A conserva el alcance comercial actual y evita presentar como soportado un negocio con varias personas. Si ya hay clientes objetivo que trabajan simultáneamente, B debe anticiparse. [Square distingue calendarios de personal y recursos](https://squareup.com/us/en/appointments/features/multi-location).

### D02. ¿Cómo se interpretarán las horas nuevas? — A01, A09, A22

- **A (recomendada):** zona IANA del negocio para entrada y presentación; guardar un instante UTC real y devolver explícitamente el instante y la zona aplicable.
- **B:** una sola zona fija Santo Domingo para todos los negocios, con la misma conversión correcta a UTC.
- **C:** conservar el convenio actual de hora local etiquetada UTC.

**Motivo:** A corrige la discrepancia y permite sedes/negocios en distintas zonas sin confundir el reloj del navegador. B puede servir solo si el mercado queda estrictamente en esa zona. C conserva el error. [Google Calendar distingue zona e instante](https://developers.google.com/workspace/calendar/api/concepts/events-calendars).

### D03. ¿Cómo tratar las citas ya almacenadas al cambiar D02? — A01

- **A (recomendada):** inventariar registros por origen y formato, probar la interpretación con muestras verificadas y migrar solo después de aprobar un mapeo reproducible.
- **B:** dejar el histórico intacto y convertir solo citas futuras, señalando las antiguas como legado hasta revisarlas.
- **C:** convertir todas las fechas con un desplazamiento fijo.

**Motivo:** el bot, el panel y los bloqueos no usan hoy el mismo convenio. C puede mover citas correctas. Esta decisión requiere lectura controlada de datos reales antes de cualquier migración; la auditoría no los consultó.

### D04. ¿Dónde debe verificarse que una reserva no choca? — A02, A03, A08, A30

- **A (recomendada):** un único servicio transaccional para crear y cambiar, usado por WhatsApp y panel, más garantía de integridad en PostgreSQL cuando la capacidad esté definida.
- **B:** validaciones separadas por cada canal y ruta.
- **C:** confiar en la consulta previa de disponibilidad y en la unicidad actual.

**Motivo:** A reduce divergencias y carreras; la restricción final dependerá de D01 y debe dejar reabrir un horario cancelado sin borrar el historial. [PostgreSQL documenta restricciones para rangos que no deben solaparse](https://www.postgresql.org/docs/18/ddl-constraints.html).

### D05. ¿Qué ocurre al cerrar una fecha con citas ya confirmadas? — A08

- **A (recomendada):** mostrar las citas afectadas y exigir una acción explícita antes de aplicar el cierre: conservar excepción, reprogramar o cancelar con comunicación.
- **B:** cerrar nuevas reservas y conservar automáticamente todas las citas existentes.
- **C:** cancelar automáticamente las citas afectadas.

**Motivo:** A evita que una acción de calendario altere compromisos sin que el dueño lo sepa. B puede ser una elección explícita por cierre; C requiere una política mucho más fuerte que hoy no existe.

### D06. ¿Qué políticas de anticipación y cantidad se necesitan? — A10, A23

- **A (recomendada):** mínimo y máximo de antelación configurables por negocio, con valores iniciales definidos en la especificación; límite diario opcional solo si responde a una capacidad real.
- **B:** una política fija común a todos los negocios.
- **C:** sin restricciones de fecha ni cantidad aparte de horarios y conflictos.

**Motivo:** A mantiene el producto general sin imponer un límite arbitrario a todos. Las excepciones del operador deben quedar explícitas. [Microsoft Bookings ofrece anticipación mínima/máxima](https://support.microsoft.com/en-us/office/customize-your-booking-page); [Square incluye límite diario como opción](https://squareup.com/us/en/appointments/pricing).

### D07. ¿Cómo definir los inicios disponibles y el tiempo de preparación? — A17

- **A (recomendada):** incremento configurable por negocio o servicio y regla explícita sobre si la preparación puede continuar después del cierre.
- **B:** mantener inicios cada 15 minutos y corregir la especificación para indicar 09:45 en el caso 30+10.
- **C:** ofrecer cada minuto que no tenga conflicto.

**Motivo:** A permite que negocios de distinta duración elijan un paso útil. B es válida si se acepta conscientemente el redondeo; C ofrece demasiadas opciones para la experiencia conversacional. [Microsoft Bookings permite configurar incrementos](https://support.microsoft.com/en-us/office/customize-your-booking-page).

### D08. ¿Qué debe pasar con una cita cuando se edita su servicio? — A11, A05

- **A (recomendada):** congelar duración, preparación, nombre y precio acordados en la cita; la edición del catálogo afecta nuevas reservas y las citas futuras solo tras revisión explícita.
- **B:** aplicar cambios a todas las citas del servicio, con detección de conflictos y comunicación.
- **C:** mantener la dependencia dinámica actual.

**Motivo:** A conserva el compromiso original y hace reproducibles disponibilidad y métricas.

### D09. ¿Cómo retirar clientes y servicios? — A04, A05, A20

- **A (recomendada):** archivar/desactivar en operación normal y conservar citas; separar una acción de eliminación irreversible con reglas y auditoría.
- **B:** permitir eliminación solo si no tienen ninguna cita asociada.
- **C:** continuar con borrado físico inmediato.

**Motivo:** A protege la agenda y el historial. B es más simple si no se necesita conservar fichas; C reproduce los efectos confirmados.

### D10. ¿Qué estados y cambios serán válidos? — A12

- **A (recomendada):** conjunto cerrado de pendiente, confirmada, cancelada y completada, con transiciones y reglas temporales explícitas; nunca completar una cita futura.
- **B:** mismo conjunto de estados, pero el dueño puede saltar entre ellos libremente.
- **C:** estados libres por API.

**Motivo:** A evita que una cita desaparezca de disponibilidad o métricas por un texto inesperado y hace auditable cada transición.

## Decisiones de experiencia y operación

### D11. ¿Qué hacer si el cliente pide una hora ambigua o una franja agotada? — A18, A19

- **A (recomendada):** preguntar mañana/tarde cuando falte contexto; elegir servicio antes de horas y decir que no hay cupos en la franja solicitada.
- **B:** inferir automáticamente la hora según horario abierto y revalidar al final.
- **C:** conservar la interpretación actual.

**Motivo:** A evita confirmar una intención distinta de la expresada por el cliente y reduce rechazos al último paso.

### D12. ¿Cómo gestionar duplicados de cliente por teléfono? — A20

- **A (recomendada):** normalizar por negocio, avisar antes de crear y ofrecer una unión guiada que conserve citas y trazabilidad.
- **B:** permitir duplicados, pero exigir selección explícita de ficha en cada operación.
- **C:** permitir duplicados y usar siempre el primer resultado.

**Motivo:** el bot identifica clientes por teléfono; C puede seleccionar la ficha equivocada.

### D13. ¿Qué comunicación recibe un cliente cuando el dueño cambia o cancela su cita? — A13, A14, A28

- **A (recomendada):** aviso de cambio/cancelación con resultado registrable; si WhatsApp no está verificado, mostrar al dueño que debe contactar al cliente por otro medio.
- **B:** no enviar avisos automáticos; exigir al dueño confirmar que informó al cliente.
- **C:** cambiar silenciosamente la cita.

**Motivo:** A ofrece una experiencia consistente sin afirmar que un mensaje salió cuando el canal no está listo. [Microsoft Bookings documenta avisos a personal para reservas y cambios](https://support.microsoft.com/en-us/office/customize-your-booking-page).

### D14. ¿Qué debe indicar “negocio listo para recibir citas”? — A16, A28, A29

- **A (recomendada):** perfil válido, al menos un servicio, horario confirmado, canal configurado y conversación de prueba exitosa; distinguir “listo para citas manuales” de “listo para WhatsApp”.
- **B:** perfil, servicio y horario bastan; la configuración de WhatsApp se indica aparte sin estado de verificación.
- **C:** basta con crear el negocio.

**Motivo:** A evita un estado de preparación engañoso. La prueba real de canal está pendiente en el worklog.

### D15. ¿Cómo deben funcionar cuotas y límites técnicos sin cortar una reserva? — A23, A27, A31

- **A (recomendada):** límites por usuario/negocio con almacenamiento compartido, mensajes recuperables y protección distinta para API, acceso y webhooks; paginar listados grandes.
- **B:** mantener cuota de chat y límite IP actuales, pero comunicar al cliente cuándo se reinician.
- **C:** retirar todos los límites.

**Motivo:** A protege el servicio y evita que un contador local o una IP compartida corten un flujo; la paginación evita usar un máximo arbitrario de citas como defensa de rendimiento. El acceso del dueño requiere además un límite por cuenta, como el ya aplicado al administrador; [OWASP lo recomienda para frenar intentos distribuidos](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#login-throttling).

## Opciones originales sobre alcance (conservar para trazabilidad; las elecciones vigentes están arriba)

### D16. ¿El primer mercado objetivo exige personas en varias sedes o recursos compartidos? — A24, A26

- **A (recomendada mientras no haya clientes concretos):** documentar el límite actual de una agenda simple y preparar extensibilidad; decidir profesionales, sedes y recursos al validar clientes objetivo.
- **B:** incluir profesionales que atienden en varias sedes en la siguiente fase, con agenda global de la persona.
- **C:** incluir además salas/equipos con capacidad y horarios propios desde la siguiente fase.

**Motivo:** una persona que cambia de lugar debe impedir reservas incompatibles entre sedes, aunque sean negocios distintos. Square documenta agendas por ubicación y personal, incluidas personas que trabajan en varias ubicaciones: [referencia oficial](https://squareup.com/us/en/appointments/features/multi-location).

### D17. ¿Cuándo permitir varios negocios por dueño? — A25

- **A (recomendada):** conservar un negocio por dueño durante el MVP y tratar multi-negocio como fase comercial separada con plan, cuotas, permisos y selector de contexto.
- **B:** permitir varios negocios en el siguiente lanzamiento, con aislamiento y facturación definidos antes.
- **C:** permitirlos quitando únicamente el rechazo actual.

**Motivo:** A coincide con la constitución vigente. C deja el panel y las rutas sin modelo de membresía operativo y puede mezclar datos.

### D18. ¿Es necesario reservar turnos que cruzan medianoche? — A26

- **A (recomendada si aún no hay ese caso de uso):** declarar el límite actual y no prometer soporte nocturno.
- **B:** incluir turnos que terminan al día siguiente en la próxima fase de horarios.
- **C:** representar un turno nocturno como dos reglas independientes, aceptando que una cita no cruce la fecha.

**Motivo:** B es necesaria si el mercado incluye atención nocturna real; C no cubre todos los casos y exige explicación clara.

## Decisiones ya registradas; no volver a pedirlas como si fueran nuevas

- WhatsApp es el canal activo y Telegram sigue pausado (`.specify/memory/constitution.md`).
- El **código actual** permite un negocio por dueño; D17 decidió cambiarlo en la fase 010, con separación de negocio y agenda global del dueño. La monetización quedó diferida y requiere enmienda documental de la constitución.
- Los recordatorios están diferidos y el cron apagado. `docs/WORKLOG.md` #15 registra preferencia por **un solo aviso alrededor de 24 horas**, cuando esa fase se retome. No se propone activar el cron en esta auditoría.
- La fase 008 es propuesta de posicionamiento general, no licencia para introducir comportamiento sectorial o prometer soporte universal (`specs/008-general-purpose-appointments/spec.md`).
