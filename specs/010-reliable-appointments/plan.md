# Plan técnico: citas confiables y varios negocios por dueño

**Fecha:** 2026-11-19
**Spec:** [spec.md](spec.md) · **Tareas:** [tasks.md](tasks.md)
**Estado:** T001–T003 de diseño completadas; implementación local T004–T032 completada al 2026-11-19. Los cambios permanecen sin desplegar ni migrar a Neon/producción. La aceptación de 007 T033 sigue independiente.

## Resumen y contexto comprobado

Un dueño podrá administrar varios negocios desde el panel y un Phone Number ID de WhatsApp. El cliente seleccionará negocio antes de consultar sus datos cuando haya más de uno. El dueño mantiene una agenda personal de capacidad uno; horarios, servicios, clientes y citas permanecen aislados por negocio. Se conserva traslado configurable entre sedes. Ninguna ruta de escritura puede omitir la validación común de disponibilidad.

Base comprobada: FastAPI, SQLAlchemy async, Alembic, PostgreSQL, React/Vite/TypeScript; WhatsApp está activo y Telegram pausado. La rama de producción de Neon tenía migración `d9f0a1b2c3d4` el 19/11/2026. La investigación R8 de [research.md](research.md) documenta el inventario de solo lectura. Las decisiones de producto D01–D32 y los límites de fase no se redefinen aquí.

## Puertas de constitución

- **Tenancy:** `business_id` sigue siendo la frontera de datos. Toda ruta del dueño debe volver a comprobar que el negocio le pertenece. Las consultas globales de agenda devuelven disponibilidad/conflicto, nunca clientes, servicios ni detalles de otra cita.
- **Canal:** Phone Number ID resuelve al dueño, no directamente a un negocio. Con varios negocios, el menú fija uno antes de cualquier lectura tenant. El teléfono público de contacto no es identidad ni clave de ruta.
- **Acciones deterministas:** WhatsApp usa menús guiados sin IA en esta fase. Las mutaciones confirman el paso conversacional, estado, pertenencia y disponibilidad dentro de una operación transaccional.
- **Tiempo:** UTC para comparar/persistir instantes y zona IANA por negocio para entradas locales, horarios, cierres y visualización. No reconstruir el huso histórico sin evidencia.
- **Reintentos:** cada evento entrante obtiene una sola operación y resultado recuperable. Reserva, cambio, cierre, corrección de estado y vínculo del canal son seguros bajo reintento/concurrencia.
- **Históricos:** conservar los datos originales; términos o ubicación desconocidos no se copian del catálogo/perfil actual. El dueño puede confirmar un intervalo operativo futuro auditado, sin etiquetarlo como acuerdo histórico.
- **Identidad de cliente:** la llave normalizada se calcula dentro del `business_id`, quitando solo presentación y sin inferir código de país; los identificadores Telegram `tg:` se preservan. Crear, reactivar o cambiar teléfono bloquea el negocio durante la búsqueda para que la comprobación y escritura sean seriales incluso con filas heredadas duplicadas. El dueño elige ficha principal; una transacción mueve citas y lista de espera, archiva fuentes y registra IDs/nombres de origen en un evento de unión. WhatsApp/Telegram nunca toman el primer resultado si existe ambigüedad.
- **Pruebas y despliegue:** T041 verifica SC-01–SC-09 y FR-26/FR-27. Ninguna especificación aquí autoriza migrar datos reales ni desplegar.

## Modelo técnico propuesto

El contrato conceptual está en [data-model.md](data-model.md). La implementación debe evolucionar el esquema con expandir → rellenar/verificar → cambiar lecturas/escrituras → contraer, evitando un corte que deje rutas incompatibles.

### Agenda del dueño e intervalos

