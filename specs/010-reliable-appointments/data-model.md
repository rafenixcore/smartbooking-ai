# Modelo de datos propuesto para fase 010

Este documento describe el contrato de dominio y anota el avance de implementación local. El esquema aún no está desplegado; migraciones Neon/producción no se han ejecutado.

## Negocio y dueño

| Entidad | Datos | Regla |
|---|---|---|
| Dueño | Identidad autorizada, margen único de traslado opcional hasta añadir segundo negocio | Capacidad personal uno entre todos sus negocios; margen elegido antes de reservas en el segundo. Un aumento incompatible con citas futuras no se activa hasta resolverlas. |
| Negocio | `owner_id`, nombre, dirección opcional, teléfono público, zona IANA, `appointment_start_increment_minutes` (15 inicial), antelación mínima (`min_booking_notice_minutes`, opcional), máxima (`max_booking_advance_days`, opcional), estado | `business_id` identifica tenant. Los límites vacíos significan sin límite adicional. El incremento afecta las horas ofrecidas, no el cron. Teléfono público no es único ni determina propietario o ruta. |
| Vínculo WhatsApp | Phone Number ID único, dueño, cuenta Meta aplicable, versión y auditoría | Solo `/admin` asigna/reasigna. La versión invalida prueba de conexión anterior. |
| Preparación de canal | Negocio, vínculo/versión, evidencia de evento entrante y salida, fecha y resultado | «WhatsApp comprobado» exige evidencia del negocio y vínculo vigentes. |
| Cliente | Negocio, nombre, teléfono normalizado, estado activo | La identidad se compara solo dentro del negocio. Se quita puntuación/formato sin adivinar país; los identificadores `tg:` se conservan. Una colisión bloquea creación/reactivación/cambio hasta decisión del dueño. |
| Unión de clientes | Negocio, dueño, ficha principal/secundaria, nombres/teléfono previos, IDs de citas y lista de espera trasladados, fecha | El dueño selecciona la principal; referencias se transfieren transaccionalmente, las fichas secundarias se archivan y el evento permite rastrear el movimiento. |

## Servicios y citas

| Entidad | Datos | Regla |
|---|---|---|
| Servicio | Negocio, nombre, duración, preparación, precio, estado, `buffer_configured` | Un servicio existente sin elección comprobable no se ofrece para nuevas reservas. Un valor 0 solo es válido si el dueño lo eligió explícitamente. |
| Cita | Negocio, dueño, cliente, servicio, inicio instantáneo UTC, zona operativa, estado, términos, dirección comunicada opcional y procedencia | Las citas nuevas guardan nombre, duración, preparación, valor estimado y dirección comunicada cuando exista; editar el negocio no altera ese lugar silenciosamente. |
| Evento de estado | ID de cita conservado, negocio, dueño, estado anterior/nuevo, origen y fecha | Cada cambio efectivo de estado se registra en la misma transacción; el historial sobrevive al borrado legado de la cita. |
| Ocupación | Dueño, cita, inicio, fin de duración más preparación, estado activo | Intervalos `[inicio, fin)` de citas activas del mismo dueño no se solapan. |
| Revisión histórica | Cita, evidencia encontrada, autor y fecha de revisión, intervalo operativo confirmado, conflictos | Puede fijar un intervalo operativo para una cita futura; no convierte lo desconocido en acuerdo original. |

**Procedencia de términos y dirección:** `new_agreed`, `legacy_verified`, `legacy_unknown`. Solo las dos primeras permiten afirmar «acordado» para el dato correspondiente. La confirmación operativa de un intervalo heredado se guarda aparte en `operational_interval_confirmed`; permite calcular capacidad tras revisión del dueño, pero no cambia la procedencia del nombre, precio o lugar ni demuestra el acuerdo original. Para históricos completos/cancelados desconocidos se muestra «no comprobado». El día local del negocio de una cita futura activa sin intervalo verificado se convierte a una ventana de instantes; se bloquean las ofertas potencialmente coincidentes del dueño, también desde otros negocios y con el traslado aplicable, hasta resolverla.

