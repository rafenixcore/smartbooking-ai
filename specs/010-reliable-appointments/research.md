# Investigación de diseño para fase 010

**Alcance:** lectura del código actual, baseline, constitución, banco D01–D32 y spec 010. T002 contrastó modelos y migraciones locales con consultas de solo lectura a `neondb` en la rama `production` del proyecto Neon `hidden-flower-89025402` el 19/11/2026. No se alteraron datos de producción.

## R9. Decisiones técnicas de T003

**Decisión — agenda personal con defensa SQL y serialización por dueño.** La escritura de reserva/reprogramación/restauración usa un servicio de dominio compartido. Bloquea la fila del dueño, valida citas vecinas de todos sus negocios y aplica el traslado; en PostgreSQL una tabla de ocupaciones activa usa intervalos semiabiertos y una restricción de exclusión GiST por dueño/rango para evitar solapamientos aunque alguna ruta omita la comprobación. La clave de pertenencia del negocio y la ocupación de dueño sirven a propósitos distintos; la respuesta entre negocios revela solo disponibilidad/conflicto.

**Alternativas consideradas:** dejar toda protección en una consulta previa (carreras concurrentes pueden confirmar dos reservas); usar solo una restricción de solapamiento (no representa tiempo de traslado); o serializar sin defensa SQL (un camino de escritura defectuoso puede omitir el mutex). La combinación cubre ambos invariantes. `btree_gist` se considera dependencia candidata, no una extensión confirmada en producción; T014 debe comprobar disponibilidad, permisos y DDL antes de implementarla.

**Decisión — persistencia temporal.** Instantes nuevos se normalizan a UTC; el negocio guarda su zona IANA para presentar horas y evaluar reglas locales. Rechazar hora local inexistente y pedir desambiguación de hora repetida en DST. La grilla de 15 minutos es configuración de oferta por negocio, no un cron ni una duración.

**Alternativas consideradas:** usar timestamps locales sin zona (comparación ambigua entre negocios), fijar la zona a todo el dueño (un dueño puede operar en sedes de zonas diferentes) o conservar el convenio histórico para nuevas citas (D02 no lo permite). Los timestamps previos solo se rellenan si la procedencia demuestra su zona; el inventario R8 no permite inferirlo.

**Decisión — WhatsApp e idempotencia.** Phone Number ID se resuelve a dueño y selección de negocio; el evento de proveedor tiene clave única antes de efectos, resultado recuperable y envío con outbox porque una transacción de PostgreSQL no puede abarcar Meta. Persistir negocio seleccionado junto con versión de vínculo y no leer datos tenant antes de selección cuando hay varios.

**Alternativas consideradas:** usar teléfono público (repetible y no autentica), asociar el número directamente a un negocio (impide menú del dueño), o confiar solo en deduplicación en memoria (pierde garantía al reiniciar o escalar instancias). La inserción única/compare-and-set reclama eventos duplicados concurrentes. El outbox evita perder la intención interna, pero no promete entrega exactamente una vez del proveedor: una aceptación con respuesta perdida deja entrega desconocida y no se reintenta a ciegas hasta verificar idempotencia externa; esa limitación debe ser visible para el dueño.

**Decisión — migración por expansión y procedencia.** Añadir campos/relaciones sin retirar aún el camino anterior; repetir inventario, rellenar solo valores demostrables, comparar lectura nueva/antigua, activar escritura central y después contraer. Retener los valores legados inciertos y permitir rollback de aplicación sin volver a habilitar reservas inseguras.

**Alternativas consideradas:** migración de corte único (riesgo de bloquear/descoordinar rutas), copiar catálogo actual en citas pasadas (falsa evidencia), o convertir todos los timestamps como una zona supuesta (cambia la hora real). R8 no reporta citas futuras activas al 19/11/2026, pero la condición debe reevaluarse antes de despliegue.

## R8. Inventario de evidencia histórica (T002, completada)

**Evidencia:** el modelo actual `Appointment` guarda `date`, `status`, marcas de recordatorio y referencias a negocio/cliente/servicio; no guarda nombre, duración, margen, precio ni dirección comunicados. `Service` guarda los valores actuales editables, incluido `buffer_minutes`, que no demuestran valores históricos. La migración inicial crea `appointments.date` como `DateTime` sin zona; la migración `265985bd8541` cambia la columna a `DateTime(timezone=True)`, pero no especifica en el archivo una conversión que permita reconstruir el huso original. No se encontró en estos artefactos una copia del acuerdo original asociada a cada cita.