`Owner` es la clave del ámbito de capacidad global; `Business.owner_id` ya establece la relación dueño-negocio. Cada cita conserva `business_id` para aislamiento y agrega/referencia la clave del dueño que ocupa agenda. La fuente de duración será el snapshot de la cita; la ocupación activa se representa como intervalo semiabierto `[starts_at, ends_at)` con `ends_at = starts_at + duración + preparación`. Preparación cuenta como indisponibilidad y debe caber en el horario.

Diseño de integridad recomendado para PostgreSQL: tabla de ocupaciones vinculada uno-a-uno a cita, con `owner_id`, `appointment_id`, `tstzrange` o límites `timestamptz`, y estado activo. Una restricción de exclusión GiST por igualdad de `owner_id` y solapamiento de rango (extensión `btree_gist` comprobada/disponible) impide dos intervalos activos solapados incluso si una ruta olvida validar. Restricción única de cita y límites `start < end`; índice auxiliar por dueño/inicio. Activar la restricción solo después de inventariar y resolver conflictos. No asumir que el estado por sí solo puede alimentar una exclusión: sincronizar la ocupación transaccionalmente cuando una cita pasa entre estados que ocupan y liberan agenda.

La exclusión evita solapamiento, pero no expresa el margen de traslado. Por eso toda operación que pueda cambiar ocupación o política toma `SELECT ... FOR UPDATE` sobre la fila del dueño como mutex transaccional, lee citas vecinas activas de todos sus negocios, comprueba el margen entre negocios distintos en ambos sentidos y escribe atómicamente. La restricción GiST permanece como defensa final frente a errores y carreras; el bloqueo del dueño serializa además reservas que no se solapan pero incumplen traslado. Usar siempre el mismo orden de bloqueo (dueño, citas/ocupaciones por clave ordenada) para reducir deadlocks; ante deadlock/conflicto serializable, abortar y permitir reintento idempotente.

Para agenda única capacidad uno, se comprueba el vecino activo anterior y siguiente dentro del orden temporal; una cita en el mismo negocio requiere ausencia de solapamiento, y entre negocios distintos además `hueco >= margen_traslado`. El margen es por dueño, entero no negativo, cero solo si fue elegido explícitamente, y no se aplica al permanecer en un mismo negocio.

### Unidad transaccional de agenda

Un servicio de dominio común recibe actor/canal, dueño, negocio, cita/servicio, inicio solicitado y clave idempotente. Dentro de una única transacción:

1. Autoriza propietario y estado activo del negocio; valida que cliente y servicio pertenecen a ese `business_id`.
2. Bloquea dueño; carga zona, horario, excepciones/cierres, política de antelación, servicio activo y su preparación elegida.
3. Convierte la hora local no ambigua a instante; valida que no sea pasado y que duración+preparación quepan dentro del intervalo abierto.
4. Verifica cierres, ventanas de legado sin resolver, ocupaciones vecinas de todos los negocios del dueño y traslado.
5. Inserta/actualiza snapshot y ocupación, registra auditoría cuando aplique y guarda resultado idempotente; confirma todo junto.

Disponibilidad es una proyección de este mismo validador, no una promesa: reserva, reprogramación, restauración, cierre, edición del traslado y corrección de estado vuelven a validar al confirmar. Conflicto de exclusión o traslado se traduce en respuesta recuperable sin datos de la otra cita. No aceptar escrituras directas a la tabla de citas por rutas alternativas.

### Zonas horarias y grilla

`Appointment.starts_at` y ocupación guardan instantes con zona en UTC; `Business.timezone` almacena identificador IANA y se usa para representar fecha/hora al cliente y dueño. Entradas locales deben adjuntar fecha, hora y zona del negocio; rechazar horas inexistentes por salto DST y pedir selección inequívoca si son ambiguas. Límites de día y antelación se evalúan en zona del negocio; comparaciones de capacidad en instantes.

