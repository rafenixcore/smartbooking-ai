# Plan de implementación: producto general para negocios que trabajan con citas

**Feature**: `008-general-purpose-appointments`
**Fecha**: 2026-11-10
**Spec**: [spec.md](spec.md)
**Estado**: T001–T016 implementadas, verificadas y desplegadas en producción el 2026-11-10. No requiere migración de esquema.

## Resumen

Actualizar el lenguaje y los ejemplos activos para presentar SmartBooking como una herramienta de gestión de citas para negocios de servicios, no como un producto de barberías. Retirar de onboarding/configuración la categoría comercial del negocio porque hoy solo se guarda y no cambia el flujo; conservarla como atributo nullable por compatibilidad, preservando datos existentes y eliminando el default `barbershop`. Mantener intacta la categoría de mensajes Meta utilizada en costos WhatsApp. No se prevé cambio de esquema ni migración.

## Contexto técnico

- **Lenguajes**: Python 3, TypeScript.
- **Dependencias principales**: FastAPI, SQLAlchemy, Pydantic, React, Vite.
- **Almacenamiento**: PostgreSQL; columna `businesses.category` nullable.
- **Pruebas**: pytest en backend; Vitest y Playwright en frontend; build/lint existentes.
- **Plataforma objetivo**: aplicación web con API.
- **Alcance**: textos del producto, formularios de negocio, tipos/mapeo API, ejemplos de documentación y fixtures relevantes.
- **Restricciones**: preservar compatibilidad de API y registros, no tocar producción, no borrar datos, no debilitar tests, no prometer capacidades sectoriales no verificadas.
- **Migración**: no prevista. `Business.category` permanece en el modelo y nullable; solo se elimina el default sectorial. `MessageEvent.category` permanece sin cambios.

## Revisión de la constitución

- **Specs como fuente de verdad**: se creó spec y este plan antes de implementar; cumple.
- **Aislamiento de negocios**: no se cambia autorización ni contexto tenant; cumple.
- **Acciones deterministas**: no se cambia el booking ni el bot; cumple.
- **Paridad entre canales**: no se cambia WhatsApp/Telegram; cumple.
- **Seguridad y operaciones**: no se toca producción ni esquema; cumple.
- **Pruebas previas a cambios sensibles**: pruebas enfocadas de formularios, APIs y costos de mensajería; cumple.
- **Alcance comercial**: el nuevo copy describe el caso general de citas sin implicar multi-negocio, soporte de recursos especializados u otras funciones ausentes; cumple.

## Decisión sobre categoría

Se quitará el selector de **categoría del negocio** de pantallas de creación y configuración. No se ampliará la lista: esa clasificación no habilita funcionalidad actualmente. La API seguirá aceptando/devolviendo el atributo como opcional durante la transición, y los datos existentes se conservarán. Para nuevos registros, backend y frontend no asignarán `barbershop` como fallback.

`MessageEvent.category` es independiente: registra categoría de plantilla/mensaje de Meta y se usa en cálculo de costos. No debe renombrarse, eliminarse ni derivarse del rubro del negocio en este cambio.

## Fases de implementación

### Fase 1 — Asegurar el inventario y el alcance de copy

1. Buscar de nuevo referencias a barbería/barbero en aplicación, pruebas, documentación vigente, semillas, archivos históricos y datos fuera del repositorio.
2. Clasificar cada aparición como UI visible, demo/fixture, documento vigente, histórico archivado, worklog o dato de producción.
3. Actualizar solo los documentos vigentes principales y los ejemplos activos acordados; conservar WORKLOG y archivos históricos. Registrar aparte cualquier registro de prueba productivo; no alterarlo.
4. Mantener las afirmaciones de producto en las capacidades verificadas: crear/administrar servicios, horarios y citas, sin añadir promesas sectoriales.

**Verificación**: búsqueda completa con lista revisada; lectura cruzada entre README, baseline y textos UI.

### Fase 2 — Retirar la clasificación del flujo de negocio