**Inventario de producción leído el 19/11/2026:** la versión Alembic es `d9f0a1b2c3d4`. Hay 10 citas: nueve confirmadas y una cancelada; nueve pertenecen al negocio 1 y una al 3. Las diez fechas guardadas ya pasaron, incluidas las nueve citas con estado confirmado; **no hay citas futuras activas ni fechas que bloquear ahora** por intervalo histórico desconocido. Todas conservan un vínculo a un servicio existente. Tres registros (IDs 4, 5 y 6) tienen la fecha de cita anterior a `created_at`; esto es una anomalía cronológica observable, sin prueba suficiente para atribuirle una causa concreta. Hay cero `time_blocks`, cero excepciones de horario activas o eliminadas y cero `message_events`. Existen 158 `processed_channel_events`, pero su esquema no enlaza un evento con una cita ni conserva el mensaje acordado. Las siete filas de `conversation_states` contienen 62 elementos de mensajes recientes y ninguna tiene un identificador de cita en su contexto; son estados mutables, no una fuente comprobable de acuerdos por cita. Los eventos de auditoría de plataforma consultados corresponden a negocio/invitación, no a cambios de citas.

**Otros datos de contexto:** hoy hay cinco negocios, frente a los cuatro que WORKLOG #19 identificó como pruebas el 10/11/2026; el quinto no tiene citas y su condición comercial no se infiere. Los nueve servicios actuales tienen `buffer_minutes = 0`, pero el esquema no registra si el dueño eligió ese valor o si provino del valor predeterminado. Los dos negocios con citas muestran hoy `America/Santo_Domingo` y dirección presente; esos valores actuales no prueban zona ni lugar comunicados al reservar.

| Dato de las 10 citas | Clasificación T002 | Tratamiento propuesto para D03 |
|---|---|---|
| ID, negocio, servicio vinculado, estado y valor de `date` almacenado | Comprobables como valores actuales de BD | Preservar y registrar antes de migrar; no presentarlos como prueba de lo comunicado. |
| Hora local originalmente elegida y origen panel/bot | No comprobables por cita con las fuentes revisadas | No desplazar ninguna cita mediante una regla global; mantener la interpretación histórica como incierta hasta evidencia externa individual. |
| Nombre, duración, preparación y precio originalmente acordados | No comprobables por cita; el catálogo actual es mutable | Mostrar «no comprobado» y no copiar el catálogo como historial. |
| Dirección originalmente comunicada | No comprobable por cita; el perfil actual es mutable | Mostrar «no comprobado» hasta confirmación o evidencia externa individual. |
| Cita futura activa con intervalo incierto | Ninguna al momento de la consulta | No hay fechas afectadas que cerrar ahora; repetir la clasificación inmediatamente antes de migrar o abrir reservas bajo el modelo nuevo. |
| Bloqueos y cierres actuales | Cero filas en `time_blocks` y `schedule_exceptions` | No hay intervalos existentes que convertir ahora; volver a comprobar antes de migrar. |

**Ejemplos separados para revisión:** IDs 4, 5 y 6 presentan fecha anterior a creación y requieren conservar ambos valores sin corregirlos por inferencia; los otros siete tampoco tienen evidencia per cita del convenio horario original. La única cancelada (ID 3) y las nueve confirmadas son históricas respecto al instante almacenado. No se completa ni cancela automáticamente ninguna por ese motivo.

**Decisión:** T002 queda completada como clasificación de lo comprobable y lo incierto. T003 debe diseñar migración reversible preservando valores originales y procedencia, sin conversión automática de las diez horas ni reconstrucción de acuerdos; el inventario se repite antes de cualquier migración real porque los datos pueden cambiar. No se consultaron nombres, teléfonos ni contenido de mensajes de clientes.

## R1. Términos de citas anteriores

**Evidencia:** `backend/api-backend/app/models.py` define `Appointment` con fecha, estado y referencias a servicio/cliente/negocio, sin nombre, duración, preparación o precio propios. `Service` sí contiene valores editables. Por tanto, leer el catálogo actual no prueba qué se acordó cuando nació la cita.

**Decisión:** los términos nuevos se guardan en la cita. Para datos anteriores, T002 busca fuentes verificables; solo esas se migran como acuerdos demostrados. Lo no demostrable permanece explícitamente desconocido. Una cita futura activa sin intervalo verificable bloquea nuevas ofertas potencialmente coincidentes con el día local de su negocio, convertido a instantes para toda la agenda del dueño y con traslado, hasta que este confirme un intervalo operativo y se resuelvan conflictos. La confirmación operativa nunca se presenta como acuerdo histórico.

