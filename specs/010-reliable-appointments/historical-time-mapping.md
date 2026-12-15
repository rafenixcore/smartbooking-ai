# T011 — Preflight del mapeo horario histórico

## Evidencia disponible y alcance

T002 leyó Neon en modo solo lectura el 19/11/2026: 10 citas (9 confirmadas, 1 cancelada), 0 bloqueos, 0 excepciones y ninguna cita futura activa según `date` almacenado. Las 10 citas carecen de prueba individual del convenio horario original; en las IDs 4, 5 y 6, `date` precede a `created_at`. Esos hechos **no autorizan desplazar ninguna hora**. La zona actual del negocio, el catálogo actual y el instante almacenado por sí solos tampoco demuestran la hora o los términos acordados.

`app/services/historical_time_mapping.py` es un preflight puro: recibe filas ya extraídas y evidencia atribuida a cada extremo. No consulta ni modifica la base. Para cada cita o bloqueo devuelve el valor original, el valor UTC propuesto o una razón para detener su conversión, la hora visible en la zona usada para cotejo y conteos por tipo. Un bloqueo requiere evidencia para inicio **y** fin; una hora local repetida o inexistente exige evidencia con desplazamiento UTC explícito. La cadena `source` identifica el documento o registro individual; el operador debe verificar que realmente corresponde a esa fila antes de aportarla. La evidencia de una hora local debe incluir su zona IANA original. La zona usada para mostrar se registra por separado con la muestra; la zona vigente no prueba la zona original.

## Mapeo aprobado

| Evidencia por extremo | Resultado |
|---|---|
| Ninguna o no atribuible a esa fila | `missing_individual_evidence` / `invalid_evidence`; conservar original, no convertir. |
| Fuente que acredita que el `timestamptz` guardado ya representa el instante real | `stored_instant`; proponer el mismo instante UTC. |
| Fuente que acredita fecha/hora local y zona IANA aplicable | `local_wall`; resolver a UTC solo si el instante es único. En cambio horario repetido, exigir offset explícito comprobable. |
| Cualquier extremo ambiguo de un bloqueo, intervalo invertido o evidencia contradictoria | No proponer conversión de ese intervalo. |

Para la fotografía T002: **10/10 citas ambiguas, 0 convertibles y 0 bloqueos que mapear**. Es un conteo documental de aquella fecha, no una ejecución del preflight sobre producción. No se modifican estados, horas, términos, dirección ni marcas de recordatorio. Si aparece una cita futura activa sin intervalo demostrado, debe impedir nuevas ofertas potencialmente coincidentes del dueño hasta revisión operativa auditada, como exige el plan; una revisión operativa no acredita el acuerdo original.

## Cotejo y puerta antes de una migración real

1. Repetir T002 inmediatamente antes del corte, con respaldo restaurable y conteos por negocio/estado para citas, bloques y excepciones. Detectar filas nuevas, referencias rotas y `date < created_at`. No incluir datos de clientes en el reporte.
2. Registrar para cada fila candidata su ID, tipo, valores originales, fuente individual, zona aplicable, modo de interpretación y, si procede, offset observado. Revisar la fuente con una muestra humana; no inferirla de `Business.timezone`, `Service` ni de la hora mostrada hoy.
3. Ejecutar el preflight en una copia aislada. Cotejar conteos antes/después (no deben cambiar), IDs, originales y horas visibles de muestras de cada modo y de cada zona, incluidos límites de día y cambios DST. La propuesta se detiene por fila si falta prueba; ninguna fila ambigua entra en el lote de conversión.
4. Resolver o aislar toda cita futura activa incierta antes de ofrecer disponibilidad o crear ocupaciones. Aprobar explícitamente los registros convertibles y el plan de reversión. Una fotografía antigua con cero futuros no sustituye este chequeo.
5. La migración real, la persistencia de procedencia y la lectura dual pertenecen al corte posterior de la fase. T011 **no** ejecuta DDL ni escritura de datos, y este documento no autoriza un desplazamiento masivo.

## Reversión

Conservar por fila el timestamp original y su tipo, evidencia, zona/offset y propuesta UTC en un manifiesto de migración junto al respaldo; comprobar que los conteos e IDs son idénticos. Si una lectura dual difiere o aparecen nuevas ambigüedades, desactivar la escritura nueva, volver a leer los valores originales y restaurar desde el respaldo si se aplicaron cambios. Nunca reconstruir el original restando un offset global. La reversión de aplicación debe mantener el bloqueo de reservas inseguras y no reabrir fechas con intervalos históricos inciertos. Un downgrade de esquema solo procede después de cotejar la lectura original y descartar datos nuevos que dependan de columnas retiradas.

## Prueba local de T011

`venv/bin/pytest -q tests/test_historical_time_mapping.py`: 7 casos pasan. Las muestras sintéticas comprueban `09:00` guardado frente a `09:00` local acreditado en Santo Domingo (`13:00 UTC`), un instante ya correcto sin desplazamiento, un bloqueo con extremo sin evidencia, faltante de fuente/zona y horas DST inexistentes/repetidas. Ninguna muestra sintética representa una cita real.