### T021 implementado localmente

La migración `ca0700000001_appointment_terms_snapshots` añade `service_name_snapshot`, `duration_minutes_snapshot`, `buffer_minutes_snapshot`, `price_snapshot`, `terms_source`, `location_address_snapshot`, `location_source` y `operational_interval_confirmed`. No rellena snapshots de citas existentes. Las nuevas reservas toman los datos del servicio y la dirección que se guardan en ese momento; el intervalo operativo usa esos términos. Para citas heredadas activas futuras sin intervalo verificado, el dueño confirma duración y preparación mediante la acción de revisión del panel; la ocupación se recalcula transaccionalmente y conflictos existentes impiden el guardado. El acuerdo histórico queda sin comprobar. El panel muestra precio no comprobado; las métricas agregan precios snapshot y excluyen citas sin valor probado.

La migración `ca0900000001_booking_increment_and_buffer_choice` añade `Business.appointment_start_increment_minutes` con valor inicial 15 y `Service.buffer_configured`. Los servicios existentes se marcan pendientes; no se infiere que su margen actual 0 haya sido elegido. El alta de servicio requiere enviar un margen, incluido 0, y el panel permite confirmar un margen pendiente. La disponibilidad de ambos canales omite o rechaza servicios sin elección y usa el incremento configurado por negocio. Una preparación de 10 minutos con paso 15 deja 09:40 bloqueado y ofrece 09:45; con paso 10 ofrece 09:40.

## Horario y conversación

| Entidad | Datos | Regla |
|---|---|---|
| Regla de horario / cierre | Negocio, fecha o regla local, zona, intervalo, estado | Cierre detecta solapamiento total/parcial y exige decisión explícita si hay citas. |
| Estado de conversación | Canal, Phone Number ID/dueño, remitente, negocio seleccionado opcional, paso, versión | Con varios negocios no consulta datos tenant antes de seleccionar; cambio de vínculo o suspensión invalida selección. |
| Evento de canal (`inbound_channel_events`) | Canal + ID Meta únicos, dueño, Phone Number ID, hash del remitente, negocio opcional, estado, lease, intento, contexto inicial, resultado de mutación, intención saliente y respuesta Meta | Se reclama antes de elegir negocio. Reserva/cambio/cancelación persisten su resultado con la mutación; un duplicado recupera el resultado. El envío preparado puede reanudarse; si pudo llegar a Meta sin respuesta local, se marca entrega desconocida y no se reenvía automáticamente. |

## Invariantes y transiciones

- Una cita activa ocupa `[inicio, fin)` incluyendo preparación. Dos citas del dueño en negocios diferentes también requieren margen de traslado entre fin de una e inicio de otra. El margen no se suma cuando permanece en el mismo negocio.
- Editar el margen exige cotejar citas futuras activas en ambos sentidos antes de activarlo. Si el nuevo valor introduce incompatibilidades, el anterior sigue vigente y las citas permanecen hasta decisión explícita del dueño.
- Cambiar la dirección del negocio no reescribe la dirección comunicada en citas existentes. Aplicar la nueva a una cita futura exige selección explícita, auditoría y aviso con resultado o contacto manual.
- Los estados visibles son pendiente, confirmada, cancelada y completada. T001 fija la matriz completa; completar una cita futura está prohibido. Reactivar una cancelada o completada exige acción explícita, auditoría y comprobación transaccional de capacidad.
- El dueño no obtiene datos de clientes de otro negocio durante comprobación global. El Phone Number ID pertenece al dueño; `business_id` sigue siendo el límite de datos.
- Si dirección es nula, el menú lo indica. Si dos negocios no se distinguen por nombre y dirección visibles, no se permite elegirlos hasta corregir los datos.