**Alternativas descartadas:** copiar siempre el servicio actual inventaría historia; ignorar las citas futuras inciertas podría producir doble reserva; borrar las citas antiguas destruiría compromisos.

## R2. Dirección en menú compartido

**Evidencia:** `Business.address` y los esquemas de negocio aceptan `null`, mientras D19 pide nombre y dirección al elegir entre varios negocios.

**Decisión:** el menú presenta dirección solo cuando existe y muestra «Dirección no registrada» cuando falta. La dirección no se inventa desde descripción ni se oculta. Dos opciones con datos visibles indistinguibles no se ofrecen para selección hasta que el dueño las diferencie; el panel muestra qué corregir.

**Alternativas descartadas:** hacer obligatoria la dirección para todo negocio excluiría servicios sin local físico; mostrar texto vacío o un ID interno haría la elección confusa.

## R3. Número público repetido

**Evidencia:** `Business.phone_number` tiene unicidad global y se exige en el perfil; `Business.whatsapp_phone_number_id` es otro campo. La spec 009 aún enruta ese ID a un negocio; 010 lo eleva al dueño.

**Decisión:** retirar unicidad global del número público y tratarlo como dato de contacto que puede repetirse; el Phone Number ID y su vínculo administrativo determinan el dueño del webhook. Cada negocio sigue protegido por `business_id`.

**Alternativas descartadas:** exigir un teléfono público diferente por local impediría el caso del dueño con un solo número; usar el teléfono público para resolver negocio sería ambiguo.

## R4. Capacidad y concurrencia

**Evidencia:** la ruta actual de creación inserta una cita directamente; la unicidad `(service_id, date)` no expresa capacidad uno del dueño ni duración/preparación.

**Decisión:** servicio único de agenda, bloqueo transaccional por dueño y protección de intervalos activos en PostgreSQL. El traslado se revalida dentro de la transacción con citas del dueño de otros negocios. El diseño detallado de la protección se fija y prueba en T003/T014 antes de migrar datos.

**Alternativas descartadas:** comprobación previa sin transacción permite carreras; la restricción actual por servicio y hora permite solapamientos entre servicios y negocios.

## R5. Preparación de WhatsApp

**Evidencia:** guardar identificadores de Meta no prueba intercambio real; WORKLOG #3 mantiene pendiente una verificación del canal.

**Decisión:** guardar evidencia de entrada y salida por número, negocio y versión del vínculo; invalidarla al cambiar ese vínculo. «Listo para citas manuales» se evalúa por separado. La prueba de producción de #3 sigue pendiente hasta ejecutarse realmente.

**Alternativas descartadas:** inferir conexión de campos guardados o de una prueba hecha en otro negocio afirmaría funcionamiento sin evidencia.

## R6. Cambiar margen de traslado con citas futuras

**Evidencia:** D20 y FR-20 permiten configurar un margen único, mientras T017 cubría su elección inicial y el cálculo de nuevas reservas. Aumentarlo después puede volver incompatibles dos compromisos ya confirmados en lugares distintos.

**Decisión:** previsualizar todas las citas futuras activas afectadas y mantener vigente el margen anterior si el nuevo genera incompatibilidades. El dueño resuelve cada una mediante cambio o cancelación explícita y aviso; después se revalida y activa el nuevo valor. Reducirlo no altera compromisos existentes.

**Alternativas descartadas:** activar el margen con conflictos crearía una agenda físicamente imposible; mover o cancelar citas automáticamente incumpliría el compromiso con los clientes.

## R7. Cambiar dirección con citas confirmadas

**Evidencia:** el negocio tiene dirección editable y FR-24 la comunica al cliente, pero el modelo actual no conserva la dirección comunicada en cada cita. La dirección vigente del perfil puede diferir de la prometida al reservar.

**Decisión:** las citas nuevas conservan una copia de la dirección comunicada, si existe. Al editar el perfil, el dueño ve citas futuras afectadas y elige conservar el lugar ya comunicado o aplicar el nuevo a citas concretas con aviso y resultado visible. Las citas anteriores sin evidencia de lugar quedan marcadas como no comprobadas hasta revisión; nunca se presenta el perfil actual como ubicación histórica demostrada.

**Alternativas descartadas:** recalcular todas las citas desde el perfil movería clientes silenciosamente; congelar la dirección del negocio impediría corregir errores o cambiar de local.