La grilla de inicios de 15 minutos es configurable por negocio y solo determina opciones ofrecidas. No controla cron ni cambia la duración. El cierre es `inicio + duración + preparación`, y debe ser ≤ cierre del horario. Antelación mínima/máxima son nullable, sin topes iniciales salvo pasado/horario/capacidad. Paginar fechas y resultados; no cargar calendario ilimitado en una respuesta.

### Transiciones de estado de cita

El conjunto canónico es `P` pendiente, `C` confirmada, `A` cancelada y `D` completada; una restricción PostgreSQL cierra los valores persistidos. La migración convierte solo las etiquetas históricas conocidas y falla si encuentra estado nulo/desconocido, para revisión explícita. Se permiten `P→C/A/D`, `C→A/D`, y correcciones explícitas desde `A` o `D` a cualquiera de los otros estados. Un cambio a `D` solo se acepta cuando terminó el intervalo completo, incluida preparación. Toda transición a `P` o `C` vuelve a validar capacidad global y reglas de negocio aplicables dentro de la transacción; cambiar la fecha además exige ventana de reserva. Un choque revierte tanto el estado como la ocupación. Toda transición efectiva escribe en esa transacción un evento con estado anterior/nuevo, negocio, dueño, origen y fecha. Estados desconocidos se rechazan; en UI no se muestran como pendientes.

### WhatsApp compartido e idempotencia

La asignación global de Phone Number ID debe apuntar a un dueño y tener versión/auditoría; solo `/admin` la crea o reasigna. Al reasignar, una única transacción valida conflicto de unicidad, invalida pruebas de conexión y selecciones conversacionales relacionadas y deja registro del operador. No permitir simultáneamente dos dueños ni dejar asociación ambigua.

Persistir eventos por `(canal, provider_event_id)` único antes de efectos; guardar estados recibido/procesando/completado/error recuperable, vencimiento de lease, vínculo entrante y resultado suficiente para responder igual al reintento. Reclamar el evento mediante inserción única/compare-and-set transaccional: un duplicado concurrente nunca ejecuta una segunda mutación; si sigue procesando, devuelve estado recuperable o espera resultado. Un proceso de recuperación puede reclamar un lease vencido, pero toda mutación vuelve a usar la clave idempotente y consulta resultado antes de repetirse. El estado conversacional se identifica por número remitente + Phone Number ID/dueño, incluye negocio seleccionado y versión del vínculo. Antes de elegir negocio solo se puede acceder a lista mínima de opciones visibles; no cargar servicios/clientes/citas. Con un negocio activo se entra directo; cero significa indisponibilidad.

La reserva y el resultado de evento deben quedar confirmados en una transacción SQL; si falla antes del commit, no queda cita; si el commit ocurre y se pierde la respuesta, el reintento devuelve el resultado guardado sin duplicar mutación. El envío al proveedor es un efecto externo y no comparte una transacción SQL: usar outbox duradero por intención de mensaje, estado de entrega y clave idempotente interna. No se presume que Meta deduplique un reenvío. Si la petición fue aceptada pero se perdió la respuesta, marcar entrega `desconocida` y no hacer reintento ciego salvo que una capacidad de idempotencia del proveedor haya sido verificada; informar al dueño que requiere conciliación/contacto. Así se evita afirmar que hubo envío o que no hubo duplicado cuando no se sabe.

