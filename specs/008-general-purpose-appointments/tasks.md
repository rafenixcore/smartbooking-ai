# Tareas: producto general para negocios que trabajan con citas

**Input**: `specs/008-general-purpose-appointments/` (`spec.md`, `plan.md`, `research.md`, `data-model.md`, `quickstart.md`)
**Estado**: implementación, validación y despliegue completados (2026-11-10)

## Convenciones

- Cada tarea debe cerrar con su verificación indicada.
- **[P]** identifica trabajo que puede ejecutarse en paralelo una vez terminadas sus dependencias.
- Las rutas son relativas a la raíz del repositorio.
- `Business.category` es la clasificación comercial opcional; `MessageEvent.category` es la categoría de precios Meta y no se debe modificar.
- No hacer cambios en producción, registros de negocio, datos históricos, invitaciones ni mensajes.
- No crear migración de base de datos para esta tarea.

## Fase 1: Preparación e inventario

**Objetivo**: confirmar el conjunto de referencias activas antes de cambiar copy o ejemplos.

- [X] T001 Clasificar las coincidencias sectoriales en `README.md`, `PROYECTO_STATUS.md`, `frontend/src/`, `backend/api-backend/`, `specs/` y `docs/` como UI activa, fixture/seed, documentación vigente, archivo histórico o dato de producción; registrar el alcance en `docs/WORKLOG.md` sin modificar registros de producción. (modo: medium; verificación: inventario previo y clasificación resumida en WORKLOG; no se alteraron datos)

## Fase 2: Base compartida

**Objetivo**: mantener clara la frontera entre la categoría comercial y la categoría tarifaria de WhatsApp.

- [X] T002 Confirmar en `backend/api-backend/app/models.py`, `backend/api-backend/app/services/message_ledger.py` y `backend/api-backend/app/services/message_costs.py` que `Business.category` no activa reglas de negocio y `MessageEvent.category` sí identifica la tarifa; mantener el segundo campo fuera del alcance de cambios. (modo: medium; verificación: usos revisados y documentados en `specs/008-general-purpose-appointments/research.md`)

## Fase 3: US1 — Perfil de negocio neutral (P1)

**Objetivo**: completar y editar el perfil del negocio sin escoger ni heredar una categoría sectorial.

**Prueba independiente**: crear/leer/actualizar un perfil sin categoría; abrir un perfil legado con categoría y conservar todos sus datos.

- [X] T003 [P] [US1] Añadir regresiones de API para creación sin categoría y compatibilidad al leer/actualizar categoría legado en `backend/api-backend/tests/test_business_mvp_limit.py` y `backend/api-backend/tests/test_business_whatsapp_fields.py`. (modo: medium; verificación RED: 2 fallos esperados por defaults `barbershop`, 11 pruebas pasan entre ambos archivos)
- [X] T004 [P] [US1] Añadir prueba de `BusinessSettings` que confirme que no existe selector comercial y que el payload de actualización omite `category` en `frontend/src/pages/BusinessSettings.test.tsx`. (modo: medium; verificación RED: 2 pruebas fallan como esperado porque el selector existe y la categoría se envía)
- [X] T005 [US1] Quitar el default `"barbershop"` de `Business.category` en `backend/api-backend/app/models.py` y de `BusinessBase.category` en `backend/api-backend/app/schemas/__init__.py`, manteniendo ambos atributos opcionales/nullables; no cambiar `MessageEvent.category`. (modo: low; verificación: pruebas API 13/13 y diff ORM sin cambio de columna)
- [X] T006 [US1] Retirar `categoryOptions`, categoría del estado del formulario, selector y campo de payload en `frontend/src/pages/BusinessSettings.tsx`. (modo: medium; verificación: Vitest T004 pasó 2/2)
- [X] T007 [US1] Hacer opcional o nullable el tipo frontend y eliminar el fallback `raw.category || 'barbershop'` y el envío de `category` al crear/actualizar en `frontend/src/types/index.ts` y `frontend/src/services/api.ts`. (modo: medium; verificación: build TypeScript aprobado y revisión del mapeo ausente/legado)
- [X] T008 [P] [US1] Reemplazar en `frontend/src/pages/BusinessOnboarding.tsx` los placeholders/descripciones que implican barbería por textos neutrales y ejemplos opcionales genéricos. (modo: low; verificación: build/lint aprobados e inspección del formulario)

## Fase 4: US2 — Presentación general del producto (P1)

**Objetivo**: que pantallas y documentos vigentes describan una herramienta de citas para negocios de servicios, sin prometer funciones no verificadas.

**Prueba independiente**: leer copy principal y flujos activos; confirmar que no los limita a barberías y que los ejemplos comunican capacidades actuales.