1. Quitar el selector y opciones `categoryOptions` de `frontend/src/pages/BusinessSettings.tsx`.
2. Remover `category` del estado del formulario y de los payloads de alta/edición generados por la UI.
3. Sustituir placeholder y descripción de onboarding por copy neutral, sin corte/barba/barbero.
4. Cambiar `Business.category` en Pydantic a opcional sin valor predeterminado `barbershop`; conservar el atributo API durante esta fase.
5. Eliminar el fallback `raw.category || 'barbershop'` del mapper frontend; representar campo ausente como opcional o nulo, de acuerdo con los tipos actuales.
6. Mantener `category` en `_ONBOARDING_FIELDS` por compatibilidad con clientes anteriores, a menos que las pruebas de compatibilidad confirmen que retirarlo es seguro.
7. No borrar ni reescribir `businesses.category` en registros existentes.

**Verificación**: tests de crear/leer/editar perfil sin categoría; prueba de lectura de registro anterior con categoría guardada; contrato de respuesta compatible.

### Fase 3 — Generalizar marca, documentación y ejemplos activos

1. Generalizar la descripción del README y el estado vigente del proyecto.
2. Corregir alcance y ejemplos en la baseline/specs activas para que no acoten el producto a barberías.
3. Reemplazar nombres y servicios barbería específicos de semillas y fixtures de prueba activos por datos ficticios neutrales donde no sean precisamente el objeto de la prueba.
4. `TestUI` hoy solo tiene ruta bajo `import.meta.env.DEV`; neutralizar su ejemplo si se mantiene como herramienta de desarrollo, sin considerarla una pantalla de producción.
5. No modificar borrados históricos del WORKLOG ni el contenido de `docs/archive/`; si se necesita evitar confusión, agregar identificación de documento histórico.

**Verificación**: `rg` de términos sectoriales en archivos activos; revisión manual de las coincidencias restantes y justificación de las históricas.

### Fase 4 — Regresión y cierre

1. Correr pruebas enfocadas de negocios/onboarding y configuración frontend/backend.
2. Correr pruebas del ledger y cálculo de costos WhatsApp para verificar que la categoría Meta permanece intacta.
3. Correr build/lint relevantes y `git diff --check`.
4. Verificar que no hay nueva migración, que ORM/modelo sigue nullable y que ningún test se debilitó.
5. Actualizar documentación de implementación y WORKLOG con el diff y evidencias.

**Criterio de salida**: historias de `spec.md` verificadas; sin referencias sectoriales en flujo activo ni defaults; la categoría de costos Meta conserva pruebas; valores históricos intactos.

## Estructura de proyecto afectada

```text
backend/api-backend/
├── app/models.py                         # Business.category: nullable, sin default sectorial
├── app/schemas/__init__.py               # atributo opcional sin default
├── app/api/businesses.py                 # compatibilidad de transición, sin regla sectorial
├── tests/                                # fixtures de perfil y regresión de costo
└── tools/seed_sample_business.py        # seed de ejemplo neutral

frontend/src/
├── pages/BusinessSettings.tsx            # retirar selector
├── pages/BusinessOnboarding.tsx          # copy neutral
├── services/api.ts                       # payload/mapeo sin fallback sectorial
├── types/index.ts                        # categoría opcional por compatibilidad
└── pages/TestUI.tsx                      # herramienta de desarrollo: neutralizar sus ejemplos si se conserva

README.md, PROYECTO_STATUS.md, specs/000-project-baseline/, specs activas
```

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Un cliente antiguo todavía envía `category` durante onboarding | Mantener lectura y aceptación opcionales mientras se retira el control solo del cliente vigente. |
| El mapper vuelve a mostrar sector aunque no exista categoría | Quitar fallback y probar carga de respuesta null/ausente. |
| Se confunde categoría de negocio con tarifa WhatsApp | Mantener `MessageEvent.category` fuera del alcance; ejecutar su suite enfocada. |
| Copy general sugiere capacidades que el producto no tiene | Describir gestión de citas en general y evitar compromisos sobre recursos o workflows especializados. |
| Fixtures genéricos borran cobertura de contenido | Cambiar solo fixtures que no prueban texto sectorial; conservar pruebas donde el nombre del negocio verifica renderizado dinámico. |

## Complejidad

No se introduce una capa nueva, proveedor, tabla ni migración. El cambio esperado es frontend/documentación y una modificación compatible del default del campo de negocio. La categoría de costos de mensajería no se altera.