**Avisos iniciados por el dueño:** mientras no exista evidencia de prueba persistida para el negocio y una ruta de salida aprobada, panel y menú del dueño dicen explícitamente que no se envió el aviso y piden contacto manual. El código solo tiene una plantilla de recordatorio; no se presume que sirve o está aprobada para cambios. Meta limita mensajes no-template a una ventana de atención de 24 horas abierta por el usuario ([documentación de Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/non-template-messages/)); fuera de ella debe usarse una plantilla Utility aprobada ([envío de mensajes Utility](https://developers.facebook.com/documentation/business-messaging/whatsapp/direct-send/send-utility-and-authentication-messages/)). Una respuesta `sent`/aceptada por API tampoco se presenta como entrega al cliente; usar los estados posteriores del webhook. La automatización de cambios queda condicionada a T039 más plantilla/configuración de cambio verificable.

**Protección de acceso, API y canales:** los intentos de acceso conservan sus límites persistidos por cuenta/origen; el API aplica 60 solicitudes/minuto por cuenta autenticada o por IP anónima, con contador compartido PostgreSQL y `Retry-After`. El almacén del contador está separado del handler: si no está disponible se registra la condición y el request sigue hacia sus validaciones normales. El middleware HTTP no limita los webhooks por IP compartida de Meta/Telegram; su protección se apoya en verificación de proveedor (la clave secreta de Telegram si está configurada), deduplicación/idempotencia del evento y cuota por dueño, negocio, canal y usuario. Las cuotas actuales permanecen 40 interacciones y 12 consultas IA por usuario/negocio/canal en el día local del negocio; IA desactivada no consume la cuota IA. Un flujo que ya está en curso puede terminar aunque exceda la cuota, y la siguiente interacción nueva recibe respuesta recuperable. Los contadores guardan solo HMAC de la identidad y se purgan tras 90 días sin actividad.

## Migraciones y datos existentes

Las migraciones se separan por pasos y conservan rollback operativo. En producción hacer respaldo y registrar conteos/huellas no sensibles antes/después; probar primero en copia restaurable y medir bloqueo/duración. No se incluye ejecución de estos pasos en T003.

1. **Expandir:** añadir nullable/default seguro para zona, configuración de incremento/antelación, margen dueño, snapshots/procedencia, relación de canal por dueño, auditoría/outbox y ocupaciones. Añadir índices concurrentemente cuando corresponda. No eliminar todavía columnas/restricciones antiguas ni cambiar lecturas.
2. **Inventariar y clasificar:** repetir T002 inmediatamente antes de despliegue. Registrar conteos por estado y negocio, filas con fecha anterior a creación, referencias rotas, origen de timestamps, bloqueos y evidencias disponibles. No incluir contenido de mensajes/teléfonos en reportes. Los registros de producción T002 estaban todos pasados según `date`; las filas 4–6 tenían fecha anterior a `created_at`. Eso describe solo la fotografía de 19/11/2026 y no predice el inventario futuro.
3. **Rellenar con procedencia:** solo completar un valor histórico si una fuente por cita demuestra el acuerdo y su zona. El `Service` actual no demuestra duración, preparación o precio original. Si no hay evidencia, guardar procedencia desconocida, preservar el timestamp almacenado y no convertirlo. Citas futuras activas con intervalo incierto mantienen bloqueada la ventana conservadora del día local, ampliada por traslado y evaluada contra negocios/zona del dueño, hasta confirmar intervalo operativo con autor/fecha/evidencia y resolver incompatibilidades. Esa confirmación no es el acuerdo original.
4. **Relación dueño/Phone Number ID:** mapear vínculos actuales a dueño con revisión de unicidad y titularidad antes de cambiar resolución de webhook. Crear relación/versionado auditable; impedir dos dueños por Phone Number ID. La reasignación la opera `/admin`. Quitar unicidad global solo de `Business.phone_number` después de localizar consultas que lo usen como identidad; mantener índice ordinario para búsqueda.
5. **Ocupaciones:** derivar intervalos solo de términos comprobables o confirmaciones operativas auditadas. Comprobar `start < end`, solapamientos por dueño, traslados y estado. Resolver cualquier colisión explícitamente antes de añadir restricción GiST. En el esquema actual no había futuras activas en el inventario T002, pero repetir el chequeo y no basarse en ese hecho histórico.
6. **Corte gradual:** desplegar lectura dual con comparación de resultados; activar escritura común por canal con bandera reversible; monitorizar conflictos, errores de zona y eventos atascados. Una vez estable, retirar camino antiguo y restricciones incompatibles. Mantener snapshot/restauración y pasos de downgrade documentados; no revertir pérdida de datos ni reconstruir UTC a ciegas. Una reversión de aplicación no debe volver a aceptar doble reserva.

Los contratos exactos de migración y el DDL pertenecen a tareas de implementación (T008/T011/T014/T026 y dependientes); no se inventa todavía una secuencia Alembic ejecutable ni se afirma que exista la extensión PostgreSQL habilitada en producción.

## Reglas ante cambios operativos

- **Margen de traslado:** previsualizar citas futuras activas entre sedes, con actual margen vigente. Si el nuevo margen crea incompatibilidades, rechazar la activación y mostrar impacto; no mover/cancelar automáticamente. Resolver una por una con acciones explícitas, revalidar bajo bloqueo del dueño y aplicar el nuevo margen atómicamente. Reducirlo no altera citas.
- **Dirección:** snapshot de dirección comunicada en cada reserva nueva, si está presente. Al editar, mostrar citas futuras activas y exigir una decisión por cita antes de guardar: conservar el snapshot previo o aplicar la nueva dirección. Las ubicaciones legacy sin evidencia requieren decisión explícita y nunca se presentan como dirección original; pueden permanecer no comprobadas o recibir la nueva dirección. La actualización del perfil y los snapshots elegidos se guardan en una transacción serializada frente a nuevas reservas. Como T039 aún no habilita envío de cambios, se solicita contacto manual cuando una cita adopta la dirección nueva.
- **Horario/cierre:** regla local de un negocio no cruza medianoche en esta fase. Superposición de horarios entre sedes genera advertencia, no desbloquea capacidad duplicada. Cierre detecta citas total/parcialmente afectadas; ninguna cita se cancela ni cambia silenciosamente.
- **Servicio:** snapshots de nombre, duración, preparación, precio y procedencia en nueva cita. Editar catálogo solo afecta nuevas ofertas. Servicio existente sin prueba de elección de preparación no se ofrece hasta revisión explícita.
- **Estados:** pendiente/confirmada ocupan; cancelada/completada liberan; completar solo tras el fin. Corrección explícita y auditada que reactive vuelve a validar la capacidad antes de ocupar.

## Límites explícitos de esta fase

Un dueño como único prestador; agenda global de capacidad uno; sin empleados, recursos, salas, equipo, planes/pagos, Telegram, IA/interpretación libre ni citas que crucen medianoche. Sin máximo comercial fijo de negocios, pero controles de abuso, autorización y paginación. La dirección es opcional. T035 ya está implementada localmente: aviso único cercano a 24 horas por versión de cita. El cron permanece diferido en WORKLOG #2 y el resto de WORKLOG #15 sigue pendiente; 007 T033 no queda aprobada por este plan.

## Secuencia y verificación

T001–T003 completan políticas, evidencia y diseño antes del código. Después: US8/contexto y número compartido → hora/zona → capacidad/transacción/traslado → catálogo/cierres → recuperación/idempotencia → menús y límites → preparación y recorrido integrado. US8 no se cierra hasta verificar reservas en ambos negocios y rechazo de conflicto/traslado.

[quickstart.md](quickstart.md) define escenarios futuros; no son resultados observados. T041 ejecutará pruebas focales y perfiles pertinentes de `scripts/verify-mvp.sh`, SC-01–SC-09 y FR-26/FR-27. La salida a producción queda sujeta a conciliación de conteos, ausencia de conflictos sin resolver, paridad de rutas, prueba real de WhatsApp y aceptación separada de 007 T033.

## Artefactos de diseño

- [research.md](research.md): decisiones técnicas y evidencia R8–R9.
- [data-model.md](data-model.md): entidades, procedencia histórica e invariantes.
- [contracts/README.md](contracts/README.md): contratos por panel, plataforma y WhatsApp.
- [quickstart.md](quickstart.md): escenarios de verificación posteriores a la implementación.
