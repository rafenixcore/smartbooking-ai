# Fase 010: evidencia y puerta de despliegue

## Evidencia local de cierre

T041 cerró los recorridos de aceptación con PostgreSQL 16 descartable y pruebas de integración/regresión. La última corrida fue de 149 pruebas aprobadas y 1 omitida: la prueba dedicada de migración WhatsApp requiere `TEST_MIGRATION_DATABASE_URL`; el upgrade/downgrade/re-upgrade de esa migración ya está documentado en los registros de T008/T039. La suite ejercitó aislamiento por negocio, selección guiada, horarios y zonas, capacidad y traslado, cierres, suspensiones, recuperación de estados/eventos, dirección, teléfono público repetido e históricos desconocidos. `compileall` y `git diff --check` pasaron.

Las pruebas de webhook usan dobles locales; no demuestran una conversación real con Meta. No se inspeccionaron ni alteraron datos de Neon/Railway/producción. El cierre de esta fase no equivale a autorización de despliegue.

## Puerta obligatoria antes del despliegue

1. Respaldar y ensayar la restauración de una copia de producción antes de aplicar migraciones.
2. Ejecutar el inventario de citas futuras activas e históricas con zona, términos, dirección e intervalos no comprobables; resolver y documentar las que puedan bloquear disponibilidad o cambiar la hora local. No inferir valores históricos.
3. Revisar el plan de migraciones completo contra esa copia, verificar `alembic heads`, ejecutar upgrade y rollback/recuperación en staging y comprobar que la migración conserva datos. La migración real requiere autorización explícita y ventana de recuperación.
4. Ejecutar en staging los perfiles focales y smoke tests de panel y menú: negocio único y múltiple, selección/dirección, dos zonas, solapamiento, margen de traslado, cierres, cambio de dirección y reintentos.
5. Probar entrada y salida reales de WhatsApp por cada vínculo/número que se habilite. Comprobar que el vínculo y negocio seleccionados persisten, que la evidencia se invalida al cambiar el vínculo y que el estado de envío se presenta honestamente. No activar recordatorios como parte de esta fase.
6. Resolver las tareas externas que correspondan al lanzamiento (incluida T033 de 007 si se publicará invitación/recuperación) y revisar las variables/secretos en el entorno objetivo.

No desplegar si los pasos 1–5 fallan, si quedan citas activas con intervalo que pueda ocultar disponibilidad sin revisión, o si la restauración no está probada. T035 ya está implementada localmente: un aviso por cita/version cerca de 24 horas, rearmado tras una reprogramación. El cron sigue apagado, así que no se enviarán avisos hasta que se complete su puerta independiente.
