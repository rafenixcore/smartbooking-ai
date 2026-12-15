# Worklog — Registro de tareas y fixes

**Propósito:** toda tarea, fix o cambio de infraestructura que se haga en este repo
**debe quedar anotado aquí**. Es el punto de verdad para que otra sesión (humano o
agente) sepa qué se hizo, qué falta y por qué.

> Este registro conserva decisiones y ejemplos de etapas anteriores. Las menciones sectoriales en entradas históricas no describen el alcance actual del producto.

## Convención (obligatoria)

1. **Antes de empezar** una tarea: búscala en la sección *Backlog*. Si existe, cambia su estado.
2. **Al terminar** una tarea: añade una entrada en *Registro de cambios* (más reciente arriba).
3. Cada entrada debe responder: **qué** cambió, **dónde** (archivo/servicio/variable),
   **por qué**, y **cómo se verificó**. Si no se pudo verificar, decirlo explícitamente.
4. Si una tarea se difiere, va al *Backlog* con el motivo y la fecha — nunca se borra.
5. Los cambios de infraestructura (Railway, Vercel, Neon) se anotan igual que los de código.

Estados: `PENDIENTE` · `EN CURSO` · `HECHO` · `DIFERIDO` · `DESCARTADO`

---

## Inventario de infraestructura (referencia rápida)

| Recurso | Identificador | Notas |
|---|---|---|
| Railway · proyecto | `smartbooking-ai` · `a7faa948-1b61-46e0-a0e4-001d68621971` | entorno `production` = `46e1ecd7-4c20-4804-aa1c-aafc12f4a6ba` |
| Railway · servicio backend | `smartbooking-ai` · `4cb7dbe4-5695-44a9-bfef-3dfd39c090dc` | FastAPI, root `/backend/api-backend`, Serverless ON |
| Railway · servicio cron | `reminders-cron` · `79a8984e-86df-4f2d-a82d-58e2edf067f9` | `alpine:latest`, `*/15 * * * *` |
| Neon · proyecto | `hidden-flower-89025402` (nombre: **smartbooking**) | branch `production`, BD `neondb` |
| Vercel · proyecto | `smartbookin-agent-ai` · `prj_dkWTfgeRvTm8pfEh7IEJ8TiSesGa` | plan Hobby, SPA Vite |
| GitHub | `rafenixcore/smartbooking-ai` (antes `smartbookin-agent-ai`) | Railway y Vercel despliegan de aquí |

---

## Backlog

### Bloqueante — resuelto

| # | Tarea | Estado | Notas |
|---|-------|--------|-------|
| 0 | **Commitear los cambios de `backend/`** | HECHO | Commit `a85bb97` pusheado a `main`. GitHub disparó el deploy `c5cfee6f` → `SUCCESS`. Producción ya es reproducible desde git. Ver la entrada de cierre |

### Producción

| # | Tarea | Estado | Notas |
|---|-------|--------|-------|
| 1 | `VITE_API_URL` en Vercel → URL real del backend | HECHO | Configurado por el usuario; verificado en el bundle y con CORS |
| 2 | Cron externo para recordatorios 24h/2h | **DIFERIDO** | **Apagado a petición del usuario (2026-10-04)**: no tiene sentido enviar recordatorios hasta que el MVP esté terminado y en uso. El servicio `reminders-cron` queda montado y configurado; reactivar = volver a poner `cronSchedule` (`*/15 * * * *`) vía `serviceInstanceUpdate`. Dos cosas quedaron **sin resolver** para cuando se retome: (a) la cadencia no era fiable — el contenedor tardaba ~14 min en terminar y Railway salta ejecuciones; (b) el intervalo de 15 min lo elegí yo a partir de `main.py`, nunca se acordó con el usuario |
| 3 | WhatsApp en producción | **EN CURSO** (2026-11-09) | Negocio `SmartBooking` (id 4) creado y enlazado al número real. Los nombres `META_APP_SECRET` y `META_WABA_TOKEN` ya figuran en Railway, con valores ocultos; falta confirmar permisos del token, suscripción y callback en Meta, y un intercambio real con log `wa_route`. El backend actualizado ya está desplegado; falta la comprobación real del canal. Ver entradas del 2026-11-08 y 2026-11-09 |
| 4 | Serverless (App Sleeping) en Railway | HECHO | Ahorro ~$0.65/mes neto |
| 5 | Parar el servicio si el MVP se pausa | PENDIENTE | Decisión del usuario. Ahorro real ~$0.22/mes |
| 6 | `AI_ENABLED=false` explícito en Railway | HECHO | Estaba off solo por default del código |
| 7 | Sentry: activar o asumir ceguera ante errores | PENDIENTE | `SENTRY_DSN` ausente → $0 de costo, cero monitoreo |
| 8 | Verificar migraciones Alembic aplicadas en Neon | HECHO | Verificación de solo lectura 2026-12-15 tras el despliegue: producción está en `ca1400000001`, una sola cabeza y coincide con el código integrado en `main`. Conteos agregados conservados; detalle en el registro de cierre. |

### Higiene

| # | Tarea | Estado | Notas |
|---|-------|--------|-------|
| 9 | Renombrar proyecto Neon `hidden-flower-89025402` | HECHO | Ahora se llama `smartbooking` |
| 10 | Borrar filas obsoletas de `apscheduler_jobs` | HECHO | 3 filas de junio borradas; tabla en 0 |
| 11 | Quitar `REDIS_URL` de `.env`/`.env.example` | HECHO | Verificado: ningún código lo lee |
| 12 | Limpiar bloque Django/Celery en `docker-compose.yml` | DESCARTADO | Ya estaba limpio. El plan estaba obsoleto |
| 13 | Actualizar docs que describen infra inexistente | PENDIENTE | `MVP_STACK_ANALYSIS.md`, `README.md`, `PROYECTO_STATUS.md` |
| 14 | Pinear dependencias del backend | HECHO | Topes de versión mayor añadidos a `requirements.txt` |
| 17 | Configurar en Codex los MCP globales de Claude Code | **EN CURSO** (2026-11-09) | Definiciones agregadas y TOML validado: AWS, GitHub, Railway, Vercel, Neon, Resend, Sentry, Meta WhatsApp y Cloudflare. Último `codex mcp list`: OAuth pendiente/estado desconocido en los seis servidores HTTP; AWS no tiene credenciales locales utilizables y Railway login espera completar el navegador. Configuración local en `~/.codex/config.toml`; respaldo pre-reparación en `~/.codex/config.toml.pre-mcp-repair.bak`. |
| 19 | Resolver datos de prueba presentes en producción | **PENDIENTE** (2026-11-10) | El usuario confirmó que los 4 negocios actuales son de prueba. Suman 10 citas, 6 clientes y 158 eventos de canal procesados; los negocios 2 y 4 tienen Phone Number ID de WhatsApp. Son datos que alimentan métricas reales del panel. Decidir conservación, limpieza o aislamiento antes de eliminarlos; no se modificó ninguno. |

### Alcance priorizado — UI, acceso y administración

| # | Tarea | Estado | Notas |
|---|-------|--------|-------|
| 15 | Recordatorios y configuración guiada de WhatsApp | **EN CURSO** (2026-12-15) | T035 desplegada: un aviso cercano a 24h por versión de cita, recalculado al reprogramar. Cron #2 sigue apagado; no se están enviando avisos. Alta guiada y explicación de tarifas al dueño quedan pendientes. La contabilidad de mensajes se planificó en #16. |
| 16 | UI, acceso por invitación, recuperación y administración de plataforma | **EN CURSO** (2026-11-10) | Fase 007 desplegada; acceso admin y recuperación verificados. T033 cerrada el 2026-12-15: invitación real recibida/aceptada, enlace consumido rechazado al reutilizarlo, negocio creado y aislado para el dueño, suspensión bloqueó acceso y reactivación lo restauró. Pruebas locales T010/T013/T019/T020 y T040 ya cubrían reenvío, reanudación, auditoría y métricas sintéticas. Producción no tenía historial; panel mostró 0 citas/clientes/mensajes y costo “No disponible”. Queda #67 (mensaje de teléfono duplicado); la capacidad multi-negocio de fase 010 ya está desplegada, pendiente de recorrido real por WhatsApp. |
| 18 | Corregir hallazgos de seguridad y consistencia de T035 | **HECHO** (2026-11-09) | R1–R6 corregidos y probados localmente tras autorización explícita del usuario. Límite `/admin` confirmado: 5 fallos/correo y 20/IP por hora. Nuevas migraciones `b7c2f3e4d590` y `c8e3d4f5a601`; ver `specs/007-platform-admin-access-ui/security-review.md`. Producción no modificada. |
| 20 | Generalizar producto para negocios que trabajan con citas | **EN CURSO** (2026-11-10) | Se reemplazaron las referencias de tijeras en UI y mensajes runtime, y se hizo genérico el ejemplo del prompt y de arquitectura. Sigue pendiente comprobar si el negocio demo sectorial anotado en este WORKLOG continúa en producción y decidir su tratamiento. |
| 21 | WhatsApp multi-negocio desde `/admin` y pausa temporal de Telegram | **HECHO** (2026-11-10) | Backend Railway `8bf3b5cb-955d-4b85-aee8-aab66b1acd24` y frontend Vercel `dpl_6XEKqWdQknRUYSoGaxjLLGPhrXRy` publicados; migración `d9f0a1b2c3d4` aplicada y `/admin` HTTP 200. `TELEGRAM_ENABLED=false` configurado. Método de pago excluido. |
| 22 | Corregir UX del formulario de credenciales WhatsApp en `/admin` | **HECHO** (2026-11-11) | Botón “Guardar credenciales” deshabilitado sin cambios; validación numérica 5–64 en cliente y servidor; mensajes distintos para campos incompletos, formato y conflicto; el 422 del backend ya se muestra en la UI; vaciar ambos pide confirmación. Ver entrada del 2026-11-11. |
| 23 | Auditoría integral de producto, flujos y decisiones previa al plan | **HECHO** (2026-11-18) | Informe integral y banco de 18 decisiones guardados en `docs/AUDITORIA_INTEGRAL_CITAS_2026-11-18.md` y `docs/BANCO_DECISIONES_CITAS_2026-11-18.md`. No se implementó producto ni se tocó producción. |
| 24 | Especificar correcciones de citas y ordenar tareas por Luna/Sol | **HECHO** (2026-11-19) | Nueva spec 010 y 38 tareas: 33 Luna, 5 Sol; decisiones D01–D18 siguen pendientes, sin implementación ni despliegue. |
| 25 | Incorporar decisiones de producto a la spec 010 | **HECHO** (2026-11-19) | D01–D23 registradas; spec y 41 tareas ajustadas a varios negocios por dueño con un WhatsApp, agenda global, traslado y pagos diferidos. Sin código ni despliegue. |
| 26 | Cerrar reglas de antelación, incrementos, preparación, traslado, notas y corrección de estado | **HECHO** (2026-11-19) | Decisiones D24–D30 registradas y reflejadas en spec 010 y tareas; sin implementación. |
| 27 | Resolver discrepancias entre spec y tareas de la fase 010 | **HECHO** (2026-11-19) | Alineadas la prueba final de US8, administración del número compartido, comprobación real de WhatsApp, confirmación inicial, servicios existentes y caso sin negocios activos. Solo documentación; ver registro de cambios. |
| 28 | Cerrar ambigüedades restantes y plan técnico de la fase 010 | **HECHO** (2026-11-19) | Términos de citas históricas, dirección opcional y teléfono de contacto compartido definidos en spec/tareas; plan y artefactos de diseño 010 creados. T001–T003 y aprobación de tareas siguen siendo puertas previas a código. |
| 29 | Cerrar reglas finales de citas confirmadas y preparar fase 010 | **HECHO** (2026-11-19) | SC-09 distingue términos históricos comprobables; D31–D32 resuelven cambios de traslado y dirección con citas futuras; la fase 010 quedó seleccionada para Spec Kit. T001–T003 siguen como primeras tareas de diseño e inventario antes de programar. |
| 30 | Exigir cambio de modelo antes de tareas Luna/Sol | **HECHO** (2026-11-19) | Regla persistente en AGENTS.md y explícita en tareas 010: detenerse si el modelo activo no coincide con el asignado y pedir al usuario el cambio antes de ejecutar. |
| 31 | Completar T001–T002 de la fase 010 | **HECHO** (2026-11-19) | T001 formalizó las reglas; T002 inventarió Neon en solo lectura: 10 citas pasadas según `date` guardado, 9 confirmadas/1 cancelada, cero futuras activas, cero bloqueos, términos/dirección/hora local originales no comprobables por cita. Tres fechas preceden a `created_at`; ver research R8. T003 se completó en #32. |
| 32 | Completar T003, diseño técnico de fase 010 | **HECHO** (2026-11-19) | Sol; solo documentación. Plan técnico, investigación R9 y consistencia con modelo/contratos/tareas revisados. No se implementó código ni se modificó Neon. |
| 33 | Ejecutar bloque 1 de implementación de fase 010 | **HECHO** (2026-12-15) | T004–T034, T036, T038–T041 y T043 completadas; T035 se cerró bajo WORKLOG #15. Paquete integrado mediante PR #4, commit de producción `11d5a0607e949659a670aea355d861733075ad2b`. Neon migró desde `d9f0a1b2c3d4` hasta `ca1400000001` durante el arranque de Railway. Railway `2a7296b7-64ac-43d0-8115-423813e8755f` quedó `SUCCESS`; Vercel producción quedó `READY`. GET de solo lectura a web y API `/` respondió HTTP 200. Neon confirmó en solo lectura 6 negocios, 6 clientes, 158 eventos, 10 citas, 0 citas futuras, 0 bloques y 0 excepciones. La copia de recuperación y el ensayo aislado están documentados abajo; no hubo escrituras manuales de datos ni mensajes de WhatsApp. Prueba de canal real permanece en backlog #3. Pruebas locales: backend 542 aprobadas/117 omitidas por requerir URLs de base de pruebas; frontend 77/77; Playwright 4/4; TypeScript, build, compileall, Alembic y diff-check correctos. |
| 34 | Implementar vínculo WhatsApp por dueño de fase 010 (T008) | **HECHO** (2026-11-19) | Sol; vínculo único por dueño/Phone Number ID, migración reversible de vínculos heredados, resolución de negocios activos, atribución de estados de Meta al negocio emisor y barrera previa a selección. Menú/selección completados por T009 en #35. Sin despliegue ni migración externa. |
| 35 | Completar administración del vínculo y selección WhatsApp multi-negocio (T042/T009) | **HECHO** (2026-11-19) | Luna; `/admin` muestra el negocio que tiene el vínculo y confirma la reasignación; el webhook permite elegir/cambiar negocio, revalida selección por versión/estado y pagina listas. El estado de selección vive separado del contexto tenant. Migración PostgreSQL 16 local verificada; no se desplegó ni se modificó Neon/Railway/producción. |
| 36 | Caracterizar discrepancias de fecha y hora de fase 010 (T010) | **HECHO** (2026-11-19) | Luna; pruebas de contrato para fecha inválida, entrada manual/guided sin zona, offset, bloqueo horario, límites de día, zona del navegador y consulta “hoy” del dashboard. Los casos defectuosos fallan actualmente por diseño y quedan para T012; no se cambió producto. Siguiente T011 requiere Sol. |
| 37 | Preparar mapeo horario histórico de fase 010 (T011) | **HECHO** (2026-11-19) | Sol; preflight puro y probado para citas/bloqueos con evidencia individual y zona original, preservación del valor almacenado, conteos/horas de muestra y reversión documentada. Inventario T002: 10 citas sin prueba para conversión y 0 bloqueos. No hubo DDL, escritura externa ni migración real. Siguiente T012 requiere Luna. |
| 38 | Unificar el contrato temporal por zona de negocio (T012) | **HECHO** (2026-11-19) | Luna; cambio de zona retorna 409 mientras existan citas futuras activas y se habilita después de resolverlas. El usuario eligió bloquear hasta revisar citas. Cobertura focal y build pasan; sin migración histórica ni despliegue. |
| 39 | Proteger capacidad global del dueño y referencias de citas (T014) | **HECHO** (2026-11-19) | Sol; operación transaccional con bloqueo por dueño, ocupaciones GiST y rutas REST de creación, cambio y cancelación. Se retiró unicidad servicio/fecha que impedía re-reservar tras cancelar. Diez casos focales pasan; Alembic upgrade/downgrade/upgrade en base vacía. T015 conectará WhatsApp; T021 revisará legado. Sin despliegue. |
| 40 | Unificar panel y WhatsApp en la operación de citas (T015) | **HECHO** (2026-11-19) | Luna; la capa del bot usa T014 al crear, reprogramar y cancelar; la disponibilidad respeta la capacidad global y el traslado aún no configurado bloquea el segundo negocio temporalmente. Conflictos al reservar/reprogramar ofrecen opciones nuevas. 11 pruebas focales y `compileall` pasan; la suite extensa requiere PostgreSQL local porque `postgres` no resuelve en este entorno. Sin cambios externos. |
| 41 | Configurar anticipación y permitir navegar fechas futuras (T016) | **HECHO** (2026-11-19) | Luna; mínimos por negocio (horas, guardados en minutos) y máximos por negocio (días), vacíos por defecto. Disponibilidad y mutaciones aplican ambas reglas. El menú de fechas pagina de tres meses en tres sin tope comercial. 18 pruebas backend, 4 pruebas de Configuración y build frontend pasan. No se ejecutaron migraciones externas. |
| 42 | Configurar y aplicar margen de traslado del dueño (T017) | **HECHO** (2026-11-19) | Luna; margen único del dueño, requerido para reservas en sedes adicionales; se aplica en ambos sentidos en disponibilidad, creación y reprogramación. Aumento incompatible devuelve citas afectadas y conserva el ajuste previo. 11 integraciones de capacidad/traslado pasan; migración downgrade/upgrade, 24 pruebas focales y 6 de UI pasan; build aprobado. Solo PostgreSQL descartable local; sin Neon/Railway/producción. |
| 43 | Detectar solapamiento de horarios entre negocios (T018) | **HECHO** (2026-11-19) | Comparación semanal de intervalos entre zonas IANA y aviso de citas futuras que quedarían fuera. El dueño corrige o confirma; no se toca ninguna cita. Integración PostgreSQL 16 descartable verifica preview, confirmación y rechazo posterior de doble reserva. 1 prueba UI y build pasan. Sin cambios externos. |
| 44 | Cubrir archivo de clientes/servicios y términos históricos (T019) | **HECHO** (2026-11-19) | PostgreSQL 16 descartable confirma que archivar conserva citas pasadas/futuras; editar servicio cambia la relación de catálogo, no conserva evidencia de términos históricos; la ocupación activa permanece en el intervalo inicial. T021 ahora registra snapshots nuevos y etiqueta estos registros previos como no comprobados. Sin cambios externos. |
| 45 | Guardar términos de cita y revisar intervalos heredados (T021) | **HECHO** (2026-11-19) | Snapshots de servicio/dirección al reservar; términos antiguos quedan desconocidos; las citas futuras activas desconocidas bloquean el día local con traslado, hasta revisión explícita del dueño en panel/API. Validado en PostgreSQL 16 descartable. Sin despliegue ni migración externa. |
| 46 | Exigir decisión por cita al cerrar fecha o franja (T022) | **HECHO** (2026-11-19) | Vista previa parcial, decisión por cada cita (conservar/cancelar/reprogramar), confirmación de contacto manual para cambios, reprogramación bajo disponibilidad/capacidad y resolución persistida en cierre. Integraciones PostgreSQL y UI pasan. Sin cambios externos. |
| 47 | Configurar incremento por negocio y elección explícita de preparación (T023) | **HECHO** (2026-11-19) | Incremento inicial 15 editable; servicios heredados bloqueados hasta que el dueño elija su preparación; 0 es válido si se selecciona. Alineado spec 006: límite 09:40 y paso 15 ofrece 09:45. Integraciones, motor, UI/build pasan; cron intacto. Sin despliegue ni migración externa. |
| 48 | Caracterizar suspensión en WhatsApp y recordatorios (T024) | **HECHO** (2026-11-19) | La selección de sede suspendida se invalida antes de datos tenant; el recordatorio aún incluye negocios suspendidos, reproducido como `xfail` para T027. Sin despliegue. |
| 49 | Caracterizar duplicados, fallas y respuesta Meta perdida (T025) | **HECHO** (2026-11-19) | Dos fallas previas reproducidas; T026 ya corrigió selección duplicada y reintento previo a mutación. Entrega Meta ambigua queda marcada para conciliación. Sin despliegue. |
| 50 | Persistir idempotencia y recuperación de WhatsApp (T026) | **HECHO** (2026-11-19) | Evento global, resultado de cita atómico e intención saliente durable con entrega desconocida sin reenvío. 61 pruebas focales y migración reversible pasan en PostgreSQL descartable. T027 continúa integración de suspensión y operación. Sin cambios externos. |
| 51 | Integrar suspensión, recuperación y medición operativa del canal (T027) | **HECHO** (2026-11-19) | Recordatorios excluyen negocios suspendidos; resumen interno protegido contabiliza estados pendientes/atascados/recuperables/completados/desconocidos sin PII; reintentos desconocidos no se reenvían. 58 pruebas pasan; 20 pruebas que requieren PostgreSQL local se omitieron porque el socket Docker no está disponible en este entorno. T028 inicia dentro del mismo modelo. Sin despliegue ni migración externa. |
| 52 | Desactivar interpretación IA y atajos de texto libre en WhatsApp (T028) | **HECHO** (2026-11-19) | Se quitó NLU como fallback de clientes en WhatsApp/Telegram, se retiraron atajos de reserva/consulta por texto y promesas de lenguaje natural; el texto inesperado vuelve al menú o mantiene el flujo con navegación. Cuotas no interrumpen turnos iniciados. 71 pruebas focales pasan. |
| 53 | Pedir servicio antes de ofrecer horas y revalidar la selección (T029) | **HECHO** (2026-11-19) | No se usa servicio predeterminado ni se consulta disponibilidad sin servicio; agotamiento ofrece fechas navegables; confirmación revalida y la escritura transaccional protege conflictos. 27 pruebas focales pasan. |
| 54 | Distinguir horario no configurado de día cerrado y confirmar horario inicial (T030) | **HECHO** (2026-11-19) | Luna; sin reglas semanales se elimina 09:00–18:00 implícito; el backend diferencia día no configurado de día cerrado y mantiene aperturas explícitas por excepción. El dueño termina el perfil en la pantalla de horarios; días sin regla se muestran sin abrir ni horas ficticias. El bot avisa si no hay horario para ese día. Frontend 3 pruebas, build, `compileall` y diff check pasan; sin migración/despliegue. El alta todavía permite entrar al panel sin guardar horario, y la creación manual desde panel/API requiere validación explícita en T039. |
| 55 | Normalizar teléfonos y resolver duplicados de clientes (T031) | **HECHO** (2026-11-19) | Normalización de presentación por negocio sin inferir prefijo de país; selección explícita de ficha principal, transferencia transaccional de citas/lista de espera, archivo de secundarias y evento auditable. Bot no selecciona coincidencia arbitraria. Migración local verificada; sin despliegue. |
| 56 | Aplicar estados válidos y corrección auditable de citas (T032) | **HECHO** (2026-11-19) | Estados cerrados y transiciones centrales; finalización solo tras duración + preparación; reactivación revisa capacidad atómicamente y deja auditoría. PostgreSQL local focal y build verificados; la suite tenant amplia tiene fallos anteriores por conexión global no configurada. Sin despliegue. |
| 57 | Identificar negocio/dirección y resultado de avisos de cita (T034) | **HECHO** (2026-11-19) | Confirmaciones/cambios/cancelaciones guiados usan nombre del negocio y dirección snapshot. Panel y menú del dueño informan que no se envió aviso y piden contacto manual. No existe prueba persistida de canal ni plantilla de cambio; automatización se condiciona a T039 y plantilla Utility aprobada. Sin despliegue. |
| 58 | Revisar y aplicar cambios de dirección a citas futuras (T043) | **HECHO** (2026-11-19) | T043 [Luna]. Revisión por cita, decisiones explícitas, snapshots elegidos en transacción, protección contra revisión obsoleta; contacto manual hasta T039. Ver registro de cambios. |
| 59 | Separar límites de acceso, API y webhook (T036) | **HECHO** (2026-11-19) | T036 [Luna]. Contadores atómicos PostgreSQL con HMAC, acceso/API/webhook separados, cuotas por día local y limpieza a 90 días; migración y concurrencia verificadas en PostgreSQL 16 descartable. |
| 60 | Paginar y filtrar listados del panel y del menú (T038) | **HECHO** (2026-11-19) | T038 [Luna]. API y panel paginan negocios/clientes/citas, buscan en servidor y reciben resúmenes anexos por cita; selector filtra suspendidos y tolera estado persistido antiguo. Menú WhatsApp muestra páginas de hasta 20 con navegación anterior/siguiente; métricas diarias agregan en SQL sin truncamiento de 500 filas. Frontend: 5 pruebas focales y build; backend: 24 pruebas focales y `compileall`. Sin cambios externos. Ver registro de cambios. |
| 61 | Preparación verificable del canal y reservas manuales (T039) | **HECHO** (2026-11-19) | T039 [Luna]. Panel separa preparación manual/WhatsApp con estado por negocio; prueba de WhatsApp exige evento completado con salida aceptada, negocio/número actuales y fecha posterior al cambio del vínculo. La operación común de reserva/cambio/restauración rechaza fechas fuera de horario o dentro de cierres. 14 pruebas backend focales, 10 frontend, build, compileall y diff check; sin migración DB ni cambios externos. Ver registro de cambios. |
| 62 | Recorrido transversal de invitación, alta, permisos y métricas (T040) | **HECHO** (2026-11-19) | T040 [Luna]. PostgreSQL 16 local `smartbooking_migration_test_t040`: 35 backend, 15 UI y 2 E2E aprobados con datos sintéticos. En ese momento no se envió invitación por Resend ni se hizo recorrido real; T033 se cerró el 2026-12-15 tras el recorrido real registrado en la fase 007. Contenedor eliminado, socket temporal ausente; sin cambios externos. Ver registro. |
| 63 | Recorrido final US1–US8 y decisión de despliegue (T041) | **HECHO** (2026-11-19) | PostgreSQL 16 descartable: 149 pruebas de integración/regresión aprobadas, 1 prueba de migración omitida por requerir `TEST_MIGRATION_DATABASE_URL` (upgrade/downgrade/re-upgrade ya está en T008/T039). Criterio y bloqueos previos a despliegue en el quickstart. No se probó Meta real ni se tocaron datos externos. T035 diferida. |
| 64 | Reparar carpeta temporal de Claude Code | **HECHO** (2026-11-22) | El registro de VS Code confirmó que el ajuste local del proyecto se ignoraba. `CLAUDE_CODE_TMPDIR` se movió a `~/.claude/settings.json` y apunta a `~/.claude/tmp` (UID 1000, modo 700); se eliminó el ajuste local inválido. El binario 2.1.328 de la extensión pasó `doctor`; falta comprobación del panel al reintentar. |
| 65 | Evaluar WhatsApp como entrada a autoservicio de citas | **DIFERIDO** (2026-12-14) | Idea del usuario: menú breve en WhatsApp, botón hacia un Flow nativo o una página propia, con avisos y recordatorios todavía por WhatsApp. Investigación, alternativas, impacto y criterios de piloto en `docs/IDEA_ENTRADA_WHATSAPP_AUTOSERVICIO_2026-12-14.md`. Motivo del diferimiento: falta elegir variante y medir costo/conversión; no cambia el alcance ni la puerta de despliegue de 010 y no reactiva #15. |
| 66 | Verificar migración de buffer de servicio en BD de desarrollo (006 T003) | **HECHO** (2026-12-14) | PostgreSQL 16 local descartable: un servicio anterior a `b2c3d4e5f6a7` obtuvo `buffer_minutes=0` y lo conservó después de `alembic upgrade head` (`ca1300000001`). Instancia y datos eliminados; sin Neon ni producción. |
| 67 | Mostrar respuesta clara ante teléfono de negocio duplicado | **EN CURSO** (2026-12-15) | Corrección local: el endpoint convierte `businesses_phone_number_key` en HTTP 409 con indicación de usar otro teléfono; la UI existente presenta ese detalle. Pendiente desplegar fase 010 y verificar en producción el teléfono compartido entre negocios del mismo dueño. No se desplegó ni se cambió producción. |
| 57 | Identificar negocio/dirección y resultado de avisos de cita (T034) | **HECHO** (2026-11-19) | Registro duplicado de #57 corregido: T034 quedó completada; ver entrada de cambios. |

**Recomendaciones diferidas para #15 (no son comportamiento actual):**