- [X] T009 [P] [US2] Generalizar el alcance y los ejemplos del producto en `README.md`, `PROYECTO_STATUS.md`, `specs/000-project-baseline/spec.md`, `specs/000-project-baseline/plan.md`, `specs/002-owner-command-channel/quickstart.md` y `specs/006-service-buffer-engine/spec.md`; mantener afirmaciones limitadas a funciones verificadas. (modo: medium; verificación: lectura cruzada; PROYECTO_STATUS marcado como fotografía histórica y búsqueda sectorial en documentos activos)
- [X] T010 [P] [US2] Sustituir los ejemplos barbería de seeds/fixtures que no sean el objeto de la prueba en `backend/api-backend/seed.py`, `backend/api-backend/tools/seed_barberia_excelencia.py` (renombrar a `seed_sample_business.py` y actualizar referencias si existen), `backend/api-backend/tests/test_reminders.py`, `backend/api-backend/tests/test_business_info_and_orchestrator_ui.py`, `backend/api-backend/tests/test_orchestrator_e2e.py`, `backend/api-backend/tests/test_booking_confirmation_flow.py`, `backend/api-backend/tests/test_booking_screens.py`, `backend/api-backend/tests/test_inline_callbacks.py`, `backend/api-backend/tests/test_ai_switch.py`, `backend/api-backend/tests/test_booking_calendar_flow.py`, `backend/api-backend/tests/test_whatsapp_client.py`, `backend/api-backend/tests/test_business_mvp_limit.py`, `frontend/e2e/login.spec.ts` y `frontend/src/components/layouts/DashboardLayout.test.tsx`; conservar las aserciones de renderizado dinámico y comportamiento. (modo: medium; verificación: backend enfocado 142/142 y frontend 3/3)
- [X] T011 [P] [US2] Cambiar el ejemplo visual “Professional Barber” por contenido de demostración neutral en `frontend/src/pages/TestUI.tsx`; conservar la ruta solo de desarrollo salvo que una inspección de rutas revele otra exposición. (modo: low; verificación: texto neutral y ruta `/test-ui` sigue condicionada a `import.meta.env.DEV` en `frontend/src/App.tsx`)
- [X] T012 [US2] Mantener `docs/WORKLOG.md` y `docs/archive/DEMO_FLOW_DIAGRAM.md` como historial; si siguen apareciendo en búsquedas de documentación activa, agregar una nota visible de archivo/histórico sin reescribir el contenido histórico. (modo: low; verificación: notas visibles añadidas; cuerpo histórico del diagrama preservado)

## Fase 5: US3 — Costos de WhatsApp intactos (P1)

**Objetivo**: confirmar que retirar la clasificación del perfil no afecta las tarifas por categoría y país de Meta.

**Prueba independiente**: eventos con categorías de tarifa mantienen el resultado de costos actual; perfil sin categoría no altera el ledger.

- [X] T013 [US3] Añadir o ajustar regresiones del ledger y precio Meta en `backend/api-backend/tests/test_message_ledger.py` y `backend/api-backend/tests/test_message_costs.py`, confirmando que `MessageEvent.category` sigue persistiendo y seleccionando la tarifa independientemente de `Business.category`. (modo: medium; verificación: PostgreSQL temporal desechable, regresión confirma que `Business.category` no determina la tarifa `MessageEvent.category`)

## Fase 6: Cierre y revisión transversal

**Objetivo**: validar los criterios de salida, actualizar el registro y no introducir cambios de esquema.

- [X] T014 [P] Revisar el alcance de los datos históricos `businesses.category` sin actualizarlos en Neon ni en bases de datos de prueba compartidas; confirmar en `backend/api-backend/app/models.py` que la columna sigue nullable y que no se generó migración Alembic. (modo: medium; verificación: ORM y migración inicial mantienen nullable; no hay cambios en `alembic/versions` ni en datos externos)
- [X] T015 Ejecutar pruebas enfocadas de `backend/api-backend/tests/test_business_mvp_limit.py`, `backend/api-backend/tests/test_business_whatsapp_fields.py`, `backend/api-backend/tests/test_message_ledger.py`, `backend/api-backend/tests/test_message_costs.py` y el test nuevo `frontend/src/pages/BusinessSettings.test.tsx`; correr lint/build de `frontend/` y `git diff --check`. Revisar fallos contra el estado base. (modo: medium; PostgreSQL temporal 33/33; Vitest 3/3; build aprobado; ESLint 0 errores/20 warnings; `git diff --check` aprobado. Playwright bloqueado por `listen EPERM` al iniciar el servidor local)
- [X] T016 Hacer búsqueda final de `barbería|barbero|barbershop|barber` en archivos activos, justificar las coincidencias retenidas en fixtures específicos/histórico y actualizar `docs/WORKLOG.md` con cambios y verificaciones. (modo: medium; verificación: código/documentación de producto sin coincidencias; valores legacy solo en dos pruebas de compatibilidad y las referencias descriptivas en specs/histórico)

## Dependencias y orden de entrega

```text
T001 → T002
T002 → US1 (T003–T008)
T002 → US2 (T009–T012)
T002 → US3 (T013)
US1 + US2 + US3 → cierre (T014–T016)
```

US1, US2 y US3 pueden avanzar en paralelo una vez completado T002. Dentro de US1, T003 y T004 pueden prepararse en paralelo; los cambios correspondientes deben esperar a sus pruebas enfocadas. T008 es independiente de los cambios de categoría. En US2, T009–T011 trabajan en archivos separados. T012 protege el tratamiento de archivos históricos.

## Estrategia de implementación

1. Completar T001–T002 como preflight y fijar el alcance de referencias.
2. Entregar US1 primero como MVP: perfil de negocio sin categoría visible ni default sectorial, con compatibilidad para valores anteriores.
3. Integrar US2 para retirar el posicionamiento y los ejemplos específicos de barbería en superficies activas.
4. Verificar US3 para proteger el cálculo de costos WhatsApp.
5. T014–T016 completadas. El E2E de login con Playwright no pudo abrir su servidor local (`listen EPERM`); pruebas enfocadas, build, lint y diff pasaron.

**Alcance MVP sugerido**: US1 y la corrección del copy principal de US2 (`README.md`, onboarding); US3 sigue siendo gate de regresión para el cierre completo.