1. **Un solo recordatorio aproximadamente 24 horas antes de la cita.** Implementado localmente en T035, ligado a la versión de cita y rearmado si se reprograma. El cron de producción sigue apagado (#2); la prueba real de WhatsApp en producción aún es pendiente (#3).
2. **Alta guiada de WhatsApp.** Explicar cómo registrar el número, configurar Meta, guardar Phone number ID y WABA ID y hacer una cita de prueba. Guardar IDs por sí solo no activa ni valida el canal.
3. **Estado verificable del canal en la UI.** Distinguir «faltan datos», «IDs guardados» y «conexión probada». El último estado debe depender de una prueba real, no solo de que haya IDs.
4. **Lista de preparación en el dashboard.** Guiar al dueño por servicios, horarios, configuración de WhatsApp y primera cita de prueba, e indicar cuándo se enviaría el único recordatorio.
5. **Identidad visual propia y consistente.** Resuelta en #16 con la marca Turno elegida por el usuario e integrada en acceso, navegación, favicon y correo.
6. **Etiquetas de métricas precisas.** Resueltas en T032 de #16 según el cálculo real del backend; no se presentan importes como dinero cobrado.
7. **Límites y costos visibles.** Explicar que el modelo actual soporta un número de WhatsApp por negocio y que un recordatorio con plantilla de utilidad puede generar un cargo por entrega de Meta. No prometer gratuidad de los 1.000 mensajes de servicio para recordatorios.

**Decisión operativa pendiente:** comprobar el canal y la cadencia antes de valorar la activación del cron externo (#2). Esta lista no autoriza activarlo.

**Alcance conversado para #16 (decisiones históricas; estado actual en `specs/007-platform-admin-access-ui/tasks.md` y `security-review.md`):**

1. **Cuenta de administrador de plataforma separada.** El dueño de la aplicación tendrá una identidad y permisos de plataforma para gestionar cuentas de negocio y consultar métricas globales. Crear esta cuenta mediante bootstrap/control administrativo; no ofrecer registro público de administradores.
2. **Invitación de dueños por correo.** El administrador invita, puede reenviar o revocar invitaciones y consulta su estado (pendiente, aceptada o vencida). El dueño acepta, establece su contraseña y continúa el alta guiada del negocio. La recuperación de contraseña también se hace por correo. Los plazos, límites y reglas del proyecto de referencia Pacelas son referencias de diseño, no requisitos ya acordados para SmartBooking.
3. **Separación de permisos y pantallas.** El panel de plataforma va separado del panel del negocio. Validar permisos en backend en cada operación, mantener a cada dueño limitado a sus propios datos y registrar acciones administrativas sensibles en una bitácora. Se recomienda MFA para la cuenta de plataforma.
4. **Gestión de cuentas.** Mostrar negocios invitados/activos/suspendidos y permitir administrar invitaciones y estado de cuenta. La regla actual limita a un negocio por dueño; mantenerla en la propuesta mientras no se decida explícitamente cambiarla.
5. **Métricas de plataforma.** Considerar conteos y tendencias agregadas de negocios y su estado de incorporación, clientes, citas y actividad de mensajes (enviados, entregados y fallidos), además de costo estimado/real cuando haya datos que lo sustenten. Etiquetar claramente estimaciones y periodos.
6. **Privacidad del panel.** Mostrar agregados sin exponer por defecto conversaciones, contenido de mensajes ni teléfonos completos de clientes. Si soporte requiere acceso detallado, limitarlo y dejar registro de auditoría.
7. **Costos de WhatsApp: brecha actual.** El sistema registra estados en logs, pero no mantiene un libro durable de mensajes asociados a negocio, tipo/categoría de plantilla, estado y tarifa aplicable. Por ello hoy no puede ofrecer gasto real confiable por negocio ni una métrica financiera global. Para calcularlo habrá que persistir esos datos y conciliarlos con la facturación de Meta; hasta entonces mostrarlo como no disponible, o como estimación explícita si se implementa una metodología.

**Alcance implementado de #16:** UI/flujo de acceso por invitación, aceptación, recuperación/restablecimiento de contraseña y panel `/admin` con bootstrap controlado de la primera cuenta. La referencia Pacelas solo aportó el patrón de correo; la especificación 007 fija plazos y límites. La entrega real de correo, el recorrido manual y los hallazgos de seguridad siguen abiertos.

**Reservado para después:** ajustes de recordatorios/WhatsApp, onboarding guiado del canal y explicación de costos al dueño (#15). La base de datos de mensajes y el estado estimado/real de gasto en `/admin` están planificados en #16; «gasto real» requiere conciliación con fuente de facturación.

### Deuda conocida (no bloquea)

- **#3 WhatsApp:** los nombres `META_WABA_TOKEN` y `META_APP_SECRET` ya figuran en
  Railway (2026-11-09), pero la lectura OAuth oculta sus valores y no confirma permisos
  ni suscripción de WABA. Aún falta una prueba real con `wa_route`. El POST devuelve
  HTTP 200 incluso si rechaza una firma inválida; ver auditoría del 2026-11-08.
  Revisar `docs/WHATSAPP_ONBOARDING.md` y `WHATSAPP_COSTING.md`.
- **500 transitorio en el primer request tras dormir Neon.** Con el contenedor frío y
  Neon suspendido, la primera query puede fallar con 500; el reintento funciona. Ocurre
  porque el pool de conexiones mantiene handles muertos. Mitigación pendiente de decidir
  (`pool_pre_ping=True` en `create_async_engine` sería lo natural).
- **Secretos expuestos el 2026-10-04:** `DATABASE_URL`, `JWT_SECRET_KEY`,
  `TELEGRAM_BOT_TOKEN`, `INTERNAL_CRON_TOKEN` y `META_VERIFY_TOKEN` quedaron en el
  transcript de la sesión. Rotación pendiente de decisión del usuario.

---

## Registro de cambios

### 2026-12-15 — Integración y verificación de producción de fase 010

**Qué:** se integró el paquete de citas confiables con PR #4 (`11d5a0607e949659a670aea355d861733075ad2b`). Railway producción aplicó las migraciones de `d9f0a1b2c3d4` a `ca1400000001` durante el arranque; servicio backend `SUCCESS`. Vercel publicó `main` y quedó `READY`. La consulta HTTP `GET /` en ambos servicios respondió 200. Consultas de solo lectura a Neon confirmaron `alembic_version=ca1400000001` y conteos conservados: 6 negocios, 6 clientes, 158 eventos procesados y 10 citas; 0 citas futuras, 0 bloques y 0 excepciones. No se añadieron datos sintéticos ni se enviaron mensajes WhatsApp. Sigue pendiente un intercambio real del canal, indicado en backlog #3.

**Dónde:** GitHub PR #4 y commit de integración; Railway producción `smartbooking-ai`, deployment `2a7296b7-64ac-43d0-8115-423813e8755f`; Vercel `smartbooking.rafenixcore.com`; Neon `smartbooking` / rama `production` / BD `neondb`; backlog #3, #8, #15, #16 y #33.

**Por qué:** completar la puesta en producción de fase 010, validada primero en una copia aislada de los datos productivos, con el usuario autorizando la prueba directa porque el servicio aún no tiene clientes.

**Verificación:** suites locales registradas arriba; logs Railway muestran las 16 migraciones aplicadas y `Application startup complete`; estado Railway `SUCCESS`; Vercel `READY`; HTTP 200 de `https://smartbooking.rafenixcore.com` y `https://smartbooking-ai-production.up.railway.app/`; SQL agregado de solo lectura confirmó versión y conteos. La prueba del flujo real de WhatsApp no se ejecutó.


### 2026-12-15 — Verificación local y corrección de fixtures para el paquete 010

**Qué:** se actualizaron mocks desfasados respecto a contratos actuales de paginación, readiness, Telegram pausado, disponibilidad por negocio y zona horaria en tests frontend/backend/E2E. El mapper de citas ahora ofrece `Servicio no identificado` cuando los términos están verificados pero no hay nombre persistido ni servicio cargado; se agregó una prueba de regresión. Se alinearon tipos de los fixtures de autenticación y se retiraron imports frontend sin uso. No se modificó producción.

**Dónde:** `frontend/src/services/api.ts`, `frontend/src/services/api.appointments.test.ts`, `frontend/src/pages/BusinessOnboarding.tsx`, `frontend/src/pages/TestUI.tsx`, `frontend/src/store/authStore.test.ts`, `frontend/e2e/login.spec.ts`; fixtures de `backend/api-backend/tests/test_booking_confirmation_flow.py`, `test_calendar_and_check_screens.py`, `test_cancel_and_modify_screens.py`, `test_get_customer_appointment.py`, `test_inline_callbacks.py`, `test_owner_channel_binding.py`, `test_owner_channel_unlink.py` y `test_past_slots_filter.py`; backlog #33.

**Por qué:** la auditoría de salida encontró que algunas pruebas aún simulaban respuestas previas a la paginación, readiness y las nuevas validaciones por negocio; el chequeo TypeScript también mostró que el nombre del servicio podía quedar indefinido para un caso válido de datos históricos.

**Verificación:** backend completo: 542 aprobadas y 117 omitidas porque requieren `TEST_DATABASE_URL` (una requiere `TEST_MIGRATION_DATABASE_URL`); frontend Vitest 77/77; Playwright 4/4; ESLint 0 errores y 33 avisos; `npx tsc --noEmit`, build Vite, `compileall`, `alembic heads` (una cabeza `ca1400000001`) y `git diff --check` aprobados. No se desplegó ni migró producción.

### 2026-12-15 — Ensayo de migraciones 010 sobre copia Neon de producción

**Qué:** se creó `test010-migrations-20261215` (`br-steep-paper-ayjjv46r`) como hija de la copia de recuperación y se aplicaron las 16 revisiones desde `d9f0a1b2c3d4` hasta `ca1400000001`. Luego se ejecutó downgrade a `d9f0a1b2c3d4` y upgrade otra vez a `ca1400000001`; ambos terminaron correctamente. Tras la migración, los conteos/fingerprint coincidieron con producción: 6 negocios, 6 clientes, 158 eventos procesados y 10 citas; cero citas futuras activas y cero ocupaciones históricas inferidas. La rama temporal vence 2026-12-16T14:30Z y su compute quedó suspendido. Producción no se modificó.

**Dónde:** Neon `smartbooking`, rama temporal `br-steep-paper-ayjjv46r`, endpoint `ep-long-silence-ay16kqr5`; cadena Alembic local hasta `ca1400000001`; estado #33 de este WORKLOG.

**Por qué:** validar el despliegue de esquema contra una copia con datos y PostgreSQL 18, además de probar una vía de reversión sin inferir intervalos para citas históricas.

**Verificación:** `alembic upgrade head`, `alembic downgrade d9f0a1b2c3d4` y segundo `upgrade head` terminaron con código 0. Consultas SQL agregadas antes/después confirmaron versión, conteos y huella de citas idéntica. Compute suspendido. La rama de recuperación de producción permanece intacta; no se ejecutó migración ni deployment sobre producción.

### 2026-12-15 — Copia de recuperación previa a prueba controlada

**Qué:** se registra la autorización del usuario para validar fase 010 directamente en producción debido a que aún no hay clientes. Se creó la rama Neon `pre010-prod-restore-20261215` (`br-round-morning-aylicr4n`) desde producción, parent LSN `0/27C7200` y timestamp `2026-12-15T14:09:21Z`. Se creó un compute de 0.25 CU para cotejar la copia; leyó `alembic_version=d9f0a1b2c3d4`, 10 citas y cero activas futuras, coincidente con el inventario de producción. El compute quedó suspendido. Es una copia de recuperación, no una restauración ensayada ni staging para la app. Intentar proteger la rama fue rechazado porque el plan de Neon no ofrece protección de ramas. No se ejecutó despliegue, migración productiva ni envío de WhatsApp.

**Dónde:** alcance #33 de este WORKLOG; Neon `smartbooking`, rama `production`; `specs/010-reliable-appointments/quickstart.md`.

**Por qué:** avanzar hacia el lanzamiento sin staging formal, conservando una ruta de recuperación y acotando el riesgo para los negocios y datos de prueba existentes.

**Verificación:** `neon_list_branches` confirmó la copia lista, su rama padre, LSN y timestamp; consultas SQL de solo lectura confirmaron versión y conteos. El endpoint de validación quedó suspendido. La creación inicial con `suspend_timeout_seconds` explícito falló sin crear rama; la protección fue rechazada por limitación del plan. La recuperación/restauración y el ensayo de migraciones siguen pendientes; no se cambió la rama production.

### 2026-12-15 — Revisión de solo lectura de puertas de despliegue 010

**Qué:** se contrastó el estado real de Neon/Railway con la puerta de despliegue de fase 010. Neon tiene únicamente la rama `production`; `alembic_version` es `d9f0a1b2c3d4`, mientras que el árbol local tiene una cabeza `ca1400000001`, 16 revisiones más adelante. Inventario agregado actual: 10 citas, ninguna activa futura, 9 confirmadas pasadas, 1 cancelada pasada, cero `time_blocks`; tres fechas de cita son anteriores a `created_at`, sin inferir causa. La migración 010 y sus recorridos no se han ensayado en una copia de producción/staging. El servicio backend de Railway tiene como último deployment consultado el commit `5526af6`, igual al `HEAD` local, pero el árbol de trabajo contiene cambios sin registrar en Git.

**Dónde:** consultas de solo lectura a Neon `smartbooking`/rama `production`; lectura de deployments de Railway; `alembic heads/history`; estado Git; `specs/010-reliable-appointments/quickstart.md` y este WORKLOG.

**Por qué:** determinar si ya están cubiertas las puertas previas a desplegar la fase 010 y evitar confundir la verificación local con staging o producción.

**Verificación:** Neon devolvió una fila `alembic_version` con `d9f0a1b2c3d4`; la lista de ramas devolvió solo `production`; consultas SQL agregadas no devolvieron PII; `alembic heads` mostró una única cabeza `ca1400000001`. No se creó una rama, backup, restauración, migración ni deployment; tampoco se modificaron datos externos. La restauración y el ensayo completo siguen pendientes.

### 2026-12-15 — T035: aviso único de 24 horas por versión de cita

**Qué:** se sustituyeron los avisos de 24h/2h por uno alrededor de 24 horas y se vinculó el estado enviado a una versión de la cita. Reprogramar a otra fecha incrementa esa versión y deja el nuevo aviso pendiente; reutilizar la misma fecha no crea una versión nueva. La migración conserva como avisadas las citas que ya tenían una notificación 24h o 2h para no enviar duplicados al actualizar.

**Dónde:** `backend/api-backend/app/{models.py,services/appointment_capacity.py,services/background_tasks.py,api/internal_jobs.py}`, migración `alembic/versions/ca1400000001_appointment_reminder_versions.py`, pruebas de recordatorio y `specs/010-reliable-appointments/`.

**Por qué:** cumplir la preferencia de un solo recordatorio y evitar que un aviso enviado para el horario anterior suprima el aviso de una cita reprogramada.

**Verificación:** las regresiones de reprogramación, ventana única y escritura de versión fallaron antes de sus correcciones y quedaron verdes después. Pasaron 16 pruebas de recordatorios/versionado y 8 de capacidad; `compileall`, `alembic heads` (un único head `ca1400000001`) y `git diff --check` pasaron. La migración pasó upgrade/backfill/downgrade en SQLite en memoria; no hubo PostgreSQL local disponible (`TEST_MIGRATION_DATABASE_URL` ausente). No se activó el cron ni se desplegó o modificó producción.

### 2026-12-15 — Mensaje claro para teléfono de negocio duplicado (#67)

**Qué:** `POST /api/businesses/` ahora reconoce el conflicto de la restricción de teléfono y responde HTTP 409: “Este teléfono ya está en uso por otro negocio. Usa otro teléfono de contacto.” Otros errores de integridad siguen propagándose como errores; el formulario ya muestra el detalle del servidor.

**Dónde:** `backend/api-backend/app/api/businesses.py`, `backend/api-backend/tests/test_business_mvp_limit.py`, Backlog #67 de este WORKLOG.

**Por qué:** el recorrido real de T033 mostró HTTP 500 con un mensaje genérico cuando la BD de producción rechazó un teléfono repetido.

**Verificación:** primero se añadió y ejecutó una prueba que falló por el `IntegrityError` sin manejar; después de la corrección, `tests/test_business_mvp_limit.py` pasó (8/8) y `git diff --check` pasó. La prueba usa una restricción simulada; no se desplegó ni se probó de nuevo en producción. La verificación de reutilización del teléfono entre negocios queda pendiente de la puerta de despliegue de 010.

### 2026-12-15 — T033 cerrada con pruebas locales y recorrido real

**Qué:** se cerró T033 tras el recorrido en producción y se corrigió el estado de `tasks.md`, `plan.md` y `quickstart.md`. Se confirmó invitación pendiente, entrega, aceptación y rechazo de enlace reutilizado; el dueño creó su negocio, solo vio ese negocio, perdió acceso al suspenderlo y lo recuperó al reactivarlo. El panel mostró cero actividad y costo “No disponible” porque no había historial.
**Dónde:** `specs/007-platform-admin-access-ui/{tasks.md,plan.md,quickstart.md}` y entrada #16 de este WORKLOG.
**Por qué:** el recorrido solicitado ya está cubierto; reenvío, reanudación, auditoría y métricas sintéticas estaban verificados por pruebas locales previas (T010/T013/T019/T020/T040), así que no hace falta sembrar datos en producción.
**Verificación:** resultado del recorrido informado por el usuario y evidencia local ya registrada; T040: 35 pruebas backend, 15 UI y 2 Playwright con fixtures sintéticos. No se añadieron ni ejecutaron pruebas nuevas; no se modificó producción. La incidencia de teléfono duplicado queda separada en #67.

### 2026-12-15 — Métricas de T033 revisadas para periodo sin actividad

**Qué:** se registraron los valores que mostró el panel de plataforma en el intervalo 2026-11-16–2026-12-15 UTC: 6 negocios, 0 citas, 0 clientes con citas, 0 mensajes y costo de WhatsApp “No disponible”; la cobertura entregados fue 0/0.
**Dónde:** panel de plataforma `/admin` en producción; entrada #16 de este WORKLOG.
**Por qué:** revisar el resumen global y la etiqueta de costo durante T033.
**Verificación:** cifras copiadas del reporte del usuario. El usuario confirma que la plataforma no tiene historial. La etiqueta no presenta costo como real cuando no hay mensajes/tarifas; los conteos no se pueden contrastar sin datos de prueba. T033 continúa abierta hasta sembrar datos sintéticos en un entorno de prueba y revisar el resultado.

### 2026-12-15 — Reactivación restaura acceso del dueño (T033)

**Qué:** se registró que reactivar el negocio devolvió el acceso de su dueño.
**Dónde:** `/admin` y sesión del dueño en producción; entrada #16 de este WORKLOG.
**Por qué:** completar la comprobación de suspensión y permisos de administrador.
**Verificación:** confirmación directa del usuario tras reactivar el negocio; el dueño volvió a acceder al panel. T033 queda pendiente de revisar métricas.

### 2026-12-15 — Suspensión del negocio bloquea el acceso del dueño (T033)

**Qué:** se registró que la suspensión impide al dueño operar y muestra el estado suspendido.
**Dónde:** `/admin` y sesión del dueño en producción; entrada #16 de este WORKLOG.
**Por qué:** verificar que los permisos administrativos afectan una sesión activa.
**Verificación:** el usuario reportó “negocio suspendido, no hay datos disponibles” en la sesión del dueño después de suspender el negocio. Falta probar reactivación; T033 continúa abierta.

### 2026-12-15 — Aislamiento del dueño confirmado en T033

**Qué:** se registró que la cuenta dueña solo muestra el negocio que acaba de crear.
**Dónde:** entrada #16 de este WORKLOG; recorrido de `specs/007-platform-admin-access-ui/quickstart.md`.
**Por qué:** comprobar que el panel limita la vista del dueño a su negocio.
**Verificación:** confirmación directa del usuario durante el recorrido real. Faltan suspensión/reactivación y métricas; T033 continúa abierta.

### 2026-12-14 — Corrección de teléfono duplicado añadida al Backlog (#67)

**Qué:** se creó el pendiente #67 para reemplazar el error genérico ante conflicto de teléfono y verificar el comportamiento tras la migración multi-negocio.
**Dónde:** backlog de este WORKLOG; endpoint `POST /api/businesses/` y fase 010 T005.
**Por qué:** el recorrido T033 mostró un 500 por la restricción única actual, mientras el diseño 010 permite repetir el teléfono público entre negocios.
**Verificación:** causa confirmada en logs de Railway: `UniqueViolationError` en `businesses_phone_number_key`. No se cambió código ni producción.

### 2026-12-14 — Conflicto de teléfono durante el onboarding (T033)

**Qué:** se identificó que el alta de negocio invitado respondió 500 al intentar usar un teléfono ya asignado.
**Dónde:** backend Railway `smartbooking-ai`, producción; endpoint `POST /api/businesses/`; WORKLOG #16.
**Por qué:** continuar el recorrido manual de onboarding y registrar por qué no avanzó.
**Verificación:** el estado del servicio reporta `SUCCESS`; el log HTTP muestra `POST /api/businesses/ 500` y el log de despliegue muestra `UniqueViolationError` en `businesses_phone_number_key`. No se cambió la base ni se volvió a enviar la solicitud. T033 queda abierta.

### 2026-12-14 — Formulario de onboarding visible para dueño invitado (T033)

**Qué:** se registró que la cuenta invitada, tras aceptar, llegó al formulario de alta del negocio.
**Dónde:** entrada #16 de este WORKLOG; recorrido de `specs/007-platform-admin-access-ui/quickstart.md`.
**Por qué:** verificar que la invitación conduce al onboarding requerido antes de habilitar el panel.
**Verificación:** confirmación directa del usuario. Falta comprobar reanudación, aislamiento, permisos y métricas; T033 continúa abierta.

### 2026-12-14 — Enlace de invitación de un solo uso confirmado (T033)

**Qué:** se registró el rechazo del enlace de invitación después de su aceptación.
**Dónde:** entrada #16 de este WORKLOG; recorrido de `specs/007-platform-admin-access-ui/quickstart.md`.
**Por qué:** verificar que el enlace consumido no vuelva a permitir aceptar la invitación.
**Verificación:** al reabrir el enlace utilizado, la aplicación indicó que no era válido, según confirmación directa del usuario. T033 continúa abierta por onboarding/aislamiento, permisos y métricas.

### 2026-12-14 — Avance del recorrido de invitación (T033)

**Qué:** se registró el resultado reportado por el usuario: invitación visible como pendiente, correo recibido y aceptación completada correctamente.
**Dónde:** entrada #16 de este WORKLOG; recorrido de `specs/007-platform-admin-access-ui/quickstart.md`.
**Por qué:** conservar evidencia del recorrido real previo a cerrar la verificación de acceso y administración.
**Verificación:** confirmación directa del usuario. Quedan pendientes rechazo al reutilizar el enlace, onboarding y aislamiento, permisos/suspensión y métricas; T033 continúa abierta.

### 2026-12-14 — Preparación del recorrido T033

**Qué:** se retomó T033 y se confirmó el recorrido pendiente de invitación, aceptación, alta del dueño, permisos y métricas.
**Dónde:** `specs/007-platform-admin-access-ui/quickstart.md` y entrada de backlog #16 en este archivo.
**Por qué:** continuar los pendientes tras registrar la idea futura de entrada por WhatsApp.
**Verificación:** se revisaron el checklist y el estado de despliegue previamente registrado. La prueba real requiere la sesión autenticada del usuario y una bandeja de correo de prueba; todavía no se ejecutó ni se modificó producción. T033 permanece abierta.

### 2026-12-14 — Migración de buffer verificada en PostgreSQL local (006 T003, #66)

**Qué:** se completó T003 de la fase 006 al comprobar el valor inicial de `buffer_minutes` para un servicio existente y la aplicación del historial Alembic completo.

**Dónde:** `specs/006-service-buffer-engine/tasks.md`; verificación en PostgreSQL 16 temporal bajo `/tmp`, eliminado al terminar; estado en este WORKLOG.

**Por qué:** cerrar la única casilla pendiente de la fase 006 con evidencia de datos previos a la migración, sin inferir el resultado desde una base vacía.

**Verificación:** upgrade a `a1b2c3d4e5f6`, inserción de negocio/servicio sintéticos, upgrade a `b2c3d4e5f6a7` con `buffer_minutes=0` y constraint presente, `alembic upgrade head` a `ca1300000001` con el mismo servicio en 0. No se usó Neon, Railway ni producción.


### 2026-12-14 — Idea de autoservicio desde WhatsApp guardada (#65)

**Qué:** se documentó como propuesta diferida un menú breve de entrada por WhatsApp y un botón hacia un proceso de citas propio, comparando WhatsApp Flows con una página web y conservando avisos/recordatorios por WhatsApp.

**Dónde:** `docs/IDEA_ENTRADA_WHATSAPP_AUTOSERVICIO_2026-12-14.md` y Backlog #65 de este WORKLOG.

**Por qué:** conservar la investigación y la intención del usuario para una futura spec sin alterar la fase 010 ni activar recordatorios.

**Verificación:** lectura cruzada con `specs/010-reliable-appointments/`, `specs/007-platform-admin-access-ui/quickstart.md`, WORKLOG #3/#15 y fuentes primarias enlazadas en la nota; no se ejecutó código, migración ni despliegue.


<!-- Nuevas entradas arriba. Formato: fecha — título, luego qué/dónde/por qué/verificación -->

### 2026-11-22 — Corrección de alcance del ajuste temporal de Claude Code (#64)

**Qué:** el registro de VS Code mostró que `CLAUDE_CODE_TMPDIR` en `.claude/settings.local.json` era ignorado por ser un ajuste de proyecto. Se configuró la variable en `~/.claude/settings.json` para apuntar a `~/.claude/tmp`, carpeta propia con permisos `700`. Se quitó el valor inválido de `.claude/settings.local.json` y se revirtió la línea temporal añadida a `.gitignore`.

**Dónde:** ajustes de usuario de Claude Code (`~/.claude/settings.json`), carpeta `~/.claude/tmp`, ajustes locales de este proyecto y este WORKLOG.

**Por qué:** la extensión continuaba intentando usar `/tmp/claude-1000` porque ignoraba el ajuste del proyecto; el registro indicó explícitamente que la variable debía colocarse en los ajustes de usuario.

**Verificación:** JSON de usuario y proyecto parseados; valor de usuario presente, valor de proyecto ausente; carpeta UID 1000, modo `700`; el ejecutable 2.1.328 que usó VS Code ejecutó `claude doctor` con código 0 y sin `CLAUDE_CODE_TMPDIR` en el shell. La extensión todavía no se ha probado con una conversación nueva después de esta corrección.

### 2026-11-22 — Reparación de carpeta temporal de Claude Code

**Qué:** el sistema rechazó `chown` sobre `/tmp/claude-1000` (`Operation not permitted`). Como alternativa local al proyecto, se configuró `CLAUDE_CODE_TMPDIR` en `.claude/settings.local.json` para apuntar a `.claude/claude-tmp/`, con permisos `700`; el directorio temporal original quedó sin modificar.

**Dónde:** `.claude/settings.local.json` (ajuste local ignorado por Git), `.claude/claude-tmp/`, `.gitignore` y este WORKLOG.

**Por qué:** Claude Code rechaza la carpeta temporal si no pertenece al usuario actual.

**Verificación:** esta solución se invalidó al revisar el registro de la extensión: Claude Code ignora `CLAUDE_CODE_TMPDIR` en ajustes de proyecto. La corrección efectiva y su comprobación están en la entrada inmediatamente anterior.

### 2026-11-19 — T041: cierre de recorrido US1–US8 y puerta de despliegue (#63)

**Qué:** se corrigió un error 500 de creación/listado de citas: `AppointmentOut` intentaba validar las relaciones ORM `customer` y `service` como diccionarios antes de construir los resúmenes de respuesta. La serialización ahora valida primero las columnas escalares y añade los resúmenes JSON. Se inicializó el logger usado por la recuperación de eventos WhatsApp. Se corrigieron fixtures de integración para tener horarios explícitos válidos y para usar el contrato paginado vigente; un test de suspensión inyecta el factory local al servicio de refresh, evitando conexiones entre event loops de pruebas. Se cerró T041 y se registró la puerta previa a cualquier despliegue.

**Dónde:** `backend/api-backend/app/{api/appointments.py,services/inbound_events.py}`; pruebas `test_tenant_access_guards.py`, `test_message_ledger.py`; `specs/010-reliable-appointments/{tasks.md,quickstart.md}` y este WORKLOG.

**Por qué:** el fallo de serialización podía guardar la cita y devolver 500 al cliente, invitando a repetir la operación. Las fixtures sin horario ya no representaban un negocio con reservas habilitadas bajo T039, y expectativas anteriores no reflejaban la respuesta paginada de T038.

**Verificación:** PostgreSQL 16 descartable, perfil consolidado de diez módulos: 149 pasaron y 1 se omitió porque la prueba de migración WhatsApp requiere `TEST_MIGRATION_DATABASE_URL`; su upgrade/downgrade/re-upgrade se había verificado y registrado en T008/T039. Incluye aislamiento, dos negocios y zonas, rechazo por solapamiento y traslado, cambio de margen, horario/cierres, suspensión, estados, dirección, históricos desconocidos y repetición idempotente de eventos. `compileall` y `git diff --check` pasan. Contenedor detenido/eliminado; `pg_isready` confirmó que 55432 no responde y no quedaron sockets temporales. No se probó intercambio real con Meta ni se tocaron Neon, Railway o datos de producción; T033 de 007 requiere su propio cierre y T035 sigue diferida.

### 2026-11-19 — T040: recorrido de invitación, permisos y métricas (#62)

**Qué:** se cruzaron los criterios pendientes de T033 en la spec 007 con pruebas API, UI y E2E disponibles. Se verificó aceptación de invitación, creación/login del dueño, permisos/suspensión, métricas globales y por negocio, rangos, paginación, cobertura de costo y presentación móvil/escritorio usando exclusivamente datos sintéticos.

**Dónde:** pruebas `backend/api-backend/tests/{test_owner_invitations.py,test_platform_businesses.py,test_platform_metrics.py,test_platform_auth_flow.py}`; `frontend/src/pages/{AcceptInvitation.test.tsx,platform/AdminPages.test.tsx}`; `frontend/e2e/admin.spec.ts`; quickstart/tasks 007 y T040 en `specs/010-reliable-appointments/`.

**Por qué:** la fase 007 todavía esperaba evidencia transversal de acceso y métricas; T040 exige coordinar ese recorrido y documentar qué falta sin declarar 007 terminada.

**Verificación:** PostgreSQL 16 descartable `smartbooking_migration_test_t040`: 35 pruebas backend aprobadas; 15 pruebas frontend y 2 Playwright aprobadas. En esa fecha no se envió correo real mediante Resend ni se verificó una sesión de navegador con el enlace real; T033 se cerró después, el 2026-12-15, con el recorrido real registrado en la fase 007. El contenedor se eliminó, `pg_isready` confirmó que 55432 no responde y no quedaron sockets de prueba. Sin despliegue, Neon ni Railway.

### 2026-11-19 — T039: preparación de negocio y protección de horario (#61)

**Qué:** se añadió `GET /businesses/{id}/readiness`, que separa perfil, catálogo con preparación elegida, horario semanal, traslado requerido, número vinculado y WhatsApp comprobado. La verificación exige evento WhatsApp entrante para ese dueño/negocio/número, salida aceptada con ID de proveedor y evento posterior a la última modificación del vínculo. Dashboard lista cada estado y diferencia citas manuales de citas WhatsApp. La operación central de reserva, reprogramación y restauración ahora exige que toda duración+preparación quepa en un intervalo abierto tras aplicar cierres; cuando falla, la UI conserva el formulario y muestra el motivo del servidor.

**Dónde:** `backend/api-backend/app/{api/businesses.py,schemas/__init__.py,services/appointment_capacity.py}`; pruebas `test_business_readiness.py`, `test_appointment_booking_gate.py`; `frontend/src/{types/index.ts,services/api.ts,pages/{Dashboard.tsx,Dashboard.temporalContract.test.tsx,Appointments.tsx,Calendar.tsx}}`; `specs/010-reliable-appointments/tasks.md`.

**Por qué:** la configuración de credenciales por sí sola no demuestra que WhatsApp funcione, y una reserva manual no debe saltarse reglas que sí aplica la disponibilidad guiada. La prueba tiene que corresponder a cada negocio y al vínculo vigente del dueño.

**Verificación:** 14 pruebas backend focales sobre horario, cierres, capacidad y preparación; 10 pruebas frontend Dashboard/Configuración pasan; build Vite, `compileall` y `git diff --check` aprobados. Los casos de API no se ejecutaron contra PostgreSQL de integración en este bloque. Sin migración, Neon, Railway ni despliegue.

### 2026-11-19 — T038: paginación y consultas resumidas (#60)

**Qué:** los endpoints de negocios, clientes y citas aceptan página, límites acotados y filtros en servidor; las citas devuelven cliente/servicio resumidos en la misma consulta/página. El panel pagina las listas y usa búsquedas remotas para clientes, citas y negocios; el dashboard muestra el total real y enlaza a la lista completa cuando supera sus 50 resultados iniciales. El selector excluye suspendidos y recupera correctamente sesiones persistidas sin el contador nuevo. La agenda WhatsApp ahora permite avanzar/retroceder por páginas de 20 citas. Las métricas diarias se calculan mediante agregados SQL y no se truncan al llegar a 500 citas.

**Dónde:** `backend/api-backend/app/api/{businesses.py,customers.py,appointments.py}`, `app/services/{owner_read_models.py,owner_command_router.py}` y pruebas de listados/menú; `frontend/src/{services/api.ts,store/businessStore.ts,components/Sidebar.tsx,pages/{Appointments.tsx,Calendar.tsx,Customers.tsx,Dashboard.tsx,Dashboard.temporalContract.test.tsx}}`; `specs/010-reliable-appointments/tasks.md`.

**Por qué:** descargar colecciones completas eleva memoria/latencia y al crecer los datos el límite silencioso del menú podía ocultar citas; el cálculo previo de métricas también omitía registros después de 500.

**Verificación:** pruebas focales frontend (5) y backend de router/listado de negocios (24), build Vite, `compileall` y `git diff --check` aprobados. Los endpoints paginados de citas/clientes no tuvieron prueba DB de integración en este bloque. Ningún servicio externo fue modificado ni migrado.

### 2026-11-19 — T036: límites compartidos y protección separada (#59)

**Qué:** se eliminó el contador por IP en memoria que incluía rutas de webhook y la cuota diaria en archivo local UTC. `rate_limit_counters` soporta incrementos atómicos PostgreSQL con hash HMAC de la clave, compartidos entre instancias y con reinicio de ventana; se retiran filas sin actividad por 90 días mediante tarea del scheduler. API aplica 60 solicitudes/minuto por identidad autenticada o IP anónima, excluye OPTIONS y webhooks, y retorna 429 con `Retry-After`. Los webhooks quedan sujetos a autenticidad del proveedor, deduplicación/idempotencia y cuotas del remitente, evitando limitar la IP común del proveedor. La cuota de conversación mantiene los valores 40 total/12 IA, diferenciando dueño, negocio, canal y remitente, y reinicia al día local del negocio. IA desactivada no consume cuota IA; el handler conserva la regla ya establecida de completar flujos no-idle aun cuando superen el cupo. Los límites de reenvío de verificación e intentos de invitación también usan el contador compartido.

**Dónde:** `backend/api-backend/app/{models.py,config.py,services/shared_usage_limits.py,services/rate_limit_async.py,services/telegram_inbound.py}`, `main.py`, migración `ca1300000001_shared_rate_limit_counters.py`; pruebas de cuotas, middleware, webhooks, AI y menú. `backend/api-backend/.env.example`; `specs/010-reliable-appointments/plan.md` y `tasks.md`.

**Por qué:** los archivos y contadores en memoria divergen entre workers/reinicios; UTC cambia el día percibido en otras sedes; un único límite IP puede mezclar usuarios de webhooks del mismo proveedor y convertir un 429 en pérdida/reintento de evento.

**Verificación:** 56 pruebas focales pasan; `compileall` pasa y `alembic heads` muestra `ca1300000001` como única cabeza. PostgreSQL 16 local descartable: historial upgrade→downgrade→upgrade completo; 24 incrementos concurrentes API y 24 de conversación produjeron conteos únicos 1–24 en ambos casos. Se eliminó el contenedor temporal. Sin Neon, Railway, migración externa ni deploy.

### 2026-11-19 — T043: cambio de dirección con revisión de citas (#58)

**Qué:** al cambiar dirección con citas futuras activas, el API devuelve una revisión requerida con cita, fecha, servicio snapshot y procedencia de ubicación. El dueño elige individualmente conservar el lugar ya comunicado o aplicar la nueva dirección; para `legacy_unknown` puede mantener explícitamente la ubicación como no comprobada o adoptar la nueva. El endpoint valida que las decisiones cubran exactamente las citas todavía activas. Bloquea la fila del dueño usada por reserva, refresca negocio y bloquea filas de cita para evitar aplicar una vista obsoleta; el perfil y snapshots elegidos se guardan en el mismo commit. El panel no vuelve a enviar hasta que todas tengan decisión y advierte contacto manual si cambió el lugar. No se envían mensajes automáticamente: el canal/tipo de aviso sigue sujeto a T039.

**Dónde:** `backend/api-backend/app/{api/businesses.py,schemas/__init__.py}` y `tests/test_business_whatsapp_fields.py`; `frontend/src/{pages/BusinessSettings.tsx,pages/BusinessSettings.test.tsx,store/businessStore.ts,services/api.ts}`; `specs/010-reliable-appointments/{plan.md,tasks.md}` y este WORKLOG.

**Por qué:** una edición de perfil no debe reescribir silenciosamente el lugar acordado, y las citas heredadas no deben recibir una dirección inventada. Si se cambia el lugar de una cita, el cliente necesita contacto; no se afirma ni intenta un envío sin la puerta T039.

**Verificación:** las 8 pruebas `test_business_whatsapp_fields.py` y 9 pruebas `BusinessSettings.test.tsx` pasan; build Vite, `compileall` y `git diff --check` aprobados. Sin migración ni cambios en Neon, Railway o producción.

### 2026-11-19 — T034: ubicación de cita y resultado honesto de avisos (#57)

**Qué:** las pantallas previas y finales de reserva muestran negocio y dirección; la confirmación final usa `location_address_snapshot` persistido y recupera ese valor para reintentos idempotentes heredados que solo guardaron el ID. Consultas de citas ahora incluyen nombre de negocio y dirección snapshot. Los flujos guiados de cancelar/reagendar muestran ese lugar también en la cita original y en su resultado; dirección ausente se identifica sin inventarla. La salida escapa nombre/dirección para no romper el formato HTML. Cuando el dueño cambia, cancela o restaura desde panel o Telegram, recibe instrucción explícita de contacto manual: hoy no existe estado persistido de canal probado ni ruta de salida para esos avisos, por lo que no se afirma que el cliente fue notificado ni se intenta enviar.

**Dónde:** `backend/api-backend/app/{handlers/booking_handler.py,handlers/cancel_handler.py,handlers/modify_handler.py,services/db_service.py,services/guided_menu_router.py,services/owner_command_router.py,utils/appointment_messages.py}`; pruebas booking/cancelación/callbacks/acciones de dueño y `test_appointment_messages.py`; `frontend/src/pages/{Appointments.tsx,Calendar.tsx}`; `specs/010-reliable-appointments/{spec.md,plan.md,tasks.md}` y este WORKLOG.

**Por qué:** con varios negocios, mostrar solo una hora/servicio no identifica el lugar; leer la dirección actual podría cambiar lo comunicado originalmente. El usuario aprobó intentar avisos y mostrar el resultado, pero la investigación del repositorio no encontró prueba de WhatsApp persistida ni plantilla de cambio aprobada/configurada. Meta limita mensajes no-template a una ventana de servicio abierta por el usuario y contempla plantillas para alcanzar usuarios fuera de ella ([regla de ventana](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing/non-template-messages/), [mensajes Utility](https://developers.facebook.com/documentation/business-messaging/whatsapp/direct-send/send-utility-and-authentication-messages/)). El código solo referencia una plantilla de recordatorio, que no se reutiliza para comunicar cambios.

**Verificación:** 19 pruebas focales únicas de ubicación, confirmación, cancelación/reagenda, acciones del dueño y callbacks pasan; build Vite, `compileall` y diff-check pasan. Se inspeccionaron los mensajes de salida desde `booking_handler`, `guided_menu_router`, `cancel_handler`, `modify_handler`, y los avisos del panel/menú. Sin cambios de proveedor, Neon, Railway ni producción. El envío automático condicionado a evidencia del canal y plantilla aprobada queda pendiente de T039.

### 2026-11-19 — T032: estados de cita cerrados, corrección y auditoría (#56)

**Qué:** se centralizaron las transiciones en `appointment_capacity.update_appointment`. Solo se admiten pendiente, confirmada, cancelada y completada; una restricción PostgreSQL cierra los valores. La migración convierte etiquetas históricas conocidas y aborta ante nulos/desconocidos para evitar inferir su significado. Completar exige que haya terminado el intervalo entero, incluida preparación. Corregir cancelación/finalización a un estado activo vuelve a validar capacidad dentro de la transacción; un conflicto revierte estado y ocupación. Cada cambio efectivo inserta `AppointmentStatusEvent` con estados anterior/nuevo, negocio, dueño, origen y fecha. La finalización desde Telegram usa ahora la operación común. La lista y el calendario permiten restaurar citas futuras canceladas/completadas como pendientes con confirmación. Estados desconocidos ya no se presentan como pendientes.

**Dónde:** `backend/api-backend/app/services/appointment_capacity.py`, `app/services/db_service.py`, `app/services/owner_mutations.py`, `app/api/schedules.py`, `app/models.py`, migración `ca1200000001_appointment_status_events.py`, pruebas `test_appointment_status_policy.py` y `test_tenant_access_guards.py`; `frontend/src/{pages/Appointments.tsx,pages/Calendar.tsx,services/api.ts,types/index.ts}`; `specs/010-reliable-appointments/{plan.md,data-model.md,tasks.md}` y este WORKLOG.

**Por qué:** el PATCH aceptaba cambios de estado sin matriz, el menú de Telegram escribía “completada” directamente sin impedir futuras y no existía corrección auditable ni una etiqueta segura para estados desconocidos.

**Verificación:** pruebas de política, acciones del dueño y ventana de reserva: 81 pasan; integración PostgreSQL 16 desechable verifica rechazo de estado desconocido y finalización prematura, cancelación, restauración, doble reserva y dos eventos auditables (1/1). Migración `ca1200000001` completa downgrade→upgrade; build Vite aprobado. La suite tenant completa no es verde: su primer caso falla al usar `db_service` global contra hostname no resuelto, limitación preexistente registrada en #40; la prueba T032 usa la factory de test y sí pasa. Sin modificaciones a Neon, Railway ni producción.

### 2026-11-19 — T031: identidad y unión guiada de fichas de cliente (#55)

**Qué:** el backend normaliza teléfonos quitando separadores pero no infiere prefijo de país, preserva IDs `tg:` y compara solo dentro del negocio. Al crear, cambiar o reactivar un teléfono, un bloqueo de fila del negocio serializa la comprobación y evita nuevas coincidencias paralelas. La API responde 409 con las fichas coincidentes para revisión. El panel muestra grupos duplicados, obliga a seleccionar la ficha principal y confirmar; el nombre principal se edita explícitamente, todas las citas y entradas de lista de espera se trasladan dentro de una transacción, las fichas secundarias se archivan y se guarda el evento con dueño, snapshots y referencias movidas. En WhatsApp/Telegram, registros ambiguos no se hidratan ni se eligen por orden; el cliente recibe una indicación para contactar el negocio.

**Dónde:** `backend/api-backend/app/{api/customers.py,models.py,schemas/__init__.py,services/db_service.py,services/conversation_manager.py,services/telegram_inbound.py,core/orchestrator.py,utils/channel_phone.py}`, migración `ca1100000001_customer_merge_events.py`, pruebas de identidad/reserva/tenant; `frontend/src/{pages/Customers.tsx,pages/Customers.test.tsx,services/api.ts,utils/channelPhone.ts}`; `specs/010-reliable-appointments/{spec.md,plan.md,data-model.md,tasks.md}` y este WORKLOG.

**Por qué:** los flujos anteriores comparaban cadenas de teléfono con formato exacto y podían escoger silenciosamente el primer registro, crear un duplicado o perder referencias al intentar unificar.

**Verificación:** 15 pruebas backend unitarias focales; integración PostgreSQL 16 descartable comprueba rechazo de teléfono duplicado, reubicación de cita/lista de espera, archivo de fuente y registro de auditoría (1/1). `ca1100000001` completó downgrade→upgrade; frontend Customers 1/1, build Vite, `compileall`, `alembic heads` y `git diff --check` pasan. La prueba integrada se ejecutó solo contra base local aislada; no se modificó Neon, Railway ni producción. Se confirmó que `809…` y `+1 809…` son claves distintas cuando el prefijo no se indica, para no inferir país.

### 2026-11-19 — T030: distinguir horario no configurado y cierre (#54)

**Qué:** se eliminó el horario implícito 09:00–18:00 al consultar disponibilidad. La ausencia de regla para el día seleccionado devuelve `schedule_not_configured`; un día con regla cerrada o excepción de cierre devuelve `business_closed`. Una excepción explícita de apertura puede seguir generando disponibilidad incluso si no existe regla semanal para ese día. En la pantalla Horarios, los días ausentes se muestran como “Sin configurar”, empiezan cerrados y exigen introducir apertura/cierre antes de guardarlos como abiertos. Al completar el perfil inicial o crear un negocio se navega a Horarios con una indicación para configurar días de atención. El bot guía al cliente a contactar directamente si ese día no tiene horario.

**Dónde:** `backend/api-backend/app/services/db_service.py`, `app/handlers/booking_handler.py`, `tests/test_booking_screens.py`; `frontend/src/pages/Schedule.tsx`, `Schedule.test.tsx`, `BusinessOnboarding.tsx`; `specs/010-reliable-appointments/{spec.md,tasks.md}` y este WORKLOG.

**Por qué:** backend y panel asumían un horario que el dueño nunca había configurado y el alta no lo llevaba al paso donde definir su disponibilidad.

**Verificación:** frontend Schedule 3/3; build Vite pasa; `python -m compileall -q app tests` y `git diff --check` pasan. Backend focal de reserva/calendario: 23/23 pasa. Sin cambios en base de datos, Neon, Railway ni producción. Riesgo anotado para T039: creación manual desde panel/API aún requiere demostrar que respeta horario/cierres, aunque el endpoint de disponibilidad no ofrece cupos sin horario.

### 2026-11-19 — T029: servicio previo a horas y recuperación de cupos (#53)

**Qué:** el handler ya no elige el primer servicio si una solicitud heredada llega con fecha pero sin servicio; conserva la fecha y muestra primero las opciones del catálogo. Si una fecha o franja se agota, ofrece días disponibles y, si los próximos 14 días no tienen alternativas, abre el calendario mensual desde el mes pertinente. Al confirmar, consulta disponibilidad de nuevo; si quedan otras horas, las ofrece sin mantener la selección anterior; si no, devuelve a fechas. Si la creación transaccional detecta el conflicto entre consultas, vuelve a cargar opciones; no presenta una grilla vacía ni confirma la cita. Los errores de configuración se comunican como tales, sin llamarlos falta de disponibilidad.

**Dónde:** `backend/api-backend/app/handlers/booking_handler.py`, `app/handlers/booking_calendar_handler.py`, `app/services/guided_menu_router.py`, `tests/test_booking_screens.py`, `tests/test_booking_confirmation_flow.py`, `specs/010-reliable-appointments/{spec.md,tasks.md}` y este WORKLOG.

**Por qué:** el MVP guiado debe elegir servicio antes de medir duración/preparación y mostrar huecos; tras perder una franja, el paso debe seguir siendo navegable aunque NLU/texto libre esté desactivado. La validación previa ayuda al usuario y la mutación transaccional conserva la protección ante concurrencia.

**Verificación:** 27 pruebas focales de pantallas, calendario, disponibilidad agotada, revalidación y conflicto pasan. `compileall` y `git diff --check` pasan. La suite completa de `test_booking_confirmation_flow.py` conserva casos históricos que consultan servicios externos/BD sin mocks y excedió el timeout; los casos T029 se ejecutaron con dobles explícitos. Sin migración ni despliegue.

### 2026-11-19 — T028: flujo guiado sin interpretación de texto libre (#52)

**Qué:** se eliminaron del flujo de cliente en WhatsApp y Telegram las llamadas de fallback al orquestador/NLU. Solicitudes escritas como “quiero cita mañana a las 10”, consultas de servicios/horarios escritas en texto y entradas no reconocidas regresan al menú guiado; dentro de un flujo abierto, el mensaje indica que se elija una opción ya mostrada y conserva el estado. El menú y la bienvenida ya no prometen lenguaje natural aunque `AI_ENABLED=true`. Las cuotas siguen limitando la apertura de flujos nuevos, pero no cortan una conversación cuyo estado ya está activo.

**Dónde:** `backend/api-backend/app/services/guided_menu_router.py`, `app/services/telegram_inbound.py`, `app/utils/{telegram_ui.py,conversation_routing.py}`, `main.py`, pruebas de router, switch de IA y webhook, `specs/010-reliable-appointments/{spec.md,tasks.md}` y este WORKLOG.

**Por qué:** D11 y US5 acordaron que esta etapa opera con menús guiados; inferir fecha/hora de texto libre podía reservar una hora que el cliente no eligió mediante el flujo verificable, y las cuotas no deben dejar una reserva a medias.

**Verificación:** 71 pruebas focales aprobadas para router, welcome/menu, cuotas y webhook; `compileall` y `git diff --check` pasan. No se modificó ni desplegó infraestructura. Una suite adicional de callbacks llegó a una prueba que depende de servicio externo/local y excedió 20 segundos; se verificaron por separado las 71 pruebas focales pertinentes.

### 2026-11-19 — T027: suspensión, recuperación y medición de eventos (#51)

**Qué:** se excluyen las citas de negocios suspendidos de la consulta de recordatorios, evitando mensajes programados después de suspender una sede. Se añadió `GET /internal/jobs/channel-events/summary`, protegido por el mismo token interno, que devuelve agregados `processing`, `stale_processing`, `retryable`, `delivery_unknown`, `completed` y `total`; no consulta datos del remitente ni contenido del evento. Los eventos que fallan dejan log estructurado de estado recuperable y no se convierten en éxito. La conversación de WhatsApp conserva la respuesta explícita cuando no hay sedes activas, invalida selección suspendida y ofrece seleccionar una activa. La entrega desconocida continúa sin reenvío automático.

**Dónde:** `backend/api-backend/app/services/background_tasks.py`, `app/services/inbound_events.py`, `app/api/internal_jobs.py`, `tests/test_reminders.py`, `tests/test_inbound_event_metrics.py`, `tests/test_webhook_endpoints_ci.py`, `specs/010-reliable-appointments/{spec.md,tasks.md}` y este WORKLOG.

**Por qué:** cumplir US4 con suspensión efectiva también en trabajos de salida, reintentos que no afirmen éxito prematuro y visibilidad operativa de acumulaciones recuperables o entregas que requieren conciliación. Se usan estados persistidos ya introducidos en T026; no se creó otra cola ni se reenvían mensajes ambiguos.

**Verificación:** 58 pruebas focales aprobadas; 20 pruebas con dependencia de PostgreSQL se omitieron porque `TEST_DATABASE_URL` no está configurada y Docker no permitió conexión a su socket. `compileall` y `git diff --check` pasan. No hubo cambios de esquema, migración externa ni despliegue.

### 2026-11-19 — T026: eventos recuperables y envío trazable (#50)

**Qué:** la nueva tabla `inbound_channel_events` reclama cada mensaje de Meta por ID global antes de elegir negocio. Guarda dueño, número del canal, hash del remitente, negocio seleccionado, contexto inicial, estado, lease, resultado de mutación y respuesta preparada. Un duplicado en curso recibe 503 y puede reintentarse; un fallo previo a la mutación vuelve a procesarse. Crear, reprogramar y cancelar cita guardan el resultado del evento en la misma transacción de la cita, de modo que una respuesta perdida después del commit no repite la operación. El envío tiene intención persistida y estados `prepared/sending/sent/unknown`; una falla cuando Meta pudo aceptar el mensaje deja `delivery_unknown` y no provoca reenvío ciego. El webhook devuelve 503 para fallos recuperables y conserva la respuesta ya confirmada al recibir duplicados. Se limitó a una respuesta saliente por evento de selección; la confirmación completa de negocio/dirección permanece en T034.

**Dónde:** `backend/api-backend/app/models.py`, `app/services/inbound_events.py`, `app/services/db_service.py`, `main.py`, migración `alembic/versions/ca1000000001_recoverable_channel_events.py`, `tests/test_message_ledger.py`, `tests/test_webhook_endpoints_ci.py`, `specs/010-reliable-appointments/{tasks.md,data-model.md}` y este WORKLOG.

**Por qué:** la guarda anterior marcaba consumido un evento antes de acabar la reserva y no cubría la selección de negocio. La transacción SQL no puede confirmar a la vez el envío externo a Meta; por ello la aceptación sin respuesta local debe conservarse como incierta y exigir conciliación, no producir un segundo envío afirmado como seguro.

**Verificación:** 61 pruebas focales de ledger, webhook e idempotencia pasan, incluidas duplicación previa a selección, reintento tras fallo, recuperación de resultado de reserva/cambio/cancelación y entrega de Meta incierta. Alembic `ca1000000001` pasó upgrade/downgrade/upgrade en PostgreSQL 16 local descartable; `alembic heads` muestra `ca1000000001`. `compileall` y `git diff --check` pasan. Quedan para T027 los avisos y métricas de eventos atascados/desconocidos y el filtro de recordatorios suspendidos; no se desplegó ni se migró Neon/producción.

### 2026-11-19 — T025: caracterizar duplicados y pérdida de respuesta del proveedor (#49)

**Qué:** se añadieron pruebas focales para (1) comprobar que el duplicado de un mensaje que solicita elegir negocio actualmente dispara dos menús porque el evento se filtra antes de la guarda idempotente, (2) comprobar que una falla transitoria previa a la mutación consume el evento y el reintento no vuelve a ejecutar el flujo, y (3) reproducir el caso en que Meta acepta un envío pero la respuesta local se pierde: no existe ID para registrar el envío, por lo que el resultado local queda desconocido. Los dos primeros contratos deseados permanecen como `xfail(strict=True)` y son responsabilidad de T026.

**Dónde:** `backend/api-backend/tests/test_webhook_endpoints_ci.py`, `specs/010-reliable-appointments/tasks.md` y este WORKLOG.

**Por qué:** los reintentos actuales pueden omitir una acción de negocio fallida, repetir una respuesta previa a seleccionar tenant o dejar indeterminado si el proveedor entregó el mensaje. T026 debe conservar estados recuperables sin duplicar efectos.

**Verificación:** pruebas webhook focales: 2 aprobadas (selección inválida en conversación activa y aceptación Meta/respuesta perdida) + 2 `xfail(strict=True)` reproducen brechas de idempotencia; la prueba del recordatorio de negocio suspendido sigue `xfail(strict=True)` para T027. No se cambiaron comportamiento runtime, Neon, Railway ni producción.

### 2026-11-19 — T024: caracterizar suspensión de negocio (#48)

**Qué:** se cubrió que una selección antigua de WhatsApp para un negocio suspendido se invalida y obliga a seleccionar un negocio activo antes de leer datos tenant; las pruebas existentes de API verifican que mutaciones y operaciones del negocio suspendido se deniegan. Se añadió una prueba estricta para recordatorios: expone que la consulta de salida todavía puede incluir negocios suspendidos. Esa corrección queda para T027.

**Dónde:** `backend/api-backend/tests/test_webhook_endpoints_ci.py`, `tests/test_tenant_access_guards.py`, `tests/test_reminders.py` y `specs/010-reliable-appointments/tasks.md`.

**Por qué:** suspender un negocio debe cerrar el acceso tanto al iniciar como al continuar una conversación y no debe producir nuevos avisos de salida.

**Verificación:** prueba webhook para selección obsoleta pasa; pruebas de suspensión REST están cubiertas por el test de integración de PostgreSQL de T024, no repetido en esta ejecución porque `TEST_DATABASE_URL` no está configurada. La regresión de consulta de recordatorios queda reproducida como `xfail(strict=True)`. Sin servicios externos.

### 2026-11-19 — T023: incremento por negocio y margen elegido para cada servicio (#47)

**Qué:** cada negocio parte con incremento de inicio de 15 minutos editable; este valor solo determina horas ofrecidas y no modifica cron de recordatorios. El formulario de servicios exige elegir duración de preparación, permitiendo 0 explícito. Una nueva marca `buffer_configured` deja los servicios heredados pendientes, sin inferir que el valor histórico 0 fuera elegido. Panel y WhatsApp excluyen pendientes; API de disponibilidad y reserva también rechaza un servicio sin configuración. Al confirmar un margen existente, incluido 0, queda habilitado para nuevas reservas. La duración/preparación de cada cita existente se conserva en su snapshot. Se alineó la spec 006: con 30 minutos de servicio y 10 de preparación, el intervalo se libera a 09:40; el incremento 15 ofrece la siguiente hora 09:45, y el incremento 10 puede ofrecer 09:40.

**Dónde:** `backend/api-backend/app/models.py`, schemas/API services/business/availability, `app/services/db_service.py`, `app/services/appointment_capacity.py`, migración `ca0900000001_booking_increment_and_buffer_choice.py`, `tests/test_service_buffer.py`, `test_schedule_logic.py`, `test_tenant_access_guards.py`; UI `frontend/src/pages/BusinessSettings.tsx`, `Services.tsx`, `Appointments.tsx`, `Calendar.tsx`, servicios y tipos; `specs/006-service-buffer-engine/{spec.md,tasks.md}`, `specs/010-reliable-appointments/{tasks.md,data-model.md}` y WORKLOG.

**Por qué:** la grilla de 15 minutos y el buffer resolvían reglas distintas: el intervalo puede quedar libre a 09:40 y la grilla aún ofrecer 09:45. Servicios actuales con 0 no demuestran que el dueño hubiera elegido ese margen; ofrecerlos sin revisión permitiría reservas con preparación mal calculada.

**Verificación:** pruebas backend del motor y elección del buffer 18/18; cuatro integraciones de incremento, servicio pendiente/configurado y disponibilidad pasan en PostgreSQL 16 descartable; UI BusinessSettings/Schedule 9 pruebas, `compileall`, build frontend y `git diff --check` pasan. Sin cambios en Railway, Neon, producción ni cron.

### 2026-11-19 — T022: cierres con decisión por cita (#46)

**Qué:** al crear un cierre por fecha o franja, el backend calcula citas activas futuras que se cruzan con el intervalo, incluyendo citas iniciadas antes del cierre; una cita heredada con duración sin confirmar ocupa como afectación el día local completo sin consultar duración mutable del catálogo. Si hay impactos, devuelve HTTP 409 con la vista previa y no persiste el cierre. El dueño debe decidir por cada cita: conservarla junto al cierre, cancelarla o reprogramarla. Cancelar/reprogramar requiere confirmar contacto manual con el cliente. La reprogramación valida que el nuevo inicio siga disponible y registra la ocupación nueva antes de crear el cierre. Se persisten las decisiones junto a la excepción. La UI muestra cada cita y su incertidumbre, pide acción y contacto manual, y exige nueva fecha/hora para reprogramar. Cambios/cancelaciones se presentan como manuales porque no existe todavía evidencia de WhatsApp probado por negocio.

**Dónde:** `backend/api-backend/app/services/schedule_overlap.py`, `app/api/schedules.py`, `app/models.py`, `app/schemas/__init__.py`, migración `ca0800000001_schedule_exception_resolutions.py`, `tests/test_tenant_access_guards.py`, `frontend/src/pages/Schedule.tsx`, `Schedule.test.tsx`, `services/api.ts`, `types/index.ts`, `specs/010-reliable-appointments/tasks.md` y este WORKLOG.

**Por qué:** un cierre total o parcial no puede borrar ni dejar sin revisar citas existentes; una validación por hora de inicio omitía reservas que empezaban antes de la franja y terminaban dentro.

**Verificación:** PostgreSQL 16 descartable: 3 integraciones pasan (solapamiento parcial, elección de conservar, cancelación con contacto y reprogramación con hora/capacidad comprobadas); UI Schedule 2/2 pasa. Verificación de snapshots T021 6/6 previa. No se desplegó ni migró Neon/producción. `git diff --check` y build completo se repiten al cerrar el bloque.

### 2026-11-19 — T019 y T021: términos inmutables y revisión operativa de legado (#44, #45)

**Qué:** T019 caracteriza el comportamiento previo: archivar clientes/servicios conserva citas futuras e históricas; editar nombre, duración, preparación y precio altera el catálogo relacionado, pero no deja una copia de lo que se acordó. El intervalo de ocupación que ya existe permanece con sus límites anteriores. T021 añade snapshots por cita de nombre, duración, preparación, precio y dirección, con procedencia; nuevas reservas —panel y flujo WhatsApp comparten la operación— registran los términos y dirección vigentes. Las citas previas no copian valores del catálogo: quedan con `legacy_unknown` y sin valores de acuerdo inventados. Una cita futura activa con intervalo no confirmado bloquea ofertas del día local afectado en cualquier negocio del dueño, con margen de traslado. El dueño confirma duración y preparación desde la lista de citas; la operación actualiza ocupación y despeja el bloqueo solo si no hay conflictos, conservando términos y dirección históricos como no comprobados. Las métricas monetarias usan el precio snapshot y excluyen históricos sin precio comprobado.

**Dónde:** `backend/api-backend/app/models.py`, `app/services/appointment_capacity.py`, `app/services/db_service.py`, `app/api/appointments.py`, `app/api/dashboard.py`, `app/services/owner_read_models.py`, schema/API/UI `frontend/src/services/api.ts`, `frontend/src/types/index.ts`, `frontend/src/pages/Appointments.tsx`, `frontend/src/pages/Dashboard.tsx`; migración `ca0700000001_appointment_terms_snapshots.py`; pruebas en `tests/test_tenant_access_guards.py`; `specs/010-reliable-appointments/{data-model.md,tasks.md}` y este WORKLOG.

**Por qué:** T002 no encontró evidencia individual que pruebe los términos o la dirección originalmente comunicados. Mostrar el catálogo actual como acuerdo histórico, o aceptar otra reserva en un día con una cita futura de duración desconocida, podía producir información engañosa y doble reserva.

**Verificación:** PostgreSQL 16 descartable: 6 pruebas focales aprobaron, incluidas archivo de citas, edición del catálogo, persistencia de snapshot en reserva nueva, bloqueo por día local, revisión del intervalo y liberación de horas fuera de conflicto. En el conjunto `test_tenant_access_guards.py`: 25 pasaron y 6 fallaron por fallas ambientales ya conocidas (rutas de prueba que abren `AsyncSessionLocal` global hacia host `postgres`, y límites de login compartidos entre tests); no se reportaron errores en los casos de T019/T021. `compileall`, Vite build y `git diff --check` pasan. No se cambió Neon, Railway ni producción; ninguna migración externa se ejecutó.

### 2026-11-19 — T018: horarios semanales entre sedes (#43)

**Qué:** al guardar un horario, el backend compara las ventanas semanales efectivas de los demás negocios activos del dueño, convirtiendo cada hora con la zona IANA de su sede; considera el horario predeterminado heredado 09:00–18:00 entre semana cuando no hay regla guardada. También identifica citas futuras de esa sede que quedarían fuera del horario nuevo. La primera solicitud no guarda y devuelve horarios/citas afectados. El panel deja corregir o enviar una confirmación expresa; confirmar conserva las citas tal como estaban y solo actualiza la regla. La serialización por dueño ordena estas ediciones con las reservas.

**Dónde:** `backend/api-backend/app/services/schedule_overlap.py`, `app/api/schedules.py`, `app/schemas/__init__.py`, comentario de modelo `ScheduleRule`, `backend/api-backend/tests/test_tenant_access_guards.py`, `frontend/src/pages/Schedule.tsx`, `frontend/src/pages/Schedule.test.tsx`, `frontend/src/services/api.ts`, `specs/010-reliable-appointments/tasks.md` y este WORKLOG.

**Por qué:** un mismo dueño puede trabajar en sedes distintas y el horario de una sede puede coincidir en instantes reales con el de otra. Cambiar un horario también puede dejar citas futuras fuera de la ventana visible; ni los choques entre horarios ni las citas existentes deben ocultarse ni alterarse automáticamente.

**Verificación:** PostgreSQL 16 descartable: una integración con Nueva York y Santo Domingo encuentra el solapamiento, devuelve la cita de las 08:00 local afectada, no persiste antes de confirmar, persiste después de confirmar y aun así rechaza una reserva simultánea en ambas sedes. Otra ejecución combinada de capacidad/traslado/horarios pasó 3/3. La prueba de UI confirma vista de impactos y segundo envío explícito; Vite build y `compileall` pasan. No hubo migración, cambios en Neon, Railway ni producción. T019 [Luna] es la siguiente.

### 2026-11-19 — T015: panel y WhatsApp comparten capacidad (#40)

**Qué:** se conectó creación, reprogramación y cancelación del flujo WhatsApp a la operación transaccional de T014. La consulta de disponibilidad resta las citas activas de todos los negocios del mismo dueño, incluidos intervalos de preparación y estados históricos conocidos. Cuando una confirmación o reprogramación pierde la carrera, el bot conserva la conversación y ofrece horarios recalculados. Hasta T017, una guarda temporal evita mostrar o aceptar nuevas reservas en los negocios posteriores al primero activo; el panel responde 409 con el motivo en disponibilidad y al intentar crear. La reserva y gestión del primer negocio siguen disponibles.

**Dónde:** `backend/api-backend/app/services/db_service.py`, `app/services/appointment_capacity.py`, `app/api/appointments.py`, `app/handlers/booking_handler.py`, `app/handlers/modify_handler.py`, `tests/test_cancel_and_modify_screens.py`, `specs/010-reliable-appointments/tasks.md` y este WORKLOG.

**Por qué:** el panel ya usaba T014, pero el bot escribía directamente en `appointments`, ignorando conflictos globales. Al reprogramar, el bot tampoco recuperaba opciones tras una carrera. Además, una segunda sede no debe aceptar reservas hasta que T017 incorpore el margen de traslado.

**Verificación:** 11 pruebas focales pasan (guarda del segundo negocio, conflicto al crear, reprogramación correcta y conflicto con alternativas, y contratos temporales); `compileall` pasa. La suite amplia de reservas no pudo completarse: el entorno intenta conectar al host `postgres`, que no resuelve aquí. `git diff --check` pasa. No se tocaron Neon, Railway ni producción. T016 [Luna] es la siguiente tarea.

### 2026-11-19 — T017: margen de traslado por dueño (#42)

**Qué:** se añadió un margen único opcional en el dueño y una sección de Configuración compartida por sus negocios. Las sedes posteriores a la primera no ofrecen ni aceptan reservas sin elegirlo, incluso si se elige cero. Disponibilidad amplía los intervalos de otras sedes por el margen en ambos sentidos; la operación transaccional aplica la misma regla al crear y mover. Al aumentar el margen, una comprobación bajo bloqueo del dueño busca citas futuras incompatibles; responde con pares de citas afectados en las zonas locales y conserva el valor anterior. La disponibilidad del panel usa la misma sesión inyectada que la solicitud para mantener aislamiento y permitir prueba de tenant.

**Dónde:** `backend/api-backend/app/models.py`, `app/services/appointment_capacity.py`, `app/services/db_service.py`, `app/api/appointments.py`, `app/api/businesses.py`, `app/schemas/__init__.py`, migración `ca0600000001_owner_travel_margin.py`, `frontend/src/pages/BusinessSettings.tsx`, `frontend/src/services/api.ts`, pruebas de capacidad y panel, spec 010 y este WORKLOG.

**Por qué:** una persona que atiende en varias sedes no puede aceptar citas solapadas ni transiciones sin tiempo para llegar. Cambiar el margen debe mostrar el impacto y no dejar citas incompatibles activas sin decisión.

**Verificación:** con PostgreSQL 16 descartable, la prueba de API crea citas en dos negocios, rechaza y enumera un aumento incompatible, confirma que se conserva el valor anterior, acepta el límite exacto, comprueba horas bloqueadas antes y después de cada sede y valida ambos sentidos. Once pruebas de integración seleccionadas para capacidad, carrera, cancelación, exclusión y traslado pasan. Migración `ca0600000001` downgrade → upgrade pasa. 24 pruebas focales backend, 6 pruebas de Configuración, build Vite, `compileall` y cabeza única Alembic pasan. Una ejecución amplia de guards tuvo 24 aprobadas y 2 fallos ajenos a T017 causados por funciones que usan el `AsyncSessionLocal` configurado a host `postgres`; sus pruebas de capacidad seleccionadas pasan. El contenedor y el socket temporales se retiraron; no se modificó Neon, Railway ni producción. T018 [Luna] es la siguiente tarea.

### 2026-11-19 — T016: reglas de anticipación por negocio (#41)

**Qué:** se añadieron límites opcionales de antelación mínima (horas configurables y persistidas en minutos) y máxima (días) por negocio, vacíos por defecto. La misma ventana se aplica al listar disponibilidad y al crear/reprogramar mediante la operación transaccional. El menú guiado permite avanzar y retroceder por tramos de tres meses sin fijar un horizonte arbitrario, incluso cuando un tramo no presenta horas disponibles. El panel permite borrar ambos valores para volver a no imponer esos límites adicionales.

**Dónde:** `backend/api-backend/app/models.py`, `app/schemas/__init__.py`, `app/api/businesses.py`, `app/services/appointment_capacity.py`, `app/services/db_service.py`, migración `ca0500000001_business_booking_window.py`, `frontend/src/pages/BusinessSettings.tsx`, `frontend/src/services/api.ts`, `frontend/src/types/index.ts`, `backend/api-backend/app/handlers/booking_calendar_handler.py`, `app/services/guided_menu_router.py`, pruebas relacionadas, spec 010 y este WORKLOG.

**Por qué:** la política acordada permite reservar con solo horario/capacidad como límites iniciales y deja al dueño ajustar antelación por negocio; el menú previo solo mostraba tres meses y podía cerrar la búsqueda sin navegación posterior.

**Verificación:** 18 pruebas focales backend pasan para límites por defecto/configurados, gates y navegación; 4 pruebas de BusinessSettings pasan; build Vite pasa. Compilación Python y Alembic reportan una cabeza única `ca0500000001`. En una suite mixta, 57 pruebas pasaron y 2 pruebas de callbacks fallaron por resolver el host `postgres`, no disponible en este entorno. La suite de reservas completa y upgrade de migración requieren un PostgreSQL local; la migración no se aplicó a Neon ni producción. T017 [Luna] sigue.

### 2026-11-19 — T014: capacidad global y operación transaccional (#39)

**Qué:** se creó una operación común que bloquea la fila del dueño antes de comprobar intervalos activos de todos sus negocios y de crear, mover o cancelar. Las rutas REST usan esa operación, validan que cliente y servicio pertenezcan al negocio y devuelven conflicto recuperable sin datos de otras citas. La nueva tabla `appointment_occupancies` guarda intervalos activos con restricción GiST de exclusión por dueño; cancelar elimina la ocupación y conserva la cita. La migración retira la antigua unicidad servicio/fecha, que impedía re-reservar tras cancelar. La consulta reconoce estados activos heredados escritos como texto. No se rellenaron ocupaciones históricas sin evidencia individual; T021 y el inventario previo al despliegue siguen pendientes. T015 debe conectar el bot a esta operación.

**Dónde:** `backend/api-backend/app/services/appointment_capacity.py`, `app/api/appointments.py`, `app/models.py`, `alembic/versions/ca0400000001_owner_appointment_occupancy.py`, `tests/test_tenant_access_guards.py`, `specs/010-reliable-appointments/tasks.md` y este WORKLOG.

**Por qué:** la API confirmaba citas solapadas de un mismo dueño, incluso en carreras y entre negocios, aceptaba referencias de cliente/servicio ajenas y retenía una restricción que bloqueaba la re-reserva después de cancelar.

**Verificación:** tres pruebas nuevas fallaron antes del cambio por 201/200 donde se exigían 409/404; otra reprodujo que un estado heredado `confirmed` no ocupaba agenda. Tras la implementación, diez casos focales PostgreSQL 16 pasan: negocios/servicios/zonas, dueños distintos, concurrencia, movimiento y liberación, cancelación, preparación, legado textual, referencias y exclusión de base. Alembic aprobó upgrade → downgrade → upgrade en base vacía; `compileall`, cabeza única `ca0400000001` y `git diff --check` pasan. Una ejecución amplia de `test_tenant_access_guards.py` dio 20 aprobadas y 5 fallos ajenos a la capacidad por contadores de acceso persistidos y sesión global reutilizada entre bucles async; requiere aislar ese runner antes de usarlo como puerta de fase. El PostgreSQL y sus archivos temporales se eliminaron. No se modificó Neon, Railway ni producción. Próxima T015 [Luna], por lo que se detiene este bloque Sol.

### 2026-11-19 — T012 y T013: cierre del bloque Luna antes de T014 [Sol] (#33, #38)

**Qué:** T012 aplica la decisión del usuario de bloquear un cambio de zona horaria con citas futuras activas, con HTTP 409 y mensaje para revisar/resolverlas; cuando ya no quedan citas futuras activas el cambio puede guardarse. T013 amplía la caracterización a solapamiento parcial entre negocios, servicios y zonas, carreras concurrentes, dueños distintos y re-reserva después de cancelar. La integración confirmó que dos citas del mismo dueño se aceptan solapadas en rutas distintas y bajo concurrencia, y que una restricción única heredada impide reservar de nuevo el mismo servicio/hora después de cancelar. Los tres casos defectuosos están como `xfail(strict=True)` para hacer visibles los fallos conocidos sin dejar la suite en rojo; T014 debe retirar esa marca al corregirlos. Traslado se prueba en T017.

**Dónde:** `backend/api-backend/app/api/businesses.py`, `backend/api-backend/tests/test_business_whatsapp_fields.py`, `backend/api-backend/tests/test_tenant_access_guards.py`, `specs/010-reliable-appointments/tasks.md` y este WORKLOG.

**Por qué:** cerrar el contrato temporal con la decisión D02 y entregar a T014 evidencia reproducible de los defectos de capacidad de A02/A03/A30 antes de implementar integridad concurrente.

**Verificación:** 48 pruebas focales de zona/flujo anteriores pasan. Integración T013 sobre PostgreSQL 16 descartable: 1 aprobada, 3 xfailed estrictas (solapamiento entre negocios, carrera, re-reserva tras cancelación); dueño distinto reserva el mismo instante correctamente. `git diff --check` pasa. El contenedor y volumen descartables se eliminaron; `/tmp` y el socket de Codex se restauraron. No se cambió Neon, Railway ni producción. Próxima tarea T014 requiere Sol; el modelo actual es Luna, por lo que el bloque se pausa aquí.

### 2026-11-19 — T012 en curso: contrato temporal por zona del negocio (#38)

**Qué:** se implementó la conversión de disponibilidad, entradas API, bloqueos y panel para usar la zona IANA del negocio y persistir instantes UTC. Los días se filtran por medianoches locales; el panel muestra y crea citas en hora de negocio; el bot usa la zona en slots, bloqueos y consultas de fechas. El alta permite escoger la zona. La API protege temporalmente negocios activos contra cambios de zona después del alta.

**Dónde:** `app/services/temporal.py`, `app/services/db_service.py`, `app/api/appointments.py`, `app/schemas/__init__.py`, handlers del bot y utilidades/páginas de tiempo del frontend; cobertura temporal y flujo de calendario.

**Por qué:** A01/A09/A15/A22 reproducían cuatro horas de diferencia, fechas UTC incorrectas y dependencia del huso del navegador. Una mutación de zona con citas futuras puede cambiar la hora local presentada aunque el instante UTC no cambie; se requiere revisión previa de citas afectadas.

**Verificación:** backend temporal/negocio 24 pruebas, calendario/menú 20 pruebas, cancelación 2 pruebas; frontend temporal 6 pruebas y `npm run build` pasan. `compileall` pasa. Una tanda combinada de tests de cancelación/modificación/confirmación excedió 25 segundos y se dejó sin resultado; no se considera verificada. No se ejecutó migración de datos ni se modificó Neon/Railway/producción. T012 cerró al fijarse la decisión: se bloquea con citas futuras activas y se permite tras resolverlas.

### 2026-11-19 — T011: mapeo horario histórico previo a migración (#37)

**Qué:** se preparó un preflight sin acceso a base que conserva timestamps originales y solo propone UTC si existe evidencia individual del instante o de hora local más zona IANA original. Los registros inciertos y los bloques con un extremo incierto quedan sin conversión. Se documentaron el cotejo de conteos/horas visibles, la repetición obligatoria del inventario y la reversión. El inventario T002 de 10 citas sin convenio comprobable y 0 bloqueos no autoriza convertir ninguna cita.

**Dónde:** `backend/api-backend/app/services/historical_time_mapping.py`, `backend/api-backend/tests/test_historical_time_mapping.py`, `specs/010-reliable-appointments/historical-time-mapping.md` y `specs/010-reliable-appointments/tasks.md`.

**Por qué:** D03 y T002 prohíben desplazar fechas por suposición; T012 necesita una frontera clara entre instante nuevo y dato heredado incierto.

**Verificación:** 7 pruebas locales pasan, incluyendo muestra 09:00 local acreditada → 13:00 UTC, preservación del original, conteos por tipo, bloqueo incompleto, falta de fuente/zona y DST ambiguo o inexistente. No se tocó Neon/Railway/producción ni se ejecutó DDL. La comparación de datos reales debe repetirse inmediatamente antes del corte; esta tarea solo preparó el mecanismo y el protocolo.

### 2026-11-19 — T010: regresiones temporales reproducibles (#36)

**Qué:** se amplió la caracterización de A01/A09/A15/A22 con pruebas de entrada manual, conversión de hora guiada y bloqueos, límites del día operativo, fecha inválida, zona del navegador y fecha consultada por el dashboard. No se alteró lógica de producto; T012 queda responsable de unificar el contrato y hacer pasar las pruebas.

**Dónde:** `backend/api-backend/tests/test_appointment_temporal_contract.py`, `frontend/src/utils/temporalContract.test.ts`, `frontend/src/pages/Dashboard.temporalContract.test.tsx` y `specs/010-reliable-appointments/tasks.md`.

**Por qué:** registrar fallas comprobadas y sus diferencias de 4 horas / cruce de fecha antes de preparar la migración histórica T011 y la corrección de aplicación T012.

**Verificación:** backend: 5 casos fallan reproduciendo los defectos actuales y 1 caso de offset explícito pasa; frontend: 3 casos fallan reproduciendo hora/fecha dependientes del navegador y consulta de día UTC. Las fallas son esperadas por T010. `git diff --check` pasó. `tsc --noEmit` sigue fallando por errores preexistentes fuera de estos archivos (`BusinessOnboarding`/`TestUI` imports sin uso y tipos de `authStore.test.ts`); después de corregir el uso de `process` en estas pruebas, no reporta errores en archivos T010. No se ejecutaron migraciones ni se tocó producción.

### 2026-11-19 — T042/T009: vínculo visible y menú WhatsApp multi-negocio (#35)

**Qué:** se completó T042 mostrando en `/admin` la sede a la que está asignado el número compartido y pidiendo confirmación antes de moverlo; se completó T009 con selección de negocio para clientes, persistencia por dueño/teléfono y versión del vínculo, validación de opciones obsoletas o suspendidas, comando `cambiar negocio`, manejo de nombres/direcciones no distinguibles y paginación dentro de 10 filas.

**Dónde:** `backend/api-backend/main.py`, `app/models.py`, `app/services/db_service.py`, migración `alembic/versions/ca0300000002_owner_whatsapp_conversation_state.py`, pruebas backend y `frontend/src/pages/platform/AdminBusinessDetail.tsx`; contrato actualizado en `specs/010-reliable-appointments/tasks.md`.

**Por qué:** el Phone Number ID identifica al dueño con varias sedes. El cliente debe elegir una sede antes de consultar datos tenant; la elección no puede sobrevivir silenciosamente a un cambio de vínculo o suspensión, y una reasignación administrativa debe dejar claro qué sede pierde el canal.

**Verificación:** webhook completo 34/34; configuración backend 7/7; pruebas UI de administración y de ocultamiento de identificadores al dueño 15/15; build Vite pasó; migración Alembic `ca0300000002` upgrade/downgrade/re-upgrade pasó contra PostgreSQL 16 descartable. `alembic heads` mostró `ca0300000002` y `git diff --check` pasó. Dos pruebas con fixture de integración `TEST_DATABASE_URL` quedaron omitidas por falta de esa variable; el test de migración sí corrió con el contenedor efímero. Se detuvo el puente local y se eliminó el contenedor. No se modificaron Neon, Railway ni producción; US8 conserva su integración final pendiente de T041.

### 2026-11-19 — T008: vínculo único de WhatsApp por dueño (#34)

**Qué:** se creó `OwnerWhatsAppBinding` con unicidad por dueño y Phone Number ID, versión y ancla de compatibilidad. La migración copia vínculos existentes y se detiene ante negocios sin dueño o dueños con varios números diferentes; el downgrade exige que la ancla antigua siga concordando. La configuración de `/admin` escribe el vínculo canónico y la ancla de forma conjunta, rechaza conflictos entre dueños y mueve el ancla de manera explícita dentro del mismo dueño. El resolver devuelve solo negocios activos del dueño. El webhook entra directo si hay uno, informa indisponibilidad si no hay ninguno y, con varios, se detiene antes de contexto/servicios/cuota hasta que T009 incorpore el menú. Los estados de Meta usan el mensaje saliente conocido para atribuir el negocio correcto; sin prueba suficiente cuando hay varias sedes, quedan no resueltos.

**Dónde:** `app/models.py`, `alembic/versions/ca0300000001_owner_whatsapp_bindings.py`, `app/api/platform_businesses.py`, `app/services/db_service.py`, `app/services/message_ledger.py`, `main.py` y pruebas focales en `backend/api-backend/tests/`; estado en `specs/010-reliable-appointments/tasks.md`.

**Por qué:** un Phone Number ID debe identificar al dueño y sus negocios autorizados sin atribución arbitraria ni fuga entre tenants; la columna antigua permanece como soporte de reversión durante el corte gradual.

**Verificación:** el test T008 de resolución pasó tras fallar inicialmente por ausencia de `owner_id`; la prueba de estados compartidos pasó tras fallar inicialmente por atribución al negocio ancla. PostgreSQL 16 local descartable: resolución y ledger 15/15; configuración y unicidad administrativa 3/3; migración en base separada, upgrade/downgrade/reupgrade y rechazo de doble número por dueño 1/1. Pruebas unitarias de configuración 6/6 y webhook focal 6/6. Archivo completo del webhook: 25 pasan y cuatro T007 siguen RED por menú, opción inválida y persistencia/cambio de elección de T009. `alembic heads` mostró `ca0300000001`; `git diff --check` aprobó tras este registro. Ambas bases eran locales y se eliminó su contenedor. No se modificaron Neon, Railway ni producción.

### 2026-11-19 — T007: contratos de selección WhatsApp por dueño

**Qué:** se completaron pruebas de caracterización para entrada con cero, uno y varios negocios activos, dirección ausente, opciones indistinguibles, opción inválida y selección persistida/cambiada al reanudar. La prueba obtiene los IDs de selección de las filas emitidas por el propio menú, usando el campo `list_payload` ya normalizado por el extractor WhatsApp; no fija un formato de ID interno.

**Dónde:** `backend/api-backend/tests/test_webhook_endpoints_ci.py`, `specs/010-reliable-appointments/tasks.md` y esta entrada.

**Por qué:** fijar las condiciones de seguridad y el comportamiento esperado antes de adaptar el vínculo global del Phone Number ID en T008 y el menú en T009.

**Verificación:** las 6 pruebas nuevas fallan en el punto actual de resolución (`main.py` intenta leer `business_info["id"]` aunque la respuesta de contrato contiene dueño y lista de negocios); no se reportan como pruebas verdes. Las 3 pruebas existentes de ruteo a negocio único y Phone Number ID desconocido pasaron. `git diff --check` pendiente tras el registro. No se modificó código de producto ni se consultaron servicios externos.

### 2026-11-19 — Fase 010: avance del bloque Luna #33

**Qué:** T004–T006, T020, T033 y T037 quedan completadas; T007, T010, T013 y T019 continúan abiertas según cobertura pendiente y dependencias. Se habilitó PostgreSQL 16 local descartable para las pruebas autorizadas y se eliminó al finalizar. Durante la primera configuración fallida del runner, los archivos bajo `/tmp` afectados por el contenedor se restauraron según el grupo previamente conservado y se retiraron únicamente los sockets PostgreSQL creados por esa prueba; `/tmp` quedó verificado como `root:root 1777` y no quedaron archivos UID 70 ni sockets `.s.PGSQL.5432`. No se tocaron archivos del proyecto por ese incidente ni servicios externos.

**Dónde:** cambios de T005/T006 en API/UI y migración; T020 en `customers.py`, `services.py`, modelo y migración; T033 en formularios de citas; T037 en login, límites persistentes, modelo y migración; pruebas focales backend/frontend; `specs/010-reliable-appointments/tasks.md`.

**Por qué:** avanzar solo con las tareas Luna de la fase aprobada, validar aislamiento, archivo, interfaz y protección de acceso sin alterar datos externos.

**Verificación:** PostgreSQL 16 descartable: pruebas de tenant/archivo/login seleccionadas 5/5; la integración anterior de T004 dio 10/10 y el frontend focal 3/3. `npm run build` aprobó. `test_appointment_temporal_contract.py` reproduce 2 defectos actuales (fecha imposible aceptada y hora sin zona aceptada) y 1 caso de offset aprobado. Las pruebas T013 reproducen sobreventa secuencial y concurrente (ambas solicitudes reciben 201); las dos pruebas T007 fallan en el comportamiento actual porque el webhook espera un negocio único (`KeyError: 'id'`). Estos fallos son evidencia de trabajo pendiente, no resultados verdes. `git diff --check` aprobó tras esta anotación y `alembic heads` muestra una única cabeza `ca0200000001`. El runner no montó `/tmp` del host. No se modificaron Neon, Railway ni producción.

### 2026-11-19 — Diseño técnico T003 de la fase 010 (#32)

**Qué:** se reconstruyó y completó el plan técnico de T003 luego de que el script de preparación Spec Kit copiara la plantilla sobre `plan.md`. El diseño define ocupación por dueño, exclusión de intervalos en PostgreSQL más bloqueo transaccional para traslado, operación de agenda compartida, zonas IANA/UTC, selección/idempotencia de WhatsApp, cambios de traslado/dirección y migración gradual con procedencia. T003 queda completada; no se implementó código ni se modificó Neon.

**Dónde:** `specs/010-reliable-appointments/{plan.md,research.md,data-model.md,contracts/README.md,tasks.md}` y este WORKLOG.

**Por qué:** concretar las puertas técnicas previas a implementación y evitar que rutas o canales separen sus reglas de disponibilidad.

**Verificación:** revisión cruzada del plan contra decisiones D01–D32, FR-01–FR-27, SC-01–SC-09, modelo, contratos, recorrido y dependencias de 43 tareas; `git diff --check`; búsqueda de afirmaciones sobre Neon y extensión SQL para mantenerlas como fotografía histórica/no verificadas. El script `setup-plan.sh --json` fue ejecutado por la guía del skill y reemplazó `plan.md` con plantilla; el plan se reconstruyó a partir de la spec y artefactos recuperables. No se ejecutaron pruebas de producto ni migraciones.

### 2026-11-19 — Inventario histórico T002 completado (#31)

**Qué:** se consultó la rama `production` de Neon en solo lectura. Hay 10 citas (9 confirmadas, 1 cancelada), todas pasadas según su instante guardado, sin citas futuras activas; tres tienen fecha de cita anterior a creación. No hay bloques ni excepciones de horario. Se clasificaron como no comprobables por cita la hora local originalmente elegida, los términos del servicio y la dirección comunicada; el catálogo y perfil actuales no se usan como acuerdo histórico. Se completó T002 y se dejó T003 pendiente para Sol.

**Dónde:** `specs/010-reliable-appointments/{research.md,tasks.md,spec.md,plan.md}` y este WORKLOG; consultas SELECT al proyecto Neon `hidden-flower-89025402`, rama `production`, base `neondb`.

**Por qué:** sustentar D03 con las filas actuales, distinguir valores almacenados de acuerdos demostrables y definir el inventario que deberá repetirse antes de migrar.

**Verificación:** esquema de `appointments`, `services`, `businesses`, `time_blocks`, `schedule_exceptions` y tablas de eventos; consultas acotadas sin nombres, teléfonos ni contenido de mensajes, con resultado no truncado para las 10 citas; `git diff --check`. No se modificó producción ni se ejecutaron pruebas de producto.

### 2026-11-19 — Acceso de lectura para completar T002 (#31)

**Qué:** se comprobó la disponibilidad de la CLI local de Railway y el contexto de datos; la cuenta está autenticada, pero la consulta de variables falló al conectar con su API. Se localizó la integración directa de Neon y se ofreció su conexión para ejecutar el inventario pendiente de T002. La tarea permanece abierta hasta clasificar filas reales con acceso de solo lectura.

**Dónde:** `specs/010-reliable-appointments/research.md` y este WORKLOG; comprobaciones de acceso locales sin cambios de infraestructura.

**Por qué:** completar la clasificación histórica con evidencia de las citas existentes y evitar migrar horas, términos o direcciones por suposición.

**Verificación:** `railway whoami --json` confirmó sesión local, `railway status --json` indicó proyecto no vinculado y la consulta de variables con IDs explícitos falló por conexión con la API; la integración Neon aparece disponible sin conexión. No se consultaron registros ni se modificó producción.

### 2026-11-19 — T001 de la fase 010 y evidencia local de T002 (#31)

**Qué:** se formalizaron en el plan los estados y sus correcciones auditadas, reglas de validación horaria, duración/preparación, antelación, incremento, traslado, horarios, cierres y revalidación transaccional; T001 quedó hecha. T002 confirmó en modelos y migraciones que citas antiguas no guardan términos/dirección y que la migración de fecha no documenta una conversión de zona reproducible. Se registró que el inventario de filas activas/fechas sigue pendiente de Neon en solo lectura.

**Dónde:** `specs/010-reliable-appointments/plan.md`, `specs/010-reliable-appointments/tasks.md`, `specs/010-reliable-appointments/research.md` y este WORKLOG.

**Por qué:** cerrar el contrato documental de T001 con evidencia del esquema y no presentar como completo el análisis de históricos que requiere inspección de las filas actuales.

**Verificación:** contraste con `app/models.py`, las migraciones inicial y `265985bd8541`, `db_service.py`, el backlog #19 y consultas de disponibilidad. La conexión local configurada no está disponible; no se consultaron filas de producción, no se alteraron datos ni se ejecutaron pruebas de producto.

### 2026-11-19 — Cambio de modelo antes de tareas Luna/Sol (#30)

**Qué:** se añadió la obligación de comprobar el modelo antes de cada tarea asignada a Luna o Sol; si no coincide, detenerse y pedir al usuario el cambio antes de ejecutarla o delegarla. Si ya coincide, continuar.

**Dónde:** `AGENTS.md`, `specs/010-reliable-appointments/tasks.md` y este WORKLOG.

**Por qué:** respetar la asignación de modelos y el control de costo decidido por el usuario.

**Verificación:** lectura de ambas reglas y `git diff --check`; no se ejecutaron tareas de la fase 010 ni se cambió el modelo.

### 2026-11-19 — Cierre de reglas y selección de la fase 010 (#29)

**Qué:** se corrigió SC-09 para no prometer términos que las citas antiguas no registran; se fijaron D31–D32 para editar el margen de traslado y la dirección sin invalidar ni cambiar silenciosamente citas futuras; se añadieron FR-27, T043 y los escenarios correspondientes al plan, modelo, contratos y recorrido. Se seleccionó `specs/010-reliable-appointments/` en `.specify/feature.json`. T001–T003 permanecen pendientes como trabajo documental y de inventario previo a programar; el resto de detalles se resolverá en las tareas de implementación.

**Dónde:** `docs/BANCO_DECISIONES_CITAS_2026-11-18.md`, `specs/010-reliable-appointments/{spec.md,plan.md,tasks.md,research.md,data-model.md,contracts/README.md,quickstart.md}`, `.specify/feature.json` y este WORKLOG.

**Por qué:** dejar explícitos los compromisos de citas existentes y dirigir los próximos comandos de Spec Kit a la fase correcta, sin modificar código ni datos de producción.

**Verificación:** `check-prerequisites.sh --json --require-tasks --include-tasks` devuelve la fase 010 y sus artefactos; lectura cruzada de 43 tareas únicas (38 Luna, 5 Sol), FR-01–FR-27, SC-01–SC-09 y US1–US8; revisión de espacios finales y `git diff --check`. No se ejecutaron pruebas de producto ni migraciones.

### 2026-11-19 — Cierre documental de ambigüedades y plan 010 (#28)

**Qué:** se definió el tratamiento de citas anteriores sin términos originales verificables: se muestran como no comprobadas y, si son futuras y activas, se bloquean ofertas potencialmente coincidentes del dueño hasta confirmar un intervalo operativo con auditoría, sin presentarlo como acuerdo original. El menú indica dirección ausente y evita opciones indistinguibles. El teléfono público puede repetirse entre negocios y deja de ser clave de identidad o enrutamiento. Se creó el plan 010 con investigación local, modelo, contratos y recorrido de verificación; siguen pendientes T001–T003 y la aceptación de tareas antes de código.

**Dónde:** `specs/010-reliable-appointments/{spec.md,tasks.md,plan.md,research.md,data-model.md,quickstart.md,contracts/README.md}`, `AGENTS.md` y este WORKLOG.

**Por qué:** resolver las tres discrepancias restantes y aportar el plan requerido por la constitución sin ejecutar la fase ni tocar la fase 007.

**Verificación:** lectura cruzada de spec, tareas y artefactos; 42 tareas únicas (37 Luna, 5 Sol), 26 requisitos y 9 criterios; vínculos locales existentes, sin espacios sobrantes ni cambios de código. No se ejecutaron pruebas de producto ni se consultó o modificó producción.

### 2026-11-19 — Alineación de spec y tareas de citas confiables (#27)

**Qué:** se resolvieron seis hallazgos documentales: US8 cierra tras las pruebas de reserva y traslado de fases posteriores; se añadió T042 para gestionar el vínculo compartido desde `/admin`; se especificó evidencia persistida de una conversación real para «WhatsApp comprobado»; T034 cubre también la confirmación inicial; T023 exige revisión explícita de servicios existentes sin margen elegido; y el flujo de cero negocios activos informa indisponibilidad sin ofrecer reservas. La lista queda en 42 tareas: 37 Luna y 5 Sol.

**Dónde:** `specs/010-reliable-appointments/spec.md`, `specs/010-reliable-appointments/tasks.md` y este WORKLOG.

**Por qué:** eliminar discrepancias de cobertura y dependencias antes de elaborar el plan técnico, sin alterar las decisiones D01–D30.

**Verificación:** contraste documental de US8, FR-09, FR-17, FR-19, FR-24, FR-25 y SC-07/SC-09 con T007–T009, T014–T017, T023, T034, T039–T042; comprobación de IDs, asignaciones, dependencias y `git diff --check`. No se ejecutaron pruebas de producto ni se modificó producción.

### 2026-11-19 — Reglas finales de configuración de citas para la spec 010 (#26)

**Qué:** se registraron D24–D30: antelación sin límites iniciales, incremento inicial de 15 minutos editable por negocio, margen de traslado único elegido antes de reservar en un segundo negocio, preparación elegida al crear cada servicio y contenida en el horario, retiro del campo de notas y corrección controlada/auditable de estados. La spec y las 41 tareas se ajustaron sin cambiar asignaciones Luna/Sol.

**Dónde:** `docs/BANCO_DECISIONES_CITAS_2026-11-18.md`, `specs/010-reliable-appointments/spec.md` y `specs/010-reliable-appointments/tasks.md`.

**Por qué:** cerrar decisiones de producto antes del plan técnico y separar incremento de horas, preparación y traslado, que tienen efectos distintos sobre la disponibilidad.

**Verificación:** contraste de las respuestas de usuario con D24–D30, requisitos y tareas afectados; revisión de formato y conteos documentales. No se ejecutaron pruebas de producto ni se tocó producción.

### 2026-11-19 — Decisiones de producto y alcance multi-negocio de la spec 010 (#25)

**Qué:** se registraron D01–D18 y cinco reglas adicionales D19–D23: un dueño atiende en varios negocios desde un número WhatsApp compartido, el cliente elige negocio solo cuando hay varios activos, se comprueba la agenda global y traslado configurable, se advierten horarios superpuestos, no hay máximo comercial fijo y pagos quedan diferidos. La spec 010 y sus tareas se reordenaron: 41 tareas, 36 Luna y 5 Sol. Quedan pendientes valores iniciales y contratos detallados antes de implementar.

**Dónde:** `docs/BANCO_DECISIONES_CITAS_2026-11-18.md`, `specs/010-reliable-appointments/spec.md`, `specs/010-reliable-appointments/tasks.md` y `.specify/memory/constitution.md`.

**Por qué:** el usuario aclaró que multi-negocio y agenda del dueño son parte de esta fase, mientras plan/método de pago van a otra; la constitución anterior exigía plan pagado antes de multi-negocio. Se documentó la enmienda y su impacto de migración, manteniendo la baseline como descripción del código actual.

**Verificación:** se cotejaron respuestas D01–D23, trazabilidad A01–A31, conteo de 41 IDs/36 Luna/5 Sol y formato sin errores de espacios en los archivos modificados. No se ejecutaron pruebas de producto ni se tocó producción porque el cambio fue documental.

### 2026-11-19 — Spec 010 y tareas de citas confiables (#24)

**Qué:** se creó una especificación de corrección del flujo de citas y una lista dependiente de 38 tareas (33 Luna, 5 Sol), con expansión comercial condicionada y las decisiones D01–D18 aún abiertas. No se implementó producto.

**Dónde:** `specs/010-reliable-appointments/spec.md`, `specs/010-reliable-appointments/tasks.md` y estado #24 en este WORKLOG.

**Por qué:** convertir los 31 hallazgos auditados en alcance comprobable y tareas de ejecución futura, ajustadas al objetivo actual de Turno y con el menor modelo razonable por tarea.

**Verificación:** revisión de trazabilidad A01–A31, conteo T001–T038 y asignaciones Luna/Sol; comprobación de formato con `git diff --check`. No se ejecutaron pruebas de producto ni se accedió a producción porque el cambio es documental.

### 2026-11-18 — Auditoría integral y banco de decisiones de citas (#23)

**Qué:** se consolidaron 31 hallazgos anteriores y nuevos en un informe con evidencia, impacto, recomendación, prioridad y certeza; se prepararon 18 preguntas de selección múltiple con opción recomendada y distinción entre corrección del MVP y alcance futuro. No se implementó ningún cambio de producto.

**Dónde:** `docs/AUDITORIA_INTEGRAL_CITAS_2026-11-18.md` y `docs/BANCO_DECISIONES_CITAS_2026-11-18.md`; se actualizó el estado de #23 en este WORKLOG.

**Por qué:** el usuario pidió un último recorrido completo de funcionalidades y procesos antes de planificar, sin perder los hallazgos previos y con decisiones fáciles de responder.

**Verificación:** contraste de baseline, constitución, specs 001/007/008, rutas, handlers, servicios, modelos y UI; pytest local 19/19 en horarios/horas/zona y 40/40 en webhook/autenticación; pruebas puntuales en SQLite en memoria para borrado de cliente, borrado de servicio y re-reserva tras cancelación; reproducción de 09:45, “pasado mañana” y conversión 10:00 UTC → 06:00 Santo Domingo; `git diff --check` sin errores. No se consultaron ni modificaron datos o servicios de producción.

### 2026-11-18 — Análisis de reservas, cierres y alcance para negocios con citas

**Qué:** revisión de solo lectura de los flujos de disponibilidad, creación y modificación de citas, calendario conversacional, excepciones de horario y pantallas del dueño. Se identificaron riesgos verificables para priorización, sin implementar cambios de producto.

**Dónde:** `specs/000-project-baseline/`, `specs/005-future-booking-calendar/`, `specs/007-platform-admin-access-ui/`, `specs/008-general-purpose-appointments/`, `backend/api-backend/app/{api,handlers,services,models.py,schemas/}` y `frontend/src/{pages,services/}`. Esta entrada es el único cambio documental de la tarea.

**Por qué:** solicitud del usuario de evaluar discrepancias, límites de citas y fechas, cierres, adaptación a distintos negocios y experiencia de usuario antes de decidir cambios.

**Verificación:** contraste estático entre especificaciones, rutas, modelos y UI; no se ejecutaron pruebas ni se consultó producción. Los hallazgos y recomendaciones se entregan al usuario en la respuesta del análisis.

### 2026-11-11 — Corrección del deploy git: API de credenciales WhatsApp

**Qué:** el detalle `/admin/businesses/:id` mostró “No se pudo encontrar este negocio o no tienes acceso a sus datos.” El frontend desplegado desde `main` no definía `platformAPI.getWhatsAppConfig` ni `updateWhatsAppConfig`: esas modificaciones existían en el working tree pero no en git. El deploy anterior se había hecho desde el working tree, así que producción sí las tenía. Se commiteó el runtime pendiente —cliente y tipos de plataforma, modelos/esquemas, guards de Telegram y textos/UI de la fase 008/009— y se redeployó.

**Dónde:** `frontend/src/services/api.ts`, `frontend/src/types/platform.ts` y los demás archivos runtime del commit `739b60a`; entrada anterior del 2026-11-11.

**Por qué:** `vite build` no verifica tipos, así que la página compiló con llamadas a métodos inexistentes y falló en runtime con el mensaje genérico de acceso. El build git no reproducía el estado que se había desplegado desde el working tree.

**Verificación:** commit `739b60a`; Railway `1b42a0dc-6633-41e3-8375-134a777c4740` **SUCCESS**; Vercel `dpl_5LLP5CSUHyXrT2aD4QuL6tEvwYun` **READY** con alias `smartbooking.rafenixcore.com`; el bundle `index-1794437444428.js` contiene `getWhatsAppConfig` y `updateWhatsAppConfig`; `GET /openapi.json` lista `/api/platform/businesses/{business_id}/whatsapp` con GET/PUT; la ruta sin autenticación responde **401** (existe y exige sesión); `/admin` y `/` responden **200**. No se modificaron datos.

### 2026-11-11 — UX del formulario de credenciales WhatsApp en `/admin`

**Qué:** se corrigió el formulario de credenciales del detalle de negocio: el botón pasó de “Guardar WhatsApp” a **“Guardar credenciales”** y queda deshabilitado mientras no haya cambios; se valida en cliente y servidor que Phone Number ID y WABA ID sean numéricos, de **5 a 64 dígitos** y se envíen juntos; se distinguen mensajes para campos incompletos, formato inválido, longitud y Phone Number ID ya vinculado; el frontend ahora muestra el detalle del 422 del backend en lugar de un mensaje genérico de “otro negocio”; vaciar ambos campos pide **confirmación explícita** antes de quitar el canal. El estado “IDs guardados” pasó a **“Credenciales guardadas”**.

**Dónde:** `frontend/src/pages/platform/AdminBusinessDetail.tsx`, `frontend/src/pages/platform/AdminPages.test.tsx`, `backend/api-backend/app/api/platform_businesses.py`, `backend/api-backend/tests/test_platform_whatsapp_config.py`, `backend/api-backend/tests/test_platform_businesses.py`, `specs/009-whatsapp-platform-admin/{spec,plan,tasks}.md`.

**Por qué:** en producción, los `PUT /api/platform/businesses/5/whatsapp` del 2026-11-11 21:54 UTC devolvieron **422** porque se envió solo Phone Number ID sin WABA ID. El frontend mostraba para cualquier error “revisa que el Phone Number ID no esté asignado a otro negocio”, lo que hacía parecer un conflicto de tenant. La auditoría no registró ningún `outcome=conflict`. No se modificaron datos de producción.

**Verificación:** `backend/api-backend/.venv/bin/pytest -q tests/test_platform_whatsapp_config.py tests/test_platform_businesses.py tests/test_business_whatsapp_fields.py` → **9 passed, 6 skipped**; Vitest `frontend/src/pages/platform/AdminPages.test.tsx` → **11/11**; `npm run build` → exitoso; `git diff --check` → limpio. Evidencia productiva: Railway HTTP `PUT /api/platform/businesses/4/whatsapp 200` (21:53:29 UTC) y `PUT /api/platform/businesses/5/whatsapp 422` (21:54:04 y 21:54:54 UTC); Neon `admin_audit_events` solo muestra `business.whatsapp.configure` con `outcome=success` para el negocio 4.

**Despliegue:** commits `0fb3c17`, `ab6fa3d` y `b2fb4ab` a `main`. El primer deploy Railway `bbc2f6a2-8d55-4226-a0ea-19843ab567df` **CRASHED** porque `alembic` no encontraba la revisión `d9f0a1b2c3d4`: el archivo de migración estaba sin trackear. Se agregó en el commit `ab6fa3d`; el deploy `79cecdfb-8926-457c-b3c1-cf11517192a6` quedó **SUCCESS** y el backend volvió a arrancar. El commit final `b2fb4ab` se desplegó en Railway `9e032f5e-a386-4a0e-a059-72a82279681f` (**SUCCESS**) y Vercel `dpl_AgRLbJtvddMskUVwsQE6GwrK7GTp` (**READY**, alias `smartbooking.rafenixcore.com`); los logs muestran `alembic` sin error y Uvicorn arriba. `GET /admin` y `GET /` responden **200**; el bundle servido contiene “Guardar credenciales” y “Quitar credenciales de WhatsApp”. El crash inicial dejó el backend caído brevemente hasta el deploy correctivo. La migración ya estaba aplicada en Neon (`d9f0a1b2c3d4`); no se alteraron datos. Nota: el negocio 2 conserva `WBID_TEST_001` (valor de seed no numérico); el formulario exigirá corregirlo o vaciarlo antes de guardar.

### 2026-11-10 — Verificación de Meta: negocio personal y límite de números

**Qué:** se consultó vía MCP de Meta WhatsApp Business el negocio «Hendrick Anthony Rafael Cedano» (`585191349945054`). Resultado: **no verificado**. Tiene una cuenta de WhatsApp («Turnos Médicos») con **1 número** `+1 809-243-8778` en estado `linked` / `registered`, listo para enviar. También se confirmó el límite vigente de Meta: **2 números registrados por portafolio sin verificación**, ampliable a **20** al verificar el negocio o alcanzar un límite de mensajería de 2.000.

**Dónde:** consulta externa a Meta; sin cambios en código ni infraestructura.

**Por qué:** responder la solicitud del usuario sobre el estado de verificación y la capacidad de números de este negocio.

**Verificación:** `whatsapp_biz_verify_business` devolvió `is_verified: false` con enlace a Security Center; `whatsapp_biz_phone_numbers` devolvió 1 número `linked`/`registered`. Límite según documentación oficial de Meta (phone numbers). No se modificó nada en Meta.

### 2026-11-10 — WhatsApp multi-negocio desde `/admin` y Telegram pausado

**Qué:** se movió la asignación de `Phone Number ID` y `WABA ID` al panel de plataforma; WABA puede compartirse entre negocios y el Phone Number ID continúa siendo único. El API de dueño dejó de aceptar/serializar esos IDs. Se agregó la migración `d9f0a1b2c3d4`, endpoints protegidos y auditados, y una sección de configuración en `/admin`. Telegram queda apagado por defecto (`TELEGRAM_ENABLED=false`), bloqueado en webhook/rutas de activación y recordatorios, retirado de la navegación y protegido contra registro accidental de webhook desde scripts de desarrollo. Se mantuvieron los datos y adaptadores existentes. No se tocó el método de pago ni se hicieron cambios en Meta.

**Dónde:** backend `app/api/platform_businesses.py`, `app/api/businesses.py`, `app/config.py`, `app/services/background_tasks.py`, `main.py`, modelos/esquemas y migración; UI `AdminBusinessDetail.tsx`, `BusinessSettings.tsx`, `Sidebar.tsx`, `Dashboard.tsx`, `App.tsx`, servicios/types; `.env.example`, scripts, README, baseline, constitución y `specs/009-whatsapp-platform-admin/`.

**Por qué:** centralizar en el superadmin los identificadores por negocio y que cada Phone Number ID enrute al tenant correcto, mientras el producto opera solo por WhatsApp en esta fase.

**Verificación:** backend enfocado 43/43; frontend Vitest 10/10; Vite build local y remoto exitosos; lint con 0 errores y 20 warnings; `compileall`, `alembic heads` (`d9f0a1b2c3d4`), validación bash y prueba del guard de Telegram exitosos. Railway deployment `8bf3b5cb-955d-4b85-aee8-aab66b1acd24` quedó `SUCCESS`; sus logs confirman `c8e3d4f5a601 -> d9f0a1b2c3d4` y arranque de Uvicorn. Vercel deployment `dpl_6XEKqWdQknRUYSoGaxjLLGPhrXRy` quedó `READY`, alias `smartbooking.rafenixcore.com`; lectura de `/admin` devolvió HTTP 200. `TELEGRAM_ENABLED=false` quedó guardado en Railway sin redeploy intermedio. `git diff --check` limpio. Los tests de integración que requieren `TEST_DATABASE_URL` no se pudieron ejecutar porque la variable no está configurada. No se hizo configuración en Meta ni se tocó el método de pago.

### 2026-11-10 — Análisis del alta de WhatsApp por negocio

**Qué:** se comparó el flujo implementado, la propuesta de varios números en el WABA de Rafenixcore y el modelo de incorporación de clientes mediante Embedded Signup; se registró la decisión pendiente en #21. No se cambió código ni infraestructura.

**Dónde:** `docs/WORKLOG.md`; revisión de `backend/api-backend/app/models.py`, `main.py`, `app/config.py`, `app/services/whatsapp_client.py` y `frontend/src/pages/BusinessSettings.tsx`.

**Por qué:** aclarar cómo se identifica cada negocio, quién configura el canal y qué impide hoy compartir un WABA entre negocios.

**Verificación:** lectura del código y documentación oficial de Meta sobre Tech Providers, Embedded Signup y registro/verificación de números; no se hizo prueba en Meta ni intercambio real de mensajes. El estado productivo sigue abierto en #3.

### 2026-11-10 — 008 corrección de referencias sectoriales en UI y mensajes

**Qué:** reemplazo de iconos `Scissors` por `ClipboardList` en Sidebar, Dashboard, Services y Appointments; sustitución de nueve emojis `✂️` por `📋` en mensajes de reserva, consulta, cambio, cancelación y recordatorio; eliminación de “Corte de Cabello” del ejemplo genérico del system prompt y de la muestra de arquitectura. Se añadió una prueba para que el ejemplo del prompt no vuelva a asumir un sector. WORKLOG documenta además un negocio demo de producción llamado Barbería Rafenix con servicios de corte/barba; no se consultó ni modificó la base de datos.

**Dónde:** `frontend/src/components/Sidebar.tsx`, `frontend/src/pages/Dashboard.tsx`, `frontend/src/pages/Services.tsx`, `frontend/src/pages/Appointments.tsx`; mensajes en `backend/api-backend/app/handlers/` y `app/services/`; `backend/api-backend/app/prompts/system_prompt.py`, `docs/ARCHITECTURE.md` y `backend/api-backend/tests/test_system_prompt.py`.

**Por qué:** retirar señales visuales y textuales de barbería para que la interfaz y el asistente funcionen para negocios de cualquier sector que trabaje con citas.

**Verificación:** prueba nueva del prompt falló antes del cambio y pasó después (`.venv/bin/pytest -q tests/test_system_prompt.py`, 1/1); frontend Vitest 49/49; `npm run build` exitoso; búsqueda `rg` confirmó que no quedan `✂`, `Scissors` ni “Corte de Cabello” en UI, backend runtime y muestra de arquitectura. Producción: Vercel deployment `dpl_FX3rL8WEQisuBj4E4imynPs3kJJW` (`READY`, alias `smartbooking.rafenixcore.com`, HTTP 200); Railway deployment `8c87866e-ff6d-4d4a-b60f-ec4f49517302` (`SUCCESS`, `/docs` HTTP 200). Los logs de arranque no muestran migración nueva. El build mostró el aviso existente de `caniuse-lite` desactualizado. No se consultó Neon ni se modificaron datos productivos.

### 2026-11-10 — 008 producción publicada y verificada

**Qué:** tras la autorización del usuario para el efecto de arranque de Railway, se desplegó la feature generalizada en backend y UI. Se usó el root del repositorio para Railway; Vercel recibió un staging temporal con solo el directorio del frontend, sin `.env`, backend, `node_modules` ni artefactos. Se reutilizó la sesión guardada de Vercel al retirar de la invocación el token de entorno inválido. No se ejecutó ninguna migración nueva según los logs de arranque.

**Dónde:** Railway servicio `4cb7dbe4-5695-44a9-bfef-3dfd39c090dc`, producción, deployment `574e9e20-850b-4222-adb0-5cd29533e64a` (`SUCCESS`); Vercel proyecto `prj_dkWTfgeRvTm8pfEh7IEJ8TiSesGa`, deployment `dpl_D6KUe9ctiUhVXUk4dUPv3ejaFcWm` (`READY`), dominio `smartbooking.rafenixcore.com`.

**Por qué:** poner en producción la presentación general de SmartBooking y retirar la clasificación sectorial visible/default para nuevos perfiles, conservando compatibilidad y el esquema existente.

**Verificación:** Railway informó `SUCCESS`; logs de arranque muestran `alembic` conectado y la app iniciada, sin líneas `Running upgrade`; Vercel informó `READY` y aliasó el dominio productivo. `curl` de solo lectura → UI HTTP 200 y backend `/docs` HTTP 200. Las pruebas de implementación están registradas en la entrada T013–T016 (backend 33/33, Vitest 3/3, build, lint y diff aprobados). El deployment procede del worktree local; no hay commit de Git asociado (`commit hash -`). No se alteró el cron.

### 2026-11-10 — 008 T013–T016: costos Meta y revisión final

**Qué:** se agregó una regresión de costos que combina `MessageEvent.category="utility"` con `Business.category="legacy-sector"` y verifica que el cálculo use la tarifa del evento. Se confirmó que `Business.category` sigue nullable y sin default, no se añadió migración y las menciones activas restantes son valores legacy de dos pruebas de compatibilidad. T013–T016 están completas. No se consultó ni modificó Neon.

**Dónde:** `backend/api-backend/tests/test_message_costs.py`, `tests/test_business_mvp_limit.py`, `specs/008-general-purpose-appointments/tasks.md`, `specs/008-general-purpose-appointments/plan.md` y este backlog.

**Por qué:** conservar la separación entre rubro comercial y tarifa de WhatsApp, y cerrar la generalización sin alterar valores existentes ni el esquema productivo.

**Verificación:** backend enfocado con PostgreSQL temporal desechable → 33/33; Vitest de DashboardLayout y BusinessSettings → 3/3; build aprobado; ESLint → 0 errores y 20 warnings; `git diff --check` aprobado. Playwright no pudo abrir el servidor local por `listen EPERM`. La base temporal se retiró; no se consultó ni modificó Neon y no hubo cambios en servicios o producción durante la implementación.

### 2026-11-10 — 008 despliegue productivo: bloqueado antes de publicar (resuelto en la entrada superior)

**Qué:** se intentó desplegar el backend 008 en Railway y la UI en Vercel, según autorización del usuario. El primer paquete de Railway usó la subcarpeta backend; Railway reportó que no encontró `/backend/api-backend` dentro del snapshot y esa ejecución falló sin completar despliegue. Al preparar el segundo envío desde la raíz, el auto-review lo rechazó porque `backend/api-backend/Dockerfile` ejecuta `alembic upgrade head` al iniciar y eso puede mutar la base de producción. Vercel CLI con el proyecto enlazado devolvió que el token configurado no es válido; no se creó deployment.

**Dónde:** Railway proyecto `a7faa948-1b61-46e0-a0e4-001d68621971`, servicio `4cb7dbe4-5695-44a9-bfef-3dfd39c090dc`, entorno production; Vercel proyecto `prj_dkWTfgeRvTm8pfEh7IEJ8TiSesGa`. Deployment Railway fallido `023bc051-6b4a-4b35-9aaa-3c3246a14a23`.

**Por qué:** el usuario autorizó el despliegue general; el backend tiene un efecto de base de datos en su comando de arranque que el control de aprobación requiere autorizar explícitamente. El proyecto Vercel carece de credenciales CLI válidas en este entorno.

**Verificación:** se inspeccionaron la configuración del servicio, logs del deployment fallido, Dockerfile, el proyecto Vercel y la respuesta de la CLI. En ese momento no se aplicaron migraciones ni hubo deployment exitoso. El usuario autorizó después el efecto de arranque de Railway y se completó el despliegue; ver la entrada superior. Vercel se publicó con la sesión guardada y un staging limitado al frontend.

### 2026-11-10 — 008 T009–T012: documentos y ejemplos neutrales

**Qué:** se generalizó la presentación del producto en README, estado del proyecto, baseline y quickstarts. `PROYECTO_STATUS.md` quedó señalado como fotografía histórica. Los seeds y fixtures arbitrarios usan nombres y servicios neutrales; el seed específico se renombró `seed_sample_business.py`. La demo visual ya no muestra “Professional Barber”; `/test-ui` continúa disponible solo en desarrollo. WORKLOG y diagrama archivado conservan su contenido histórico, con notas visibles para evitar confundirlos con la definición vigente.

**Dónde:** `README.md`, `PROYECTO_STATUS.md`, `specs/000-project-baseline/`, `specs/002-owner-command-channel/quickstart.md`, `specs/006-service-buffer-engine/spec.md`, `backend/api-backend/seed.py`, `backend/api-backend/tools/seed_sample_business.py`, fixtures backend/frontend, `frontend/src/pages/TestUI.tsx`, `docs/WORKLOG.md` y `docs/archive/DEMO_FLOW_DIAGRAM.md`.

**Por qué:** comunicar que el producto atiende negocios que trabajan con citas sin borrar los datos históricos ni los casos de prueba que verifican compatibilidad de categorías antiguas.

**Verificación:** pruebas backend enfocadas → 142/142; Vitest de `DashboardLayout` y `BusinessSettings` → 3/3; `npm run build` aprobado; la ruta `/test-ui` sigue bajo `import.meta.env.DEV`; búsqueda de términos sectoriales en documentos y código activos dejó solo valores legacy de compatibilidad en pruebas. `git diff --check` se ejecutó al cerrar. Playwright para `e2e/login.spec.ts` no inició: el entorno denegó abrir el puerto local (`listen EPERM`); no fue posible ejecutar ese E2E. No se ejecutó el seed ni se alteraron bases de datos o producción.

### 2026-11-10 — 008 T005–T008: perfil neutral sin categoría comercial

**Qué:** se eliminó el default `barbershop` de `Business.category` en ORM/Pydantic; la categoría ahora queda nula si no llega. Se quitó el selector y envío de categoría desde Configuración, se hizo opcional el tipo frontend y se eliminó el fallback del mapper. El onboarding ahora usa ejemplos neutrales. Se preserva la categoría de tarifa de Meta y no se creó migración.

**Dónde:** `backend/api-backend/app/models.py`, `app/schemas/__init__.py`; `frontend/src/pages/BusinessSettings.tsx`, `BusinessOnboarding.tsx`, `BusinessSettings.test.tsx`, `frontend/src/types/index.ts`, `frontend/src/services/api.ts`; tareas T005–T008.

**Por qué:** evitar que el producto clasifique por defecto a cada negocio como barbería cuando el campo no activa funcionalidad.

**Verificación:** backend enfocado 13/13; Vitest de Configuración 2/2; build frontend aprobado; ESLint terminó sin errores y con 20 warnings; búsqueda confirmó que las menciones en fixtures actuales son de categoría legacy pendiente de T010. `git diff --check` aprobado. No se ejecutaron migraciones ni se cambió producción.

### 2026-11-10 — 008 T001–T004: inventario y pruebas RED

**Qué:** se clasificaron las menciones de barbería: UI/defaults en `BusinessSettings`, onboarding y `Business` schema/model; documentación vigente en README/estado/baseline; ejemplos en seeds y pruebas; y referencias históricas en WORKLOG/archivo. `TestUI` solo tiene ruta de desarrollo. Se confirmó que `Business.category` no habilita reglas de citas, mientras `MessageEvent.category` alimenta el precio de WhatsApp. Se agregaron regresiones de esquema y UI antes de implementar el cambio; T001–T004 están completos.

**Dónde:** `specs/008-general-purpose-appointments/tasks.md`, `research.md`, `backend/api-backend/tests/test_business_mvp_limit.py`, `frontend/src/pages/BusinessSettings.test.tsx` y este backlog. Los cuatro negocios productivos siguen intactos; no se consultaron ni modificaron registros nuevos en esta tanda.

**Por qué:** iniciar el cambio aprobado sin confundir el campo comercial sin uso con la categoría tarifaria necesaria para el ledger, y demostrar con pruebas el comportamiento actual antes de corregirlo.

**Verificación:** backend `.venv/bin/pytest -q tests/test_business_mvp_limit.py tests/test_business_whatsapp_fields.py` → 2 fallos esperados por default `barbershop`, 11 aprobadas, incluida preservación de categoría legado; frontend `npm test -- src/pages/BusinessSettings.test.tsx` → 2 fallos esperados (selector presente y categoría enviada). El comando global `pytest` no estaba en PATH; se usó el entorno del backend. No se ejecutaron pruebas de implementación verde porque el próximo bloque contiene T005–T008. `git diff --check` aprobado.

### 2026-11-10 — Tareas de implementación para la propuesta 008

**Qué:** se generó un desglose de 16 tareas secuenciales por preparación, base compartida, tres historias de usuario y cierre. Cada tarea incluye ruta y verificación; se identificaron oportunidades paralelas entre pruebas/UI, textos/docs y regresiones de costos. No se modificó código.

**Dónde:** `specs/008-general-purpose-appointments/tasks.md` y estado del backlog #20 en este archivo.

**Por qué:** convertir el plan solicitado en tareas concretas para revisión, conservando la distinción entre clasificación comercial del negocio y categoría de tarifa Meta.

**Verificación:** prerrequisitos Spec Kit resolvieron al directorio 008 y listaron sus documentos; las 16 casillas tienen IDs secuenciales y formato correcto; `git diff --check` aprobado. No se ejecutaron pruebas de producto porque no hubo cambios de código.

### 2026-11-10 — Plan 008 para negocios que trabajan con citas

**Qué:** se preparó la especificación y el plan para generalizar la presentación de SmartBooking y retirar la categoría comercial del onboarding/configuración. La recomendación es mantener el atributo `Business.category` nullable y compatible, quitar el default `barbershop`, no migrar ni borrar valores históricos y preservar `MessageEvent.category` para costos Meta. No se implementó código ni se tocaron datos de producción.

**Dónde:** `specs/008-general-purpose-appointments/{spec.md,plan.md,research.md,data-model.md,quickstart.md}`, bloque Spec Kit en `AGENTS.md` y backlog #20.

**Por qué:** el usuario indicó que el producto debe atender a cualquier negocio que trabaje con citas y que la categoría actual no aporta valor operativo.

**Verificación:** lectura estática de usos de categoría en backend/frontend y búsqueda `rg` de referencias sectoriales; se verificó que `TestUI` solo tiene ruta de desarrollo y que la categoría de mensajes sí participa en `message_costs.py`. No se ejecutaron tests porque no hubo cambios de código.

### 2026-11-10 — Acceso administrativo verificado e inventario de datos de prueba

**Qué:** el usuario confirmó que inició sesión en `/admin` con la contraseña establecida por recuperación y que los cuatro negocios existentes son de prueba. Se inventariaron los datos asociados antes de cualquier limpieza: 10 citas, 6 clientes, 158 eventos de canal procesados y Phone Number ID de WhatsApp en dos negocios. No se alteraron cuentas, negocios ni datos.

**Dónde:** consultas de solo lectura a Neon `platform_admin_sessions`, `password_resets`, `businesses`, `business_memberships` y tablas con `business_id`; backlog #16/#19 y T017/T033. Los correos de usuarios no se guardaron en el worklog.

**Por qué:** comprobar que el acceso inicial funciona y evitar que las métricas de la plataforma se interpreten como actividad comercial real cuando todavía reflejan pruebas.

**Verificación:** Neon muestra 1 recuperación de administrador usada y 1 sesión administrativa vigente; el usuario confirmó el acceso. Hay exactamente un propietario activo por cada uno de los 4 negocios. Las pruebas locales de recuperación cubrieron expiración y uso único. Se inspeccionaron visualmente los accesos de dueño y administrador en escritorio y móvil. La invitación de un nuevo dueño no se ha probado en producción porque aún no se ha indicado un correo nuevo de prueba.

---

### 2026-11-10 — Primer administrador creado y recuperación enviada desde la app

**Qué:** se creó de forma controlada la única cuenta inicial de plataforma con el correo confirmado por el usuario. La contraseña inicial fue aleatoria, no se mostró ni almacenó en archivos o logs; el usuario definirá la suya mediante el enlace de recuperación. Se solicitó el correo a través de `POST /api/auth/password-reset/request` en producción.

**Dónde:** Neon `platform_admins` y `password_resets`; backend Railway y Resend. El correo concreto y el enlace no se registran en este archivo.

**Por qué:** habilitar al dueño de la aplicación para entrar a `/admin` sin intercambiar contraseñas por el chat.

**Verificación:** bootstrap devolvió `created`; Neon tiene 1 administrador y 1 recuperación de administrador sin usar. La API respondió HTTP 200 y Resend informó `delivered` para el mensaje «Restablece tu contraseña de SmartBooking» generado desde la aplicación. La pantalla pública `/admin/login` se inspeccionó visualmente en producción. Falta que el usuario consuma el enlace y valide el acceso.

---

### 2026-11-10 — Aplicación 007 desplegada y rutas públicas corregidas

**Qué:** se publicó `main` con la fase 007. Railway y Vercel desplegaron el commit `99ca254`; se cambió `FRONTEND_BASE_URL` al dominio público `https://smartbooking.rafenixcore.com` y se añadió ese origen a `ALLOWED_ORIGINS` en Railway. La primera comprobación de navegación directa mostró 404 para `/admin`, `/invitation` y `/reset-password`; se añadió `frontend/vercel.json` con rewrite de SPA y se publicó el commit `8fc9ecf`.

**Dónde:** Git `main` y branch `007-platform-admin-access-ui`; Railway servicio backend `production`, Vercel proyecto `smartbookin-agent-ai` y `frontend/vercel.json`.

**Por qué:** habilitar los flujos reales desde correo, con URLs públicas accesibles y comunicación navegador–API. Las rutas de Vite necesitan el rewrite para abrirse directamente desde un enlace.

**Verificación:** Railway deployment `143bd235-2c7d-4fea-a376-ed412c2fab36` terminó `SUCCESS` en `8fc9ecf`; Vercel deployment `dpl_B2ofmopzWWGP31JtTeGLX7tZ91hn` terminó `READY` en el mismo commit y sirve el dominio público. `/admin`, `/invitation`, `/reset-password`, salud API y OpenAPI respondieron 200. El preflight CORS desde el dominio público respondió 200 con `access-control-allow-origin` correcto. Playwright abrió `/admin` y redirigió a `/admin/login`; `/register` redirigió a `/login`. El bootstrap y los correos iniciados desde la app siguen pendientes.

---

### 2026-11-10 — Migración 007 aplicada en Neon production

**Qué:** se aplicaron `7c9d2e4f6a10`, `a6e1c9b4d270`, `b7c2f3e4d590` y `c8e3d4f5a601` a Neon `neondb`. Antes se creó un respaldo privado con `pg_dump` 18; se restauró íntegramente en PostgreSQL 18 desechable. El archivo temporal de recuperación quedó en `/tmp/smartbooking-neon-pre007-20261110/neondb.dump` (modo 600, SHA-256 `c354f1620e3ea45dfda90a38ef0e665a56cedcd9702bc740e0bb7ebd1884758d`). No contiene secretos de conexión, pero sí datos de producción: mantener privado y eliminar tras cerrar la ventana de recuperación.

**Dónde:** Neon proyecto `smartbooking`, branch `production`, BD `neondb`; respaldo local temporal fuera del repositorio. Railway solo proporcionó la conexión existente mediante `railway run`; todavía no se desplegó código nuevo.

**Por qué:** habilitar el esquema para acceso por invitación, recuperación y `/admin` conservando las cuentas actuales.

**Verificación:** antes: revisión `f5b6ae5f0595`, 6 dueños, 4 negocios. El respaldo restaurado mostró los mismos conteos y revisión. Después: `c8e3d4f5a601`, 6 dueños, 4 negocios, 4 membresías `owner`, 0 negocios huérfanos y 0 administradores. Migración y consultas terminaron sin errores.

---

### 2026-11-09 — Branch publicado; migración de producción pendiente

**Qué:** se publicó el branch `007-platform-admin-access-ui` con el commit `8ab8d03`; la aplicación no se desplegó y la base Neon no se modificó. El preflight local pasó: frontend lint/build, Vitest 47/47, Playwright 4/4 y backend 440 aprobadas/79 omitidas por requerir `TEST_DATABASE_URL`. Se identificó que el MCP de Neon no está disponible y que la configuración local apunta a una base no productiva. El acceso al equipo Vercel aún requiere autorización.

**Dónde:** Git `origin/007-platform-admin-access-ui`; actualización de estado en este backlog. Servicios Railway/Vercel/Neon sin cambios en este paso.

**Por qué:** dejar el trabajo versionado y verificado, sin tocar producción antes de aplicar el esquema de base de datos de forma segura y con el usuario en Sol, como solicitó.

**Verificación:** `git push` terminó correctamente; pruebas y `git diff --check` aprobados. No se creó PR porque GitHub MCP/CLI no tiene permiso de escritura disponible. Próximo bloqueo operativo: acceso Neon seguro y autorización de equipo Vercel; no ejecutar `alembic upgrade` en producción antes de que el usuario cambie a Sol.

---

### 2026-11-09 — Preflight local antes de migrar Neon

**Qué:** se actualizó la lista de requisitos con decisiones ya acordadas, se repararon expectativas de tests obsoletas para el acceso por invitación y onboarding, y se redactaron correos/datos de acceso de demo en el histórico del worklog antes de publicarlo.

**Dónde:** `specs/007-platform-admin-access-ui/checklists/requirements.md`, `quickstart.md`, `plan.md`, `tasks.md`, `frontend/e2e/login.spec.ts`, `frontend/src/pages/Login.test.tsx`, `frontend/src/components/layouts/DashboardLayout.test.tsx`, `backend/api-backend/tests/test_business_mvp_limit.py`, `test_business_whatsapp_fields.py` y `docs/WORKLOG.md`.

**Por qué:** preparar un cambio publicable que refleje el comportamiento acordado, mantenga el worklog libre de credenciales históricas y verifique la UI antes del cambio de esquema de producción.

**Verificación:** frontend lint y build aprobados (0 errores, 20 avisos existentes); Vitest 47/47; Playwright E2E 4/4; backend-all 440 aprobadas y 79 omitidas por requerir PostgreSQL local. `alembic heads` muestra una sola cabeza `c8e3d4f5a601`; `git diff --check` aprobado. Las pruebas de DB ya se habían ejecutado en PostgreSQL local desechable según #18, pero en este preflight se omitieron. No se aplicó ninguna migración a Neon ni se desplegó la UI.

---

### 2026-11-09 — Configuración de correo transaccional en Railway

**Qué:** se creó en Resend una clave con permiso `sending_access` restringida a `rafenixcore.com`, se configuró en Railway junto con el remitente `SmartBooking <[correo omitido]>` y se envió un correo de prueba al destinatario indicado por el usuario. El secreto no se guardó en el repositorio ni en este worklog.

**Dónde:** dominio Resend `rafenixcore.com`; variables `RESEND_API_KEY` y `RESEND_FROM_EMAIL` del backend Railway `production`; procedimiento actualizado en `docs/ADMIN_OPERATIONS.md`; estado actualizado en `specs/007-platform-admin-access-ui/tasks.md`.

**Por qué:** habilitar invitaciones y recuperación de contraseña con el dominio corporativo verificado.

**Verificación:** Railway creó un redeploy que terminó `SUCCESS`; Resend confirmó el mensaje de prueba como `delivered`. El dominio ya estaba verificado y habilitado, por lo que no se cambió DNS. Cloudflare MCP no está disponible. La prueba fue directa desde Resend; falta recorrer invitación y recuperación generadas desde la aplicación y probar un enlace vencido. No se verificaron las migraciones de esta rama en Neon ni se declaró el despliegue completo.

---

### 2026-11-09 — T017/T033/T034: verificación de preparación de correo

**Qué:** revisión inicial de solo lectura: Resend presenta `rafenixcore.com` verificado y habilitado; Railway `production` aún no tenía `RESEND_API_KEY` ni `RESEND_FROM_EMAIL`. La configuración y prueba posterior se registran en la entrada del 2026-11-09. No hay herramienta MCP de Cloudflare conectada en esta sesión.

**Dónde:** consultas de solo lectura a Resend y Railway; `specs/007-platform-admin-access-ui/tasks.md`, `quickstart.md` y `docs/ADMIN_OPERATIONS.md` actualizados con el estado observado.

**Por qué:** separar la verificación del dominio de la entrega efectiva y no declarar completo el flujo antes de comprobar un correo real y el enlace vencido.

**Verificación:** se comprobaron el estado del dominio y los nombres de variables ausentes. En ese momento no se leyeron valores secretos ni se enviaron correos o cambiaron variables; ver el cierre posterior arriba.

---

### 2026-11-09 — #18: correcciones R1–R6 de seguridad y consistencia

**Qué:** se corrigió el alta para crear la membresía dueña en la misma transacción; el reenvío de invitaciones ahora devuelve conflicto de dominio ante otra pendiente o cuenta ya creada; los eventos de Meta se atribuyen con bloqueo transaccional por ID y orden estable en callbacks múltiples; logout revoca accesos de dueño además de refresh; se retiró el enlace de verificación de logs; y el login de `/admin` limita fallos a 5/correo y 20/IP por hora con contadores persistentes y hashes HMAC. El usuario confirmó el límite de administración.

**Dónde:** `backend/api-backend/app/api/businesses.py`, `auth.py`, `platform_auth.py`, `app/core/dependencies.py`, `app/models.py`, servicios `owner_invitations.py`, `message_ledger.py`, `email_service.py`, `platform_login_limits.py`, migraciones `b7c2f3e4d590` y `c8e3d4f5a601`, `scripts/bootstrap_admin.py` y pruebas enfocadas. La regla y operación se actualizaron en `specs/007-platform-admin-access-ui/` y `docs/ADMIN_OPERATIONS.md`.

**Por qué:** T035 detectó ausencia de relación de dueño, errores 500 en reenvío, doble atribución de gasto bajo carrera, accesos válidos tras logout, exposición de tokens en logs y límites administrativos no persistentes. El orden estable de locks evita el interbloqueo observado con callbacks inversos.

**Verificación:** las cinco pruebas de reproducción iniciales fallaron antes del cambio y pasaron después. La regresión enfocada tuvo 55 aprobadas y un fallo del test nuevo por conexión global ligada a otro ciclo de eventos; ajustado el test, los dos casos afectados aprobaron. Luego aprobaron 13 pruebas de mensajería, 5 de autenticación administrativa/logs, 8 de migración/bootstrap con 20 subpruebas y 2 de paridad ORM con 10 subpruebas. `alembic heads` mostró solo `c8e3d4f5a601`; `git diff --check` aprobó. Se usaron y eliminaron tres bases PostgreSQL locales desechables; el servidor local quedó detenido. No se modificó Neon ni producción. Restan T017/T033/T034 antes del despliegue.

---

### 2026-11-09 — T035: revisión final y ajustes de interfaz

**Qué:** se revisaron seguridad, privacidad, migraciones, atribución de mensajes y condiciones de despliegue. Se documentaron seis hallazgos R1–R6; R1–R5 requieren corrección y R6 una decisión antes de publicar. En la UI se aplicó Turno a invitación/recuperación, se añadió mostrar/ocultar contraseña y se ofreció acceso a `/admin` tras restablecerla.

**Dónde:** `specs/007-platform-admin-access-ui/security-review.md`, `spec.md`, `plan.md`, `tasks.md`, `ui-review.md` y `quickstart.md`; `frontend/src/components/ui/Input.tsx`, `frontend/src/pages/AcceptInvitation.tsx`, `ForgotPassword.tsx` y `ResetPassword.tsx`. El seguimiento de correcciones queda en backlog #18.

**Por qué:** la revisión detectó brechas de consistencia, concurrencia y revocación que impiden considerar lista la publicación; las pantallas de acceso necesitaban la misma identidad y claridad que el resto del producto.

**Verificación:** `alembic heads` mostró una sola revisión final (`a6e1c9b4d270`); `npm run build`, ESLint de los archivos modificados y `git diff --check` aprobaron. No se ejecutaron nuevas pruebas de backend ni se cambió producción. La revisión automática rechazó dos intentos de crear una base PostgreSQL local desechable para esas pruebas porque no había autorización explícita del usuario; el servidor local iniciado se detuvo. Las correcciones sensibles quedan pendientes de pruebas enfocadas.

---

### 2026-11-09 — T034: revisión de preparación de correo y dominio (pendiente)

**Qué:** Resend confirma `rafenixcore.com` verificado y con envío habilitado. La lectura de variables del servicio backend `production` no mostró `RESEND_API_KEY` ni `RESEND_FROM_EMAIL`; no se eligió una dirección remitente. No está disponible un MCP de Cloudflare en esta sesión. Se documentó el estado y la dependencia para entrega real.

**Dónde:** verificación de solo lectura mediante MCP de Resend/Railway; estado y pasos pendientes en `docs/ADMIN_OPERATIONS.md` y `specs/007-platform-admin-access-ui/tasks.md`.

**Por qué:** la plantilla en código no prueba que Resend acepte y entregue el mensaje; falta configurar un remitente y clave válidos en un entorno autorizado.

**Verificación:** estado del dominio y sus registros marcados verificados por Resend; las variables no aparecieron en el backend Railway consultado. No se intentó enviar un correo ni se modificó DNS o producción. T034 y T017 siguen pendientes hasta tener remitente/clave y realizar una entrega controlada.

---

### 2026-11-09 — T033: verificación frontend y revisión del recorrido (parcial)

**Qué:** se ejecutó `./scripts/verify-mvp.sh frontend`: lint completo y build Vite pasaron. La revisión de `quickstart.md` identificó que los recorridos de invitación y recuperación necesitan entrega real de correo, todavía pendiente en T017/T034.

**Dónde:** `scripts/verify-mvp.sh`, `specs/007-platform-admin-access-ui/quickstart.md` y salida de build/lint.

**Por qué:** validar el conjunto frontend y registrar las partes que requieren un entorno funcional antes de completar la aceptación integral.

**Verificación:** comando terminó con exit code 0; ESLint reportó 0 errores y 20 avisos existentes; build aprobado. No se ejecutaron pruebas automatizadas ni recorrido visual/manual. T033 permanece pendiente del walkthrough funcional cuando el correo esté configurado.

---

### 2026-11-09 — T032: precisión de métricas del dashboard del negocio

**Qué:** se cambió «Ingresos» por «Valor de citas», dejando explícito que el cálculo suma las tarifas configuradas de citas confirmadas/completadas y no equivale a pagos recibidos. La proporción semanal explica qué estados componen el numerador. «Nuevos clientes» ahora indica personas distintas con citas registradas en el mes. Los servicios populares muestran el periodo y el significado de conteos/valores.

**Dónde:** `frontend/src/pages/Dashboard.tsx`, contrastado con `backend/api-backend/app/api/dashboard.py` y los códigos de estado de citas.

**Por qué:** las fórmulas actuales no consultan cobros ni la fecha de creación del cliente; los rótulos deben describir los datos realmente calculados.

**Verificación:** build Vite y ESLint sobre `Dashboard.tsx` sin errores; revisión estática de filtros y fórmulas en backend; no se ejecutaron pruebas automatizadas.

---

### 2026-11-09 — T031: identidad Turno aplicada a UI y correo

**Qué:** se integró el símbolo aprobado Turno como favicon y marca en acceso, navegación del negocio, panel de plataforma y reserva pública. Se actualizaron título, descripción y color del navegador. Los correos de invitación, recuperación y verificación comparten el wordmark SmartBooking/Rafenixcore y los colores de marca; las plantillas no dependen de una imagen remota.

**Dónde:** `frontend/public/smartbooking-turno.svg`, `frontend/index.html`, `frontend/src/components/BrandMark.tsx`, componentes/páginas de login y navegación, y `backend/api-backend/app/services/email_service.py`. Se retiró `frontend/public/vite.svg`.

**Por qué:** aplicar la elección explícita del usuario y retirar la identidad de plantilla antes de comercializar el flujo de acceso.

**Verificación:** build Vite aprobado; ESLint completo terminó sin errores (20 avisos en otras partes del frontend); `git diff --check` aprobado. No se ejecutaron pruebas automatizadas ni envío real de correo. La compilación sintáctica Python no se verificó porque `python` no está instalado en el entorno.

---

### 2026-11-09 — T028: selección de propuesta Turno

**Qué:** el usuario eligió la propuesta 1, **Turno**, de la lámina de identidad. Se registró como selección aprobada para SmartBooking.

**Dónde:** `specs/007-platform-admin-access-ui/ui-review.md`, `tasks.md` y `plan.md`.

**Por qué:** determinar la identidad a integrar en favicon, interfaz y plantillas de correo.

**Verificación:** selección explícita del usuario en conversación el 2026-11-09.

---

### 2026-11-09 — T030: limpieza del flujo de acceso y alta

**Qué:** se simplificó el login, se quitó el timestamp de build y se mantuvo clara la invitación como vía de acceso. La primera cita ya no se presenta como prueba; la información del negocio y la integración de Telegram tienen etiquetas más precisas; se retiró la mención confusa a una «bandeja de prueba» en invitaciones. La reserva pública y pies de pantalla usan el nombre SmartBooking/Rafenixcore.

**Dónde:** `frontend/src/pages/Login.tsx`, `BusinessOnboarding.tsx`, `Dashboard.tsx`, `platform/AdminInvitations.tsx`, `components/layouts/PublicBookingLayout.tsx`.

**Por qué:** preparar una experiencia comercial clara que no exponga elementos de desarrollo ni dé por hecho que una integración ya está activa.

**Verificación:** el build Vite terminó correctamente. No se ejecutaron pruebas automatizadas por instrucción del desarrollador.

---

### 2026-11-09 — T029: consistencia de campos y tokens de UI

**Qué:** los campos de texto y selección comparten altura de 44 px, radio, borde, foco visible y jerarquía de etiqueta. Las etiquetas de Select quedan asociadas al control y los errores se anuncian; se incorporaron tokens semánticos provisionales para futuras decisiones de marca.

**Dónde:** `frontend/src/index.css`, `frontend/src/components/ui/Input.tsx`, `Select.tsx`, y uso de `Select` en `platform/AdminBusinesses.tsx` y `AdminInvitations.tsx`.

**Por qué:** reducir diferencias visuales y mejorar teclado y lector de pantalla en formularios de acceso y administración.

**Verificación:** build Vite aprobado y ESLint en los archivos modificados sin errores; cinco avisos preexistentes: `any` en alta y tres en `api.ts`, además de una dependencia faltante en el hook del dashboard. No se ejecutaron pruebas automatizadas por instrucción del desarrollador.

---

### 2026-11-09 — T028: propuestas de logo pendientes de elección

**Qué:** se preparó una lámina SVG con tres rutas visuales —Turno, Enlace y Ritmo—, cada una con variante clara y oscura y vista de símbolo reducido. La marca no se integró todavía: T031 depende de que el usuario elija una propuesta.

**Dónde:** `specs/007-platform-admin-access-ui/logo-proposals.svg` y `ui-review.md`.

**Por qué:** reemplazar los recursos genéricos con una identidad propia sin elegirla unilateralmente.

**Verificación:** revisión estructural de la lámina y descripción de conceptos; queda pendiente revisar la propuesta visual y elegir.

---

### 2026-11-09 — T027: inventario de pantallas y contenido comercial

**Qué:** se documentaron rutas de login, invitación, recuperación, alta, panel de negocio y administración; campos y textos sobrantes; favicon de Vite; inconsistencias de nombre, controles y marca; y mejoras recomendadas. Se anotó que `/test-ui` solo existe en desarrollo y que el inventario fue estático.

**Dónde:** `specs/007-platform-admin-access-ui/ui-review.md`.

**Por qué:** establecer el estado real de la UI antes de reemplazar contenido y activos de plantilla.

**Verificación:** cotejo de rutas, componentes, campos y recursos mediante lectura estática; sin capturas ni inspección de navegador.

---

### 2026-11-09 — T026: pantalla administrativa de métricas

**Qué:** se añadió `/admin/metrics` con selección inclusiva de periodo UTC (hasta 366 días), resumen global, desglose de estados, métricas paginadas por negocio y costos como conciliados, estimados o no disponibles. La pantalla muestra fuente, versiones de tarifa, cobertura, fórmulas y estados vacíos. En móvil, el detalle por negocio se presenta en tarjetas. El resumen `/admin` enlaza a esta pantalla.

**Dónde:** `frontend/src/pages/platform/Metrics.tsx`, `AdminLayout.tsx`, `AdminOverview.tsx`, `frontend/src/App.tsx`, `frontend/src/services/api.ts`, `frontend/src/types/platform.ts` y contrato de UI.

**Por qué:** US4 requiere que el administrador pueda interpretar actividad y costos sin confundir estimaciones con gasto real ni ocultar falta de cobertura.

**Verificación:** `npm run build` aprobado y ESLint sobre los archivos modificados sin errores (3 avisos `any` preexistentes en `api.ts`). `npx tsc --noEmit` continúa fallando en `TestUI.tsx` y `authStore.test.ts` por errores ajenos a los archivos modificados. No se ejecutaron pruebas automatizadas por instrucción del desarrollador.

---

### 2026-11-09 — T025: costos estimados, conciliación y métricas de mensajes

**Qué:** se implementó estimación solo con tarifa versionada, fuente, categoría/país y mensaje entregado; sin estos datos el importe queda no disponible. La conciliación exige evidencia y cobertura completa del periodo exacto; una conciliación parcial no se muestra como gasto global real. La API administrativa devuelve estados canónicos de WhatsApp, importe decimal como texto, fuente, versiones y cobertura por negocio/global. No se precargaron tarifas de Meta ni se creó importador de facturas. El campo país de los estados recibidos puede faltar, por lo que no se infiere el costo.

**Dónde:** `backend/api-backend/app/services/message_costs.py`, `app/api/platform_metrics.py`, pruebas `tests/test_message_costs.py` y `tests/test_platform_metrics.py`; contrato y modelo en `specs/007-platform-admin-access-ui/`.

**Por qué:** US4 y FR-013 requieren distinguir evidencia de entrega, estimación y gasto conciliado, sin inventar importes y con fuentes visibles para el administrador.

**Verificación:** seis pruebas del servicio partieron de error de importación; dos pruebas HTTP fallaron antes de integrar mensajería. Después aprobaron 69 pruebas de métricas/costos/ledger y regresiones de webhook, recordatorios y cliente WhatsApp en PostgreSQL local desechable. No se ejecutaron cambios externos ni despliegue.

---

### 2026-11-09 — T024: eventos y estados de WhatsApp persistentes

**Qué:** se guardan IDs salientes aceptados por Meta desde bot y recordatorios, y cada estado firmado recibido por webhook. Una fila por mensaje conserva el estado más fuerte sin retroceder; los estados individuales quedan como evidencia idempotente. Los números de Meta sin negocio o contradictorios con un mensaje ya atribuido no se asignan. No se guardan destinatarios, textos ni conversaciones. Si falla la bitácora después de un recordatorio aceptado, el flag de envío se conserva para evitar repetirlo; si falla la escritura de un estado, el webhook responde 503 para permitir reintento.

**Dónde:** `backend/api-backend/app/services/message_ledger.py`, `main.py`, `app/services/background_tasks.py`, pruebas `tests/test_message_ledger.py` y ajuste del fixture en `tests/test_webhook_endpoints_ci.py`.

**Por qué:** FR-013 y US4 requieren contabilidad por negocio basada en eventos persistidos, sin duplicar webhooks ni atribuir mensajes a otra cuenta.

**Verificación:** 10 pruebas enfocadas T024 aprobaron en PostgreSQL local desechable; el caso de conflicto entre negocios falló primero y luego aprobó. También aprobaron 49 pruebas existentes de recordatorios, webhook y cliente WhatsApp. Sin cambios externos ni despliegue.

### 2026-11-09 — T023: métricas de citas y clientes para la plataforma

**Qué:** se implementó un resumen global y filas paginadas por negocio para citas por estado y clientes distintos con registros de cita. Cada respuesta incluye periodo UTC, fórmula y tabla fuente. Se validan límites de fecha/página y se excluyen datos personales de clientes. La fórmula técnica cuenta registros de todos los estados, incluidas canceladas; no se etiqueta como «clientes nuevos».

**Dónde:** `backend/api-backend/app/api/platform_metrics.py`, montaje en `main.py`, pruebas `tests/test_platform_metrics.py` y contrato de `specs/007-platform-admin-access-ui/`.

**Por qué:** FR-012 exige métricas con periodo, definición y fuente, y US4 requiere cifras comparables con filas reales sin mezclar negocios.

**Verificación:** tras comprobar tres fallos esperados por ruta inexistente, las tres pruebas T022 revisadas aprobaron en PostgreSQL local desechable; cubren autorización, dos negocios, clientes repetidos, límite exacto del periodo, paginación, fecha inválida y privacidad. Sin cambios externos ni de producción.

### 2026-11-09 — T022: contrato de métricas administrativas preparado

**Qué:** se añadieron pruebas HTTP de autorización, conteos globales y por negocio, periodo semiabierto `[from, to)`, coincidencia con filas sembradas y paginación. Se documentó la propuesta de respuesta y se dejaron explícitamente pendientes de decisión el tratamiento de citas canceladas para contar clientes, los estados desconocidos y las citas sin cliente.

**Dónde:** `backend/api-backend/tests/test_platform_metrics.py`, `specs/007-platform-admin-access-ui/contracts/access-admin-ui.md` y `tasks.md`.

**Por qué:** T022 fija un contrato comprobable para citas/clientes antes de T023; las definiciones que no constan en la especificación no deben transformarse en reglas supuestas.

**Verificación:** las tres pruebas corrieron en PostgreSQL local desechable y fallaron como se esperaba porque `/api/platform/metrics` todavía responde 404; T023 implementará la ruta. Las pruebas sembraron dos negocios, varias citas y clientes repetidos para comparar los agregados con filas conocidas. Se requiere revisión Sol de este contrato antes de T023. Sin cambios externos ni de producción.

### 2026-11-09 — T021: panel administrativo `/admin`

**Qué:** se completaron acceso administrativo separado, sesión/renovación, shell adaptativo, resumen con conteos respaldados, listado y detalle de negocios, acciones de invitación y bitácora. El resumen deja claro que los costos de mensajes aún no están disponibles y que no muestra estimaciones como gasto real.

**Dónde:** `frontend/src/pages/platform/`, `frontend/src/store/platformAuthStore.ts`, `frontend/src/types/platform.ts`, cliente separado en `frontend/src/services/api.ts`, rutas en `frontend/src/App.tsx`; GET administrativo de detalle en `backend/api-backend/app/api/platform_businesses.py`, pruebas frontend/backend y `frontend/e2e/admin.spec.ts`.

**Por qué:** US3 requiere que el propietario gestione negocios e invitaciones en `/admin`, sin compartir sesión ni permisos con el panel del dueño y sin inventar métricas o costos.

**Verificación:** 5 pruebas de componentes pasaron; `npm run build` pasó; Playwright comprobó navegación en escritorio y móvil, estado vacío y ausencia de desbordamiento horizontal (2 pasaron). ESLint reportó cero errores y tres avisos `any` ya presentes en `api.ts`. Las 5 pruebas HTTP de negocios/detalle habían pasado en PostgreSQL local desechable. No se desplegó ni se modificó producción.

### 2026-11-09 — T020: bitácora administrativa consultable

**Qué:** se centralizó la creación de eventos con actor, acción, entidad y resultado, sin aceptar cuerpos de solicitud ni detalles personales. El listado paginado de auditoría exige una sesión administrativa vigente y omite el campo interno `details`; las invitaciones existentes usan el mismo servicio. Suspender/reactivar registra `success`, repetir un estado `unchanged` y usar un ID inexistente `not_found`.

**Dónde:** `backend/api-backend/app/services/admin_audit.py`, `app/api/platform_audit.py`, `app/services/owner_invitations.py`, montaje en `main.py`, pruebas `tests/test_platform_businesses.py`, contrato en `specs/007-platform-admin-access-ui/contracts/access-admin-ui.md` y runbook `docs/ADMIN_OPERATIONS.md`.

**Por qué:** FR-011 exige rastrear acciones sensibles y restringir la lectura de la bitácora a la plataforma, sin exponer secretos ni datos innecesarios.

**Verificación:** las 5 pruebas de gestión/auditoría y las 19 de invitaciones aprobaron en PostgreSQL 16 local desechable. `compileall` y `git diff --check` aprobaron. No se tocó Neon ni producción.

### 2026-11-09 — T019: listado y suspensión/reactivación de negocios

**Qué:** se añadieron listado global paginado con filtros de estado y búsqueda por nombre/correo del dueño, y acciones para suspender/reactivar `Business.is_active` bajo bloqueo de fila. Las rutas exigen administrador; el dueño conserva identidad pero pierde acceso operativo al negocio suspendido incluso con una sesión anterior. El listado devuelve solo los campos necesarios para la gestión, sin teléfono ni clientes.

**Dónde:** `backend/api-backend/app/api/platform_businesses.py`, montaje en `main.py`, `tests/test_platform_businesses.py`, contrato y runbook de administración.

**Por qué:** FR-009/010 y US3 requieren gestionar cuentas de negocio sin borrar historial, mantener aislamiento de permisos y permitir entender el estado de incorporación.

**Verificación:** 5 pruebas HTTP aprobaron en PostgreSQL 16 local desechable: acceso público/dueño denegado, vista global, paginación, filtros, bloqueo de operación, reactivación, auditoría, reintento idempotente e ID ausente. `compileall` y `git diff --check` aprobaron. Sin despliegue ni cambios externos.

### 2026-11-09 — T018: pruebas de contrato de administración de negocios (revisadas)

**Qué:** se escribieron pruebas HTTP para rechazar acceso público y de dueño al listado/acciones de plataforma, y para verificar suspensión, bloqueo operativo con sesión previa, reactivación, conservación del negocio y auditoría atribuida al administrador. Solo se añadieron pruebas; no se implementó ni cambió el estado de ninguna cuenta.

**Dónde:** `backend/api-backend/tests/test_platform_businesses.py`; asignación y estado en `specs/007-platform-admin-access-ui/tasks.md` y `plan.md`.

**Por qué:** fijar los casos de autorización y trazabilidad antes de T019, cuya implementación requiere revisión Sol de estas expectativas.

**Verificación:** Sol amplió los casos de listado, filtros, privacidad mínima, reintento e ID inexistente. Inició PostgreSQL 16 local desechable y confirmó 3 fallos esperados por rutas ausentes; después de T019–T020 pasaron 5 pruebas. El contrato quedó revisado antes de implementar las rutas. Sin cambios en producción.

### 2026-11-09 — T017: pantallas y plantilla de recuperación (entrega pendiente)

**Qué:** se añadieron solicitud y cambio de contraseña con respuestas neutrales, manejo de límite 429, enlace de recuperación desde login, rutas públicas y cliente API. La pantalla retira el token del fragmento de URL antes de enviarlo únicamente en el cuerpo POST; ofrece solicitar otro enlace si es inválido/vencido. La plantilla Resend ahora tiene versiones HTML responsive y texto, indica vigencia de una hora y uso único, y escapa el enlace/categoría.

**Dónde:** `frontend/src/pages/ForgotPassword.tsx`, `ResetPassword.tsx`, `PasswordRecovery.test.tsx`, `Login.tsx`, `App.tsx`, `services/api.ts`; `backend/api-backend/app/services/email_service.py` y `tests/test_password_reset_email.py`. Estado en `specs/007-platform-admin-access-ui/`.

**Por qué:** completar el flujo de recuperación confirmado en T016 y hacerlo entendible sin filtrar si existe la cuenta.

**Verificación:** pasaron 7 pruebas de frontend enfocadas, `npm run build`, ESLint (cero errores; avisos existentes en otros archivos), prueba aislada de plantilla Resend simulada, `compileall` y `git diff --check`. La comprobación TypeScript completa sigue reportando errores preexistentes en `TestUI.tsx` y `authStore.test.ts`. Las 11 pruebas de contrato de T016 se omitieron por faltar `TEST_DATABASE_URL`. Se consultó Resend en modo lectura y `rafenixcore.com` figura verificado con envío habilitado; no se envió un correo real: la app no tiene remitente/clave de entorno configurados y no se indicó destinatario de prueba. Sin cambios en DNS, Resend, Railway, Neon ni producción.

### 2026-11-09 — T016: recuperación de contraseña para dueño y plataforma

**Qué:** se añadieron las rutas públicas de solicitud neutral y confirmación de contraseña. El enlace dura una hora y es de un solo uso; los límites confirmados son 5 solicitudes por correo y 20 por IP cada hora. Los contadores se guardan en PostgreSQL con HMAC de correo/IP, para que sobrevivan reinicios y no conserven esos datos en claro. El correo usa Resend con token en el fragmento de la URL; la entrega se programa después de responder y los errores del proveedor se registran sin correo, token ni enlace. Confirmar el reset cambia el hash de contraseña, consume todos los enlaces pendientes de la cuenta y revoca refresh tokens o sesiones de plataforma. Los JWT de dueño anteriores se rechazan por fecha de emisión; login y refresh se serializan con el reset para evitar reemitir sesiones con la contraseña antigua.

**Dónde:** `backend/api-backend/app/api/password_reset.py`, `main.py`, `app/services/password_reset_service.py`, `email_service.py`, `refresh_token_service.py`, `app/core/security.py`, `dependencies.py`, `app/api/auth.py`, `platform_auth.py`, modelo y migración `a6e1c9b4d270_password_reset_attempts.py`, `scripts/bootstrap_admin.py`; pruebas de recuperación, migración, modelo y compatibilidad. Se actualizaron `specs/007-platform-admin-access-ui/`, `.env.example` y `docs/ADMIN_OPERATIONS.md`.

**Por qué:** FR-007/008 y la decisión del usuario del 2026-11-09 exigen un enlace de una hora, respuesta sin enumerar cuentas, límites reales de 5/20 y cierre de sesiones anteriores. El contador en memoria perdía la ventana al reiniciar el proceso, por lo que se reemplazó por una tabla persistente. Se actualizó el bootstrap porque exige exactamente la revisión Alembic vigente.

**Verificación:** las nueve pruebas revisadas de T015 fallaron primero con 404; después pasaron 11 pruebas enfocadas de recuperación, incluidos fallo de proveedor simulado, límites exactos, token vencido/usado, dos confirmaciones concurrentes, enlaces pendientes, JWT legado y sesiones. Pasaron 8 pruebas de aislamiento, 19 de invitación, 2 del flujo de plataforma, 11 unitarias de auth/tokens, 2 de paridad ORM (9 subpruebas), 1 de upgrade/downgrade (18 subpruebas) y 7 de bootstrap en PostgreSQL local desechable. Una regresión de refresh en cuenta suspendida apareció al serializar sesiones y se corrigió antes de cerrar. No se envió correo real, no se tocaron variables externas ni producción. T017 completará plantilla/pantallas y prueba de entrega real.

### 2026-11-09 — T015: pruebas de contrato para recuperar contraseña

**Qué:** se añadieron seis pruebas HTTP y de persistencia para respuesta neutral ante cuenta existente/desconocida (dueño y administrador), límite de solicitudes, token vencido, uso único y revocación de sesiones de ambos tipos. La prueba de expiración altera directamente la fecha del token, sin fijar la duración comercial del enlace.

**Dónde:** `backend/api-backend/tests/test_password_reset.py`; estado de tareas en `specs/007-platform-admin-access-ui/tasks.md`.

**Por qué:** T016 implementará recuperación para dueños y administradores; estas pruebas fijan el contrato de privacidad y evitan reutilizar tokens o conservar sesiones después de cambiar la contraseña.

**Verificación:** ejecutada contra PostgreSQL 16 local desechable y migrada a `head`; las seis fallaron como se esperaba porque `POST /api/auth/password-reset/request` y `/confirm` todavía no existen (404). La suite no envía correo. No se modificó código de autenticación ni producción. La política exacta de frecuencia queda representada por una prueba que espera throttling antes de 100 solicitudes; el contrato aún no fija umbral operativo.

### 2026-11-09 — T014: cierre del registro público de dueños

**Qué:** se eliminó `POST /api/auth/register` y el formulario de alta pública. La ruta antigua `/register` redirige a `/login`, donde ya no se ofrece registrarse ni se publican credenciales demo. Se retiraron el método y tipos cliente exclusivos del registro; la verificación de correo legada permanece para cuentas anteriores. Las altas nuevas siguen el flujo de invitación del administrador.

**Dónde:** `backend/api-backend/app/api/auth.py`, `app/api/owners.py`, `app/schemas/__init__.py`, `tests/test_owner_invitations.py`; `frontend/src/App.tsx`, `pages/Login.tsx`, `pages/Register.tsx` (eliminado), `pages/Login.test.tsx`, `services/api.ts`, `types/index.ts`; estado del plan en `specs/007-platform-admin-access-ui/`.

**Por qué:** FR-001 exige que solo una invitación administrativa cree dueños; el endpoint anterior permitía eludir esa regla y el login anunciaba un registro público con datos de demostración.

**Verificación:** la prueba nueva falló antes del cambio porque el registro devolvía 200; después `POST /api/auth/register` devolvió 404 sin crear cuenta y una cuenta existente inició sesión. Pasaron 19 pruebas de invitación/acceso en PostgreSQL local desechable y 39 pruebas frontend; el build Vite pasó. ESLint de archivos afectados terminó con 0 errores y 4 advertencias preexistentes en `api.ts`/`types/index.ts`; `git diff --check` pasó. Una ejecución frontend concurrente con el build tuvo un fallo temporal en una prueba de onboarding; su ejecución aislada y la repetición de la suite completa pasaron. No se desplegó ni se modificó producción.

### 2026-11-09 — T011–T013: envío de invitaciones, aceptación y alta reanudable

**Qué:** T011 integra correo transaccional de invitación por API HTTP de Resend, con versión HTML/texto, errores visibles en `delivery_status`, estado `sent` solo cuando Resend acepta la petición y sin registrar token, URL ni correo. El enlace usa fragmento `#token=...`; la SPA lo limpia de la barra y envía el token a `POST /api/auth/invitations/preview` en el cuerpo, para evitar incluirlo en la ruta HTTP. T012 añade la pantalla que muestra el correo fijado, solicita contraseña y confirmación, maneja enlace inválido y evita envíos duplicados. T013 detecta negocios incompletos, permite reanudar/guardar el perfil, oculta la navegación operativa hasta completar y deja disponible cerrar sesión. `BusinessOut` ahora expone `onboarding_completed_at` para decidir el estado de la pantalla.

**Dónde:** `backend/api-backend/app/services/email_service.py`, `app/config.py`, `.env.example`, `app/api/platform_invitations.py`, `app/api/auth.py`, `app/services/owner_invitations.py`, `app/schemas/__init__.py`; `frontend/src/pages/AcceptInvitation.tsx`, `BusinessOnboarding.tsx`, `DashboardLayout.tsx`, `App.tsx`, `services/api.ts`, `types/index.ts` y `components/ui/Input.tsx`. Contrato, recorrido y runbook actualizados; pruebas backend/frontend añadidas.

**Por qué:** completar la invitación acordada con correo fijado y aceptación con contraseña, exponer los fallos del proveedor para que no parezcan correos enviados, y cumplir el requisito de bloquear el panel hasta terminar el alta incluso para negocios parciales preexistentes. El estado `sent` no afirma entrega a la bandeja.

**Verificación:** Resend confirmó en consulta de solo lectura que `rafenixcore.com` está verificado y habilitado para envío. No se eligió ni configuró una dirección remitente y no se envió correo real. Pasaron 18 pruebas de invitación, 29 pruebas combinadas de invitación/autenticación y 8 pruebas de aislamiento ejecutadas por separado; el conjunto frontend completo pasó 38 pruebas. El build Vite y `compileall` pasaron; Playwright mostró la pantalla en 390×844 y 1440×900, token fuera de la URL al terminar la carga. `git diff --check` pasó. Al combinar también la suite de aislamiento con otras suites en el mismo proceso, una prueba falló por reutilización de conexión async entre event loops; aislada pasó. No se tocaron DNS, variables de Railway, Neon ni producción.

### 2026-11-09 — T010: servicio y rutas de invitación de dueños

**Qué:** se implementaron creación/listado paginado, reenvío, revocación y aceptación de invitaciones. La vigencia confirmada por el usuario es 72 horas; reenvío rota el token y reinicia el plazo. El token se guarda como hash y nunca se devuelve por API. La aceptación fija el correo invitado, crea un dueño activo/verificado sin nombre y consume el token atómicamente; el login acepta ese perfil incompleto para que pueda completar el alta. Se auditan creación, reenvío y revocación. El listado marca invitaciones vencidas y permite filtrarlas.

**Dónde:** `backend/api-backend/app/services/owner_invitations.py`, `app/api/platform_invitations.py`, ruta pública en `app/api/auth.py`, montaje en `main.py`, esquemas en `app/schemas/__init__.py`, respuesta de dueño incompleto en el mismo esquema y pruebas en `tests/test_owner_invitations.py`. Contrato de acceso y runbook actualizados en `specs/007-platform-admin-access-ui/` y `docs/ADMIN_OPERATIONS.md`.

**Por qué:** FR-003/004/007 y US1 requieren invitar por correo fijado, consumir un enlace una sola vez, invalidarlo al reenviar/revocar y evitar dobles altas concurrentes. La revisión Sol de T009 confirmó la interfaz de servicio usada por las pruebas. T011 aún debe conectar la entrega por Resend; hasta entonces las rutas dejan `delivery_status=pending` y no son un flujo de invitación utilizable para negocio.

**Verificación:** el nuevo caso de reemitir una invitación cuyo estado seguía `pending` pero cuyo plazo ya expiró falló inicialmente; tras corregir la transición a `expired`, pasaron 12 pruebas de invitación y 23 combinadas con autenticación en PostgreSQL 16 local desechable. Cubren hash, vigencia, reenvío, revocación, duplicados, aceptación única/concurrente, separación de roles, auditoría y login posterior. No se envió correo, no se creó cuenta en Neon y no se desplegó.

### 2026-11-09 — T009: pruebas del servicio de invitaciones

**Qué:** se añadieron ocho pruebas PostgreSQL para normalización de correo, hash y unicidad del token, rechazo de correo duplicado o ya registrado, reenvío que invalida el enlace anterior, revocación y reemisión, vencimiento, aceptación de un solo uso y carrera de dos aceptaciones simultáneas.

**Dónde:** `backend/api-backend/tests/test_owner_invitations.py` y estado/dependencias en `specs/007-platform-admin-access-ui/tasks.md`, `plan.md` y `spec.md`. No se creó el servicio ni rutas de invitación.

**Por qué:** fijar el contrato de seguridad y concurrencia antes de T010; conforme a la asignación, Sol debe revisar la interfaz del servicio expresada en los tests antes de implementarla.

**Verificación:** las ocho pruebas fallan de forma esperada por falta de `app.services.owner_invitations`. Se ejecutaron contra PostgreSQL 16 local desechable; no se modificó producción. Los tests asumen las funciones `create_invitation`, `resend_invitation`, `revoke_invitation`, `accept_invitation` y la excepción `InvitationError`; revisar ese contrato antes de T010.

### 2026-11-09 — T008: permisos operativos por dueño y negocio

**Qué:** se exige dueño activo en cada solicitud, inicio y renovación de sesión; el refresh de un dueño suspendido se consume sin emitir otro. Las rutas de servicios, clientes, citas, agenda y métricas comprueban propiedad por `business_id`, negocio activo y alta completada. Se protegieron las rutas de activación Telegram. El alta de negocio valida nombre/teléfono, marca el alta completa y serializa creaciones simultáneas; el dueño no puede cambiar `is_active` ni reactivar un negocio suspendido. Las rutas de lectura del negocio permiten reanudar un alta incompleta, pero rechazan un negocio suspendido.

**Dónde:** guards en `backend/api-backend/app/core/dependencies.py`; rutas en `app/api/{auth,businesses,services,customers,appointments,schedules,dashboard}.py`; renovación en `app/services/refresh_token_service.py`; pruebas en `tests/test_tenant_access_guards.py` y fixture existente en `tests/test_business_whatsapp_fields.py`; estado en `specs/007-platform-admin-access-ui/` y runbook en `docs/ADMIN_OPERATIONS.md`.

**Por qué:** FR-005 y FR-009 exigen impedir acceso operativo antes del alta, tras suspensión y entre negocios, incluso con JWT emitidos antes del cambio. Las rutas REST de creación de clientes/citas y lectura de servicios estaban abiertas sin autenticación; ahora exigen dueño del negocio. Los bots de WhatsApp y Telegram usan servicios internos, no esas rutas REST.

**Verificación:** seis pruebas HTTP iniciales fallaron por las brechas esperadas; otra prueba detectó renovación residual de refresh suspendido. Tras corregirlo, 30 pruebas enfocadas pasaron en PostgreSQL 16 local desechable; `./scripts/verify-mvp.sh backend-api` aprobó 39 y `backend-all` aprobó 435 (19 omitidas porque esa ejecución no recibió `TEST_DATABASE_URL`). Compilación Python y `git diff --check` sin errores. No se modificaron servicios externos ni producción. **Compatibilidad:** clientes externos que usaran las rutas REST antes públicas necesitarán autenticación de dueño; verificar consumidores externos antes de despliegue.

### 2026-11-09 — T007: bootstrap controlado del primer administrador

**Qué:** se añadió un comando de terminal que crea la primera cuenta de plataforma, pide una contraseña oculta y exige la revisión Alembic esperada. Repetirlo con el mismo correo no duplica ni cambia la contraseña; otro correo o una cuenta inactiva se rechazan. Un bloqueo transaccional de PostgreSQL serializa intentos simultáneos.

**Dónde:** `backend/api-backend/scripts/bootstrap_admin.py`, pruebas en `backend/api-backend/tests/test_bootstrap_admin.py`, procedimiento en `docs/ADMIN_OPERATIONS.md`, estado en `specs/007-platform-admin-access-ui/tasks.md` y `plan.md`. Sin cambios en servicios externos.

**Por qué:** FR-002 requiere crear la identidad inicial por un procedimiento controlado y sin registro público; la repetición o dos ejecuciones simultáneas no deben producir administradores adicionales ni revelar secretos.

**Verificación:** la prueba de CLI falló primero por ausencia del comando. Tras implementarlo, 7 pruebas enfocadas pasaron en una base PostgreSQL 16 local desechable: idempotencia, contraseña preservada, rechazo de un segundo correo, inactividad, concurrencia, límites de contraseña y salida sin secreto. No se creó cuenta en Neon ni se aplicó la migración a producción. T008 permanece pendiente.

### 2026-11-09 — Revisada asignación de tareas entre Luna y Sol

**Qué:** T009, T015 y T018 (pruebas previas), T022 (definiciones y pruebas) y T013 (solo UI, después del bloqueo de backend T008) pasaron de high a medium/Luna. Las implementaciones de invitación, recuperación, permisos, métricas con acceso global, mensajería, costos y bootstrap siguen en high/Sol. Sol revisará las pruebas de Luna antes de T010/T016/T019/T023 y hará una revisión integral de su trabajo en T035, como pidió el usuario.

**Dónde:** clasificación y dependencias en `specs/007-platform-admin-access-ui/tasks.md`, nota de ejecución en `plan.md` y backlog #16. Sin cambios de código ni infraestructura.

**Por qué:** aprovechar Luna en trabajo preparatorio y de interfaz, manteniendo decisiones de seguridad, aislamiento, concurrencia y cálculo de costos bajo razonamiento alto antes de entrar en producción.

**Verificación:** revisión de las 35 descripciones contra la constitución y las dependencias del plan: 15 tareas high/Sol y 20 low/medium/Luna en total; tras T001–T006, 11 high/Sol y 18 low/medium/Luna pendientes. No se ejecutaron pruebas porque solo cambió la planificación.

### 2026-11-09 — T006: identidad y sesiones revocables de plataforma

**Qué:** se añadieron rutas backend de login, renovación, cierre de sesión y consulta de identidad administrativa. El JWT de plataforma identifica su tipo y la sesión persistida; el refresh opaco se guarda solo como hash, rota con bloqueo transaccional y deja de servir tras cierre, vencimiento o desactivación del administrador. El guard de dueño rechaza tokens de plataforma y los tokens nuevos de dueño indican su tipo. Los tokens anteriores de dueño sin `principal_type` siguen siendo válidos hasta vencer.

**Dónde:** `backend/api-backend/app/api/platform_auth.py`, `app/core/dependencies.py`, `app/api/auth.py`, `main.py`, pruebas `tests/test_platform_auth.py` y `tests/test_platform_auth_flow.py`, además de `docs/ADMIN_OPERATIONS.md` y estado de Spec Kit. Sin cambios en Railway, Neon o frontend.

**Por qué:** separar la identidad global del administrador de la identidad de dueño y poder cortar acceso administrativo al revocar su sesión.

**Verificación:** dos pruebas HTTP nuevas fallaron inicialmente con 404. Tras implementar, 11 pruebas enfocadas pasaron: frontera entre identidades, compatibilidad del dueño, login, rotación y replay del refresh, expiración de sesión y revocación mediante logout. Las pruebas HTTP usaron una base PostgreSQL 16 local desechable; no se consultó ni migró producción. El bootstrap inicial T007 y los permisos finales T008 siguen pendientes.

### 2026-11-09 — T005: pruebas de frontera entre dueño y administrador

**Qué:** se añadieron pruebas de autenticación para impedir que un JWT de plataforma entre en rutas de dueño o que uno de dueño entre en rutas administrativas, aun cuando compartan correo e ID. También cubren continuidad de tokens anteriores de dueño, sesión administrativa activa/revocada/vencida, administrador inactivo y rechazo de refresh como access. El contrato define `principal_type` y `sid` para la implementación T006.

**Dónde:** `backend/api-backend/tests/test_platform_auth.py`, `specs/007-platform-admin-access-ui/contracts/access-admin-ui.md`, estado de `tasks.md` y `plan.md`. No se modificó código de producto ni infraestructura.

**Por qué:** la dependencia actual de dueño solo comprueba el correo del JWT y rechaza explícitamente `token_kind=refresh`; un token de plataforma con el mismo correo sería aceptado. Las pruebas fijan la frontera antes de modificar autenticación.

**Verificación:** ejecución enfocada de `pytest` con 8 fallos esperados por el guard de plataforma ausente y la aceptación indebida de un token de administrador en `get_current_owner`; 1 prueba pasó para el token anterior de dueño. T006 debe poner la suite en verde. El almacén de cuentas de la prueba es simulado, por lo que la consulta real a PostgreSQL y el ciclo de sesiones deben verificarse en T006. No se tocaron servicios externos.

### 2026-11-09 — T004: runbook de operación del acceso de plataforma

**Qué:** se documentó la preparación de entorno, comprobación de revisión Alembic, aplicación futura de la migración, requisitos para el bootstrap inicial, verificación posterior y recuperación. Se aclaró que el bootstrap y el acceso todavía no están implementados y que el downgrade protegido deja de ser viable después de crear datos de plataforma.

**Dónde:** `docs/ADMIN_OPERATIONS.md`, estado de T004 en `specs/007-platform-admin-access-ui/tasks.md` y `plan.md`. No se ejecutó ningún comando contra Railway, Neon o producción.

**Por qué:** contar con pasos operativos concretos y con límites explícitos antes de habilitar identidades administrativas o tocar datos reales.

**Verificación:** revisión del runbook contra la migración `7c9d2e4f6a10`, el modelo de datos y el estado de tareas. Confirmado que no contiene secretos y que distingue operaciones futuras de la implementación actual. No se ejecutaron pruebas porque el cambio es documental.

### 2026-11-09 — T003: modelos ORM para acceso y administración de plataforma

**Qué:** se añadieron ocho modelos ORM para administradores y sesiones, membresías, invitaciones, recuperación, auditoría y eventos/costos de mensajes. `Owner.name` ahora admite `NULL`, `Owner.is_active` y `Business.onboarding_completed_at` reflejan la migración. Los modelos incluyen índices parciales, restricciones únicas y relaciones, sin habilitar aún rutas ni funciones de producto.

**Dónde:** `backend/api-backend/app/models.py`, `backend/api-backend/tests/test_platform_models.py` y estado de `specs/007-platform-admin-access-ui/{tasks.md,plan.md,data-model.md}`. Sin cambios en infraestructura, Neon o producción.

**Por qué:** mantener el ORM alineado con la migración T002 y preparar las tareas de identidad e invitación sin discrepancias de esquema.

**Verificación:** prueba roja inicial por modelos y campos ausentes; después, 2 pruebas aprobadas y 8 subpruebas de paridad de tablas, columnas, índices y restricciones únicas en PostgreSQL 16 local desechable. Una prueba con dos transacciones concurrentes confirmó que no se aceptan dos invitaciones pendientes del mismo correo con distinta capitalización. `configure_mappers()`, compilación Python y `git diff --check` pasaron. Ruff no está instalado en el entorno local, así que no se ejecutó. La base local de prueba se eliminó al terminar.

### 2026-11-09 — T002: migración de esquema para acceso y administración de plataforma

**Qué:** se añadió una migración Alembic que prepara identidad/sesiones del administrador, invitaciones, recuperaciones, membresías de negocio, auditoría y eventos/costos de mensajes. Se añadió `Owner.is_active`, se hizo `Owner.name` nullable para que el invitado introduzca solo la contraseña y se añadió `Business.onboarding_completed_at`. La migración conserva dueños/negocios existentes y crea sus membresías. El downgrade rechaza ejecutarse si ya existen datos nuevos que perdería o un dueño suspendido/incompleto; por eso es reversible antes de activar la función, y después requiere un plan de datos específico.

**Dónde:** `backend/api-backend/alembic/versions/7c9d2e4f6a10_platform_access_schema.py`, `backend/api-backend/tests/test_platform_schema_migration.py` y documentos de `specs/007-platform-admin-access-ui/`. No se modificaron modelos ORM, rutas, frontend ni infraestructura.

**Por qué:** preparar una base compatible para el acceso por invitación y la administración multi-negocio sin borrar ni bloquear a dueños existentes.

**Verificación:** prueba TDD: primero falló por ausencia de las tablas y cambio de `Owner.name`; después pasó subida y bajada en PostgreSQL 16 local aislado en `/tmp`, conservando un dueño y un negocio existentes. Se repitió tras ajustar formato: 1 prueba aprobada. `git diff --check` pasó y no quedaron líneas de más de 100 caracteres en la migración. No se ejecutó la migración en Neon ni producción.

### 2026-11-09 — T001: inventario estático de cuentas, negocio, acceso y correo

**Qué:** se documentó el estado real del modelo y del flujo actual: registro público activo; Owner sin rol/estado de plataforma; Business ligado al owner, sin marca de alta completa y con `is_active`; alta rechaza cualquier segundo negocio incluso inactivo; auth verifica correo solo según config; no existen invitaciones ni recuperación; el guard de onboarding vive en frontend; correo usa SMTP y registra el enlace completo si no está configurado; no hay integración runtime de Resend. Se anotó que el panel actual no tiene administración de plataforma y que las métricas de dashboard tienen definiciones que no equivalen a cobros/ocupación real.

**Dónde:** `specs/007-platform-admin-access-ui/research.md` y T001 en `tasks.md`. Sin cambios a código de aplicación ni servicios externos.

**Por qué:** saber qué compatibilidad y brechas hay antes de alterar autenticación, migraciones o permisos.

**Verificación:** lectura estática de modelos, rutas, dependencias, pantallas y variables sin mostrar valores secretos. `git diff --check` pasó. No hay MCP de Neon disponible, por lo que no se consultaron conteos reales. No se ejecutaron pruebas.

### 2026-11-09 — Plan Spec Kit para UI, invitaciones, recuperación y `/admin`

**Qué:** se crearon especificación, investigación, modelo de datos, contrato de UI/API, recorrido de verificación, checklist, plan y 35 tareas. Se incorporó la corrección del usuario: correo invitado como usuario, aceptación solo con contraseña, alta de negocio obligatoria y un usuario por negocio en esta fase; miembros futuros preparados. Se incluyó revisión de logo y datos demo, y métricas de gasto con diferencia entre estimado y real.

**Dónde:** `specs/007-platform-admin-access-ui/`, `.specify/feature.json`, referencia de plan en `AGENTS.md`, backlog #15/#16 y esta entrada. No se modificó código de producto ni infraestructura.

**Por qué:** dejar una implementación revisable y dividida en bloques antes de solicitar autorización para desarrollarla, siguiendo la constitución. Pacelas solo se usó como referencia de invitación y recuperación; Rafenixcore se registró como marca corporativa sin asumir dominio exacto.

**Verificación:** revisión estática de baseline, código actual, plantillas y consistencia documental; `git diff --check` y validación de formato de tareas pendientes. No se ejecutaron pruebas de aplicación ni servicios externos. El gancho de rama de Spec Kit falló porque `.git` es de solo lectura en este entorno; el plan quedó en el árbol de trabajo de `main`, sin commit.

### 2026-11-09 — Reparada configuración MCP local de Codex

**Qué:** se reconstruyeron las secciones MCP de `~/.codex/config.toml` usando las ocho definiciones globales de Claude Code, preservando el resto de las preferencias y guardando una copia del archivo previo. Los servidores locales de AWS, GitHub y Railway están habilitados; Vercel, Neon, Resend, Sentry y Meta WhatsApp están registrados pero todavía sin OAuth.

**Dónde:** configuración local de Codex fuera del repositorio; este registro en `docs/WORKLOG.md`. No se cambió la configuración de Railway del producto ni código de la aplicación.

**Por qué:** habilitar en Codex los MCP que ya estaban configurados en Claude Code después de corregir un TOML inválido por entradas duplicadas.

**Verificación:** `codex mcp list` reconoció los ocho servidores iniciales sin error de parseo y el TOML cargó correctamente; en esa comprobación, los servidores HTTP todavía no tenían OAuth completado. El archivo y su respaldo tienen permisos `600`. El estado posterior de OAuth y Cloudflare se registra en la entrada siguiente.

### 2026-11-09 — Añadido Cloudflare y comprobada autenticación local de AWS/Railway

**Qué:** se añadió a Codex el servidor Cloudflare (`https://mcp.cloudflare.com/mcp`) que existe en el plugin instalado en Claude Code. AWS y Railway ya estaban configurados; se verificaron sus credenciales locales sin exponer datos: AWS no tiene credenciales utilizables en esta sesión y Railway no estaba autenticado, por lo que se inició `railway login` y quedó esperando la autorización del usuario en navegador. También se inició OAuth de Cloudflare y quedó esperando aprobación del usuario.

**Dónde:** `~/.codex/config.toml` (servidor Cloudflare) y autenticación local del CLI Railway. Sin cambios en infraestructura del producto.

**Por qué:** completar los servidores que el usuario señaló como faltantes y distinguir configuración MCP de autenticación de cada proveedor.

**Verificación:** `codex mcp list` reconoce Cloudflare, AWS y Railway; `aws sts get-caller-identity` falló por ausencia de credenciales y `railway whoami --json` indicó que no había sesión. Se iniciaron los flujos de navegador para Cloudflare y Railway; al último chequeo aún no se habían completado.

### 2026-11-09 — Priorizado alcance de UI, correo y panel de administración

**Qué:** el usuario priorizó trabajar en la UI, el flujo de invitación y recuperación de contraseña por correo, y el panel de administración de plataforma para gestionar negocios y consultar métricas. Las recomendaciones de recordatorios, configuración guiada de WhatsApp y costos quedaron preservadas para una fase posterior. Se actualizó #16 a `EN CURSO` y #15 a `DIFERIDO`.

**Dónde:** `docs/WORKLOG.md`, backlog #15/#16 y detalle de alcance. Sin cambios de código ni infraestructura.

**Por qué:** fijar el orden de trabajo y evitar mezclar las mejoras de acceso/administración con las de WhatsApp y recordatorios.

**Verificación:** `git diff --check -- docs/WORKLOG.md`; no se ejecutaron pruebas. Antes de implementar, revisar los artefactos Spec Kit conforme a `AGENTS.md`.

### 2026-11-09 — Detalladas recomendaciones para administración de plataforma

**Qué:** se amplió el backlog #16 con el alcance conversado: identidad administrativa separada y creada de forma controlada; invitaciones/reenvíos/revocaciones y estados de cuenta; acceso de dueños solo a sus propios datos; panel global con métricas agregadas; registro de acciones administrativas; recomendación de MFA; y privacidad por defecto sin conversaciones ni teléfonos completos. Se documentó que los plazos del proyecto Pacelas son solo referencia y que el límite actual es un negocio por dueño.

**Dónde:** `docs/WORKLOG.md`, backlog #16 y detalle de alcance en «Propuesta en conversación». Sin cambios de código ni infraestructura.

**Por qué:** conservar las recomendaciones aceptadas y las decisiones que aún deben definirse antes de diseñar la implementación.

**Verificación:** `git diff --check -- docs/WORKLOG.md`. Se dejó explícito que los logs de estados de WhatsApp no son una contabilidad persistente y no permiten reportar gasto real por negocio; no se ejecutaron pruebas, según el alcance documental solicitado.

### 2026-11-09 — Revisado el modelo de invitación y recuperación de referencia

**Qué:** análisis de lectura del flujo existente en el proyecto `pacelas-venta-project`: invitación por Resend con token hasheado de 72 horas, aceptación con nombre y contraseña, recuperación con token de una hora y un solo uso, límite de solicitudes, revocación de sesiones y pantallas de login/aceptación/recuperación/restablecimiento.

**Dónde:** proyecto de referencia en `/home/hendrick-rafael/Documents/Proyectos Oficiales/pacelas-venta-project`, especialmente `src/lib/auth/`, `src/lib/correo/plantillas.ts` y `src/app/{admin/usuarios,invitacion,recuperar,restablecer}`. Sin modificaciones a ese proyecto ni al producto.

**Por qué:** usar una implementación comprobable para definir la etapa de acceso de SmartBooking por invitación y correo.

**Verificación:** lectura estática de código, especificación, QA, progreso y configuración documentada; no se ejecutó la aplicación, pruebas, scripts ni comandos de despliegue. La adaptación queda pendiente de socialización y decisión del emisor de la invitación inicial para los dueños.

### 2026-11-09 — Alcance conversado para administrador de plataforma

**Qué:** se registró como dirección aceptada una cuenta de administrador de plataforma para el dueño de SmartBooking, separada de las cuentas de propietarios de negocio. El administrador gestionará invitaciones/estado de cuentas y consultará métricas agregadas de negocios, citas, mensajes y costos. Los propietarios entrarán por invitación y tendrán recuperación de contraseña por correo.

**Dónde:** este backlog #16 y el análisis de `backend/api-backend/app/models.py`, rutas de negocio/dashboard y webhook de WhatsApp. Sin cambios de código ni infraestructura.

**Por qué:** el modelo actual solo representa dueños ligados a sus negocios; la administración entre negocios necesita identidad, permisos y vistas de plataforma separadas.

**Verificación:** lectura estática. Hallazgo importante: el webhook registra estados WhatsApp en logs, pero el sistema no persiste una bitácora de mensajes/categorías/cargos con la que calcular gasto real. El costo debe quedar como medición pendiente, no como métrica disponible hoy.

### 2026-11-09 — Diagnóstico de UI y acceso para primera etapa comercial

**Qué:** revisión de lectura de pantallas, formularios, recorrido de alta del negocio, registro público, verificación de correo y ausencia de recuperación e invitaciones para dueños. Se prepararon recomendaciones de producto; la comparación con el proyecto de referencia queda pendiente de su URL (#16).

**Dónde:** `frontend/src/pages/`, `frontend/src/components/`, `frontend/src/App.tsx`, `frontend/index.html`, `backend/api-backend/app/api/auth.py`, `app/services/email_service.py`, `app/config.py`, y capturas de `docs/screenshots/`. Sin cambios de código ni infraestructura.

**Por qué:** distinguir el flujo real de los textos y estados de demostración antes de definir una experiencia vendible por invitación.

**Verificación:** lectura estática de archivos y capturas; no se ejecutó la aplicación, pruebas ni código, y no se comprobó el servicio de correo en producción.

### 2026-11-09 — Recomendaciones de recordatorios, WhatsApp y UI registradas

**Qué:** se anotaron siete recomendaciones y sus motivos como propuesta #15, incluida la preferencia del usuario por un único recordatorio a las 24 horas. Quedaron explícitamente pendientes de conversación y sin autorización de implementación.

**Dónde:** sección «Propuesta en conversación» de `docs/WORKLOG.md`. Sin cambios de código ni infraestructura.

**Por qué:** conservar las decisiones propuestas fuera del chat y separar el estado actual del resultado deseado.

**Verificación:** lectura del backlog existente y revisión del diff de este archivo; no se ejecutaron pruebas porque el cambio es solo documental.

### 2026-11-09 — Revisión de alta de negocios, WhatsApp, recordatorios y tarifas

**Qué:** análisis de solo lectura del flujo para incorporar dueños y negocios, activar su número, recibir citas y enviar recordatorios; contraste de tarifas de WhatsApp por categoría y mercado. En Railway producción figuran por nombre `META_APP_SECRET` y `META_WABA_TOKEN` (valores ocultos por OAuth), mientras el cron `reminders-cron` mantiene `cronSchedule=null`. También figura una variable adicional `META_APP_SECRET` con tabulador final en el nombre. Desde el 8 de noviembre hay POST al webhook con HTTP 200, pero en los logs consultados no apareció `wa_route`; dos POST registraron firma inválida. Esto no demuestra una conversación exitosa.

**Dónde:** lectura de `backend/api-backend/app/api/`, `app/services/background_tasks.py`, `app/services/whatsapp_client.py`, `main.py`, `docs/WHATSAPP_ONBOARDING.md`, Railway producción y fuentes públicas de Meta. Sin cambios de código ni infraestructura.

**Por qué:** precisar qué está implementado, qué funciona en producción y qué costos pueden presupuestarse sin suponer el estado de Meta.

**Verificación:** Railway MCP (`get_status`, `list_variables`, `get_service_config`, `get_logs`), lectura de código y tabla USD de Meta vigente desde 2026-10-01 archivada con procedencia y comprobación fechada. El MCP de Meta no está disponible en esta sesión; no se confirmó en vivo la WABA, la suscripción, la plantilla ni la facturación real.

### 2026-11-08 — Auditoría de arquitectura, WhatsApp y UI

**Qué:** se revisaron el flujo de webhooks y envíos WhatsApp, el modelo multi-tenant, el alta manual, las especificaciones vigentes y las pantallas/capturas de la UI. Se identificaron discrepancias para priorizar: un solo número por negocio; alta de IDs sin validación ni suscripción de WABA; token global para todos los negocios; ruta de negocio sin filtro `is_active`; errores del POST de WhatsApp devueltos como HTTP 200; menús interactivos en conflicto con la política de menús numerados; métricas del dashboard con rótulos imprecisos; configuración visual sin estado de conexión; identidad de marca inconsistente y favicon de Vite.

**Dónde:** `backend/api-backend/main.py`, `app/models.py`, `app/services/whatsapp_client.py`, `app/services/db_service.py`, `frontend/src/pages/BusinessSettings.tsx`, `frontend/src/pages/Login.tsx`, `frontend/src/components/Sidebar.tsx`, `frontend/index.html`, `specs/001-guided-menu-bot/` y `.specify/memory/constitution.md`. Sin cambios de código ni infraestructura.

**Por qué:** responder con el estado real y separar las limitaciones del producto de las de Meta antes de diseñar cambios.

**Verificación:** lectura de código, especificaciones y capturas guardadas en `docs/screenshots/`; contraste de requisitos de Meta con documentación oficial de WhatsApp Business y la colección oficial de Meta en Postman. No se hizo prueba end-to-end con número real ni se inspeccionó la configuración actual de Meta/Railway.

### 2026-11-08 — WhatsApp: diagnóstico real y negocio enlazado al número de Meta

**Qué:** análisis verificado (código + Railway + Neon + MCP de Meta) del estado de WhatsApp, y
alta del negocio que atenderá el número real. Se creó el owner `[correo omitido]`
(id 6) y el negocio **`SmartBooking`** (id 4) con `whatsapp_phone_number_id =
1180291398493188` (+1 809-243-8778), vía API pública de producción (`/auth/register`,
`/businesses/`), sin tocar la base a mano.
**Dónde:** Neon `neondb` (tablas `owners` y `businesses`); sin cambios de código.
**Por qué:** los 3 negocios existentes son de demo y ninguno tenía el número real, así que el
webhook habría respondido «Business not found». El proyecto limita un negocio por dueño, por eso
se creó una cuenta nueva en lugar de reutilizar `[correo omitido]`.
**Verificación:** `SELECT` en Neon confirma owner 6 + negocio 4 con el `phone_number_id`; la
creación por API devolvió `201`. Los tests de WhatsApp del backend pasan (50 passed).
**Sigue pendiente para que funcione:** (a) `META_APP_SECRET` y `META_WABA_TOKEN` en Railway
servicio `smartbooking-ai`; (b) confirmar en el App Dashboard que el callback es
`https://smartbooking-ai-production.up.railway.app/webhooks/whatsapp` con el verify token de
`META_VERIFY_TOKEN`; (c) prueba con un WhatsApp real y log `wa_route`.
**Seguridad:** la cuenta del owner se creó con contraseña temporal entregada al usuario; conviene
cambiarla desde el panel. No se registró ningún secreto en este worklog.

### 2026-10-20 — Producción al día: token rotado, `93a967f` desplegado y webhook firmado

**Qué:** cierra el pendiente de la entrada anterior. (1) Token del bot rotado en BotFather
(el anterior aparecía en los logs y en la respuesta del webhook); (2) `TELEGRAM_BOT_TOKEN`
actualizado en Railway; (3) creada `TELEGRAM_WEBHOOK_SECRET`; (4) desplegado `93a967f`,
que envuelve los fallos de httpx en `TelegramSendError` para que la URL con el token no
llegue al log; (5) webhook registrado con `secret_token`.
**Dónde:** Railway · servicio `smartbooking-ai` · producción (variables `TELEGRAM_BOT_TOKEN`
y `TELEGRAM_WEBHOOK_SECRET`); `app/services/telegram_client.py`; Telegram `setWebhook`.
**Por qué:** sin token nuevo el bot no podía enviar nada; sin `secret_token` cualquiera con
la URL podía inyectar actualizaciones falsas; y sin el saneado de excepciones el token
seguía escribiéndose en los logs de Railway.
**Verificación:** deploy `7b6bfc41` → `SUCCESS` (arranque, migraciones Alembic y uvicorn OK);
hash SHA-256 del token en Railway == `.env` local (comparado sin imprimir valores);
`getWebhookInfo` → URL correcta, `pending_update_count: 0`, sin último error; `POST` sin
cabecera → **403**, secret incorrecto → **403**, secret correcto + cuerpo inválido → **400**
(prueba de que la firma se valida y el payload se rechaza); logs del despliegue sin ninguna
línea que contenga `api.telegram.org/bot`.
**Nota operativa:** el primer intento (`e4e46c69`) falló en *railpack prepare* porque al
subir solo `backend/api-backend` la ruta `/backend/api-backend` —el `rootDirectory` del
servicio— no existía dentro del archivo. Se relanzó con la estructura completa. Este
despliegue salió de una copia preparada, no de un push; el repo sigue enlazado, así que el
próximo push a `main` volverá a desplegar por git.
**Incidente externo:** entre las 17:03 y las ~20:40 UTC Railway pausó los builds de todos
los workspaces («New builds are temporarily paused», `status.railway.com`); no fue una
desconexión ni el cambio de nombre de usuario. El servicio ya desplegado no se vio afectado.

### 2026-10-20 — Secret token del webhook de Telegram y errores sin detalle

**Qué:** el webhook `/webhooks/telegram` procesaba cualquier petición que llegara a la
URL y, si algo fallaba, devolvía `{"status":"error","message":str(e)}` al cliente.
Ahora comprueba `X-Telegram-Bot-Api-Secret-Token` y responde sin detalle.
**Dónde:** `main.py` (`telegram_webhook`), `app/config.py` (`TELEGRAM_WEBHOOK_SECRET`),
`app/core/webhook_security.py` (nuevo) y `tests/test_webhook_security.py` (nuevo).
**Por qué:** sin firma, cualquiera que conozca la URL puede inyectar actualizaciones
falsas y crear o cancelar citas en nombre de un usuario. Devolver `str(e)` filtraba
detalles internos al cliente.
**Compatibilidad:** la variable es opcional. Si no está definida, el webhook acepta como
antes, así que el código puede desplegarse sin dejar el bot caído. Para activarla hay que
definir `TELEGRAM_WEBHOOK_SECRET` en Railway y registrar el mismo valor con
`setWebhook(secret_token=...)`. **Pendiente de configuración.**
**También:** README corregido — decía «25+ tests backend» cuando hay 423, y afirmaba
firma de webhook para Telegram que no existía.
**Verificación:** `pytest tests -q` → 423 passed (9 nuevos). No se probó contra el bot real.

### 2026-10-20 — Cuenta de demostración real en el login, y repo renombrado

### 2026-10-20 — Cuenta de demostración real en el login, y repo renombrado

**Qué:** el aviso bajo el formulario mostraba credenciales de un *seed local*
(`[correo omitido]`) que no existen en producción. Ahora muestra la
credenciales de demo retiradas del producto; no registrar contraseñas reales en el worklog.
**Dónde:** `frontend/src/pages/Login.tsx` (bloque «Demo Credentials»).
**Por qué:** la demo pública se comparte con reclutadores; un aviso con credenciales que
no funcionan resta credibilidad y confunde.
**Datos de la demo (Railway · producción):** dueño `[correo omitido]` (id 5); negocio
`Barbería Rafenix` (id 3); servicios «Corte de cabello», «Arreglo de barba» y
«Corte + barba»; horarios L-S 09:00-18:00; un cliente y una cita confirmada de ejemplo.
Creados con la API pública (`/auth/register`, `/businesses`, `/services`,
`/schedule-rules?business_id=`, `/customers`, `/appointments`), sin tocar la base a mano.
**Verificación:** login en el panel con Playwright → llega a `/dashboard` con el negocio y
el checklist en 4/5 (la cita de ejemplo se creó después).
**Repo:** renombrado `smartbookin-agent-ai` → **`smartbooking-ai`** (GitHub conserva
redirección desde el nombre viejo).

### 2026-10-19 — MCP oficial de Meta (WhatsApp Business Tools) añadido

**Qué:** servidor MCP `meta-whatsapp` (`--transport http`, scope `user`) apuntando a
`https://mcp.facebook.com/whatsapp_business_tools`.
**Por qué:** el usuario lo pidió para configurar WhatsApp Business desde el agente.
**Autenticación:** OAuth 2.0 Authorization Code + PKCE (S256) con Facebook Login for
Business; registro dinámico de cliente; scopes `business_management`,
`whatsapp_business_management`, `whatsapp_business_messaging`. Sin token estático.
**Estado:** añadido a `~/.claude.json`; queda **pendiente la autenticación interactiva**
del usuario vía `/mcp` (no se puede automatizar).
**Nota:** el MCP no entrega el token de system user que el backend necesita
(`META_WABA_TOKEN` + `META_APP_SECRET`); sirve para configurar la cuenta, no para el
runtime. Meta lo describe como herramienta de setup/pruebas, no de envío en producción.


### 2026-10-04 — Fix `pool_pre_ping` + estado real del cron (⚠️ cadencia no fiable)

**Qué:** commit `4997193` → `app/core/database.py`. Deploy `d936540f` (`SUCCESS`).

**Por qué:** el tick del cron de las 16:02 devolvió
`wget: server returned error: HTTP/1.1 500 Internal Server Error`. Causa: el primer
request tras un periodo de reposo falla porque el contenedor de Railway duerme y Neon
suspende el compute, dejando handles muertos en el pool de SQLAlchemy. El reintento
manual funcionaba, pero **el cron no reintenta**. Sin este fix, el cron falla
precisamente cuando el sistema estuvo inactivo — que es su situación normal.

**Fix:** `pool_pre_ping=True` en `create_async_engine`.

**Verificación (prueba directa en frío):** a las 16:17:02, con el backend ~15 min sin
recibir tráfico y Neon suspendido desde las 16:07, un `POST /api/auth/token` devolvió
**401 en 3.68 s** (antes: 500). Los 3.68 s son el tiempo de despertar Neon.

---

**⚠️ Problema abierto — cadencia del cron.** Los logs con timestamp muestran:

```
15:45:14  EXIT=0                 ← ejecución correcta
16:02:17  wget: 500              ← el bug de pool_pre_ping (ya corregido)
16:16:54  Stopping Container     ← el contenedor de las 16:02 tardó ~14 min en terminar
```

La doc de Railway dice: *"if a previous execution is still running when the next
scheduled execution is due, Railway will skip the new cron job"*. Eso explica que no
hubiera ejecución a las 16:15, y que los ticks observados (15:45, 16:02) no sigan un
patrón `*/15` limpio.

La configuración **está bien** — confirmado por GraphQL:
`cronSchedule = "*/15 * * * *"` con el start command correcto. El problema es el ciclo
de vida del contenedor, no la configuración.

**Hipótesis sin confirmar:** el `startCommand` pasado como `sh -c '...'` deja un shell
como PID 1 que Railway no considera terminado. **Próximo intento sugerido:** quitar el
wrapper `sh -c`, usar `wget -T 30 -t 1 -O /dev/null` (sin barra de progreso y con
timeout acotado) y verificar si el contenedor termina de inmediato. Si Railway sigue
sin terminar el contenedor, **migrar a GitHub Actions** (cron en el repo, sin ciclo de
vida de contenedor).

**Impacto:** los recordatorios se envían cuando el cron logra correr, pero no con la
puntualidad de 15 min que el spec asume. No bloquea, pero no está terminado.


### 2026-10-04 — Cierre de la tarea bloqueante #0: fixes commiteados y deploy desde git validado

**Qué:** commit `a85bb97` en `main` con los fixes del incidente, más `docs/WORKLOG.md`,
la norma de registro en `AGENTS.md` y la limpieza de `REDIS_URL` en `.env.example`.
Autorizado explícitamente por el usuario para commitear y pushear a `main`.

**Dónde:** `main` (`3ef430a..a85bb97`). Railway disparó el deploy `c5cfee6f`
automáticamente desde GitHub — **la primera vez en el día que un deploy sale de git
y no de `railway deployment up`**.

**Por qué:** hasta este commit, el código corriendo en producción no existía en git.
Cualquier deploy disparado por GitHub habría reconstruido la imagen sin los fixes y
reproducido el crash.

**Verificación (deploy `c5cfee6f`, commit `a85bb97` → `SUCCESS`):**
- `GET /` → 200 · `GET /docs` → 200 · `GET /openapi.json` → 200
- `POST /api/auth/token` → **401** ⇒ la BD responde
- `POST /internal/jobs/reminders` sin token → **401** ⇒ protección intacta
- Preflight CORS desde `https://smartbookin-agent-ai.vercel.app` → **200** con
  `access-control-allow-origin` correcto ⇒ el panel puede hablar con el backend

**Estado:** producción es reproducible desde `main`. La ventana de fragilidad
abierta por el incidente queda cerrada.


### 2026-10-04 — Cron de recordatorios + higiene autorizada

**Qué / Dónde:**
- **Nuevo servicio `reminders-cron`** en Railway (`79a8984e-86df-4f2d-a82d-58e2edf067f9`):
  imagen `alpine:latest`, cron `*/15 * * * *`, variables `CRON_URL` (plana) y
  `CRON_TOKEN` (variable de referencia → `${{smartbooking-ai.INTERNAL_CRON_TOKEN}}`,
  para no duplicar el secreto). Start command:
  `sh -c 'wget -O- --header="Authorization: Bearer $CRON_TOKEN" --post-data="" "$CRON_URL"; rc=$?; echo "EXIT=$rc"; exit $rc'`
- **`apscheduler_jobs`**: borradas las 3 filas obsoletas (`reminders_job`,
  `waitlist_job`, `agenda_job`, de junio). Tabla en 0 filas.
- **`requirements.txt`**: topes de versión mayor en las 20 dependencias.
- **`VITE_API_URL`**: configurada por el usuario en Vercel.

**Por qué:** los recordatorios 24h/2h no se enviaban (`CRON_EXTERNAL=true` sin cron);
el resto es la higiene autorizada por el usuario.

**Verificación:**
- Cron: ejecución real a las 15:45:14 → `{"status":"ok","job":"reminders"}` con `EXIT=0`,
  y Neon despertó (`last_active` 15:40:59) ⇒ la query llegó a la base.
- Vercel: el bundle desplegado ahora contiene `https://smartbooking-ai-production.up.railway.app/api`
  y el host muerto `9cce` ya no aparece.
- CORS: preflight `OPTIONS` desde `https://smartbookin-agent-ai.vercel.app` → 200 con
  `access-control-allow-origin` correcto; `POST /api/auth/token` → 401 con el header.
- Deps pineadas: deploy `d9652b09` → `SUCCESS`; `/`, `/docs` en 200 y login 401 consistente.

**Aprendizajes operativos (importantes para la próxima):**
1. **Todo cambio de variable en Railway dispara un redeploy.** Con dependencias sin
   pinear, eso equivale a un cambio de dependencias. Ver el incidente de abajo.
2. **Los ajustes de servicio se hornean al crear el deployment.** `sleep_application`,
   `start_command` y `cron_schedule` no aplican hasta que se **redespliega**. Me pasó con
   el cron: el contenedor arrancaba pero ignoraba el start command hasta hacer
   `railway redeploy --from-source`.
3. **Railway exige un intervalo mínimo de 5 minutos** en cron schedules.
4. Para diagnosticar un cron, **no usar `wget -q`**: silencia el error y el fallo es
   invisible. Y ojo: un **401 no toca la base de datos**, así que "Neon sin actividad"
   no distingue entre "no llegó la petición" y "llegó y falló la auth".

---

### 2026-10-04 — 🔴 Incidente: caída de producción por redeploy + fix de dependencias

**Qué:** al activar `AI_ENABLED=false` (tarea #6) Railway disparó un redeploy. El
contenedor **crasheó al arrancar** y el backend quedó en 502 durante ~14 minutos.
Se arregló y se restauró el servicio.

**Diagnóstico:** el build pasaba; el crash era en el arranque. La causa raíz es que
**`requirements.txt` no tenía versiones fijas**: al reconstruir la imagen se
resolvieron versiones nuevas que rompieron dos cosas encadenadas.

1. **`greenlet` desapareció.** SQLAlchemy ≥2.1 ya no lo instala por defecto (solo vía
   el extra `[asyncio]`). Sin él, `alembic upgrade head` —que corre en el `CMD` del
   Dockerfile— muere con `ModuleNotFoundError: No module named 'greenlet'`.
2. **Al arreglar eso, apareció `psycopg`.** SQLAlchemy ≥2.1 resuelve la URL
   `postgresql://` al dialecto **psycopg3**, que no está instalado.
   Agravante: [scheduler.py:10](backend/api-backend/app/core/scheduler.py#L10) hacía
   `DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")`, un **no-op**,
   porque `DATABASE_URL` llega sin `+asyncpg` (ese sufijo lo añade
   `app/core/database.py:31` y solo para el engine async). Y como `main.py:38`
   importa `app.core.scheduler`, el `SQLAlchemyJobStore` se construye **siempre**,
   incluso con `CRON_EXTERNAL=true`.

**Dónde:**
- `backend/api-backend/requirements.txt` → `sqlalchemy[asyncio]` + `greenlet`
- `backend/api-backend/app/core/scheduler.py` → fuerza `postgresql+psycopg2://`

**Por qué importa:** era una **rotura latente**, no algo introducido por el cambio.
Cualquier rebuild de la imagen la habría expuesto. El redeploy solo la adelantó.

**Verificación:** deploy `f7a4de09` → `SUCCESS`; `/` y `/docs` en 200;
`POST /api/auth/token` → 401; `POST /internal/jobs/reminders` sin token → 401.

**Cómo se desplegó:** con `railway deployment up` (sube el código local), **no desde
git** — de ahí la tarea bloqueante #0.

---

### 2026-10-04 — Auditoría de infraestructura y costos (solo lectura)

**Qué:** inventario y medición de los tres proveedores de este proyecto.
**Dónde:** Railway, Vercel, Neon + probes HTTP + consultas SQL de lectura.
**Por qué:** optimización de gastos solicitada por el usuario.

**Hallazgos:**
- Backend ~$0.97/mes corriendo 24/7 con **cero tráfico HTTP** y **cero queries a BD por 15 días**.
- Frontend de producción **roto**: bundle apuntaba a `smartbooking-production-9cce.up.railway.app` (`404 Application not found`).
- Recordatorios **no se envían**: `CRON_EXTERNAL=true` sin cron externo.
- WhatsApp **inerte**: faltan `META_WABA_TOKEN` y `META_APP_SECRET`.
- Sentry **nunca inicializado**: `SENTRY_DSN` ausente.
- Última cita creada: **2026-08-29** (36 días sin actividad de negocio).

**Verificado:** `railway usage` (soft $8 / hard $15, uso $2.88, estimado $5.22);
Vercel `billing.plan = "hobby"`; Neon free tier.
