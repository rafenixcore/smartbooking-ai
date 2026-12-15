# Investigación: producto general para negocios con citas

## Hallazgos

- `Business.category` está expuesto en `backend/api-backend/app/schemas/__init__.py`, guardado en `backend/api-backend/app/models.py`, permitido durante el alta incompleta en `backend/api-backend/app/api/businesses.py`, mapeado por `frontend/src/services/api.ts` y presentado en `frontend/src/pages/BusinessSettings.tsx`.
- El onboarding actual no solicita categoría explícitamente; el valor `barbershop` puede aparecer por el default del esquema y del mapper del frontend.
- No se encontró que `Business.category` determine disponibilidad, servicios, citas, enrutamiento o respuestas del bot. Confirmar con búsqueda de usos al implementar.
- `MessageEvent.category` aparece en `app/services/message_ledger.py` y `app/services/message_costs.py`; esa categoría participa en la selección de tarifa y es distinta del rubro opcional del negocio.
- La base de datos define `Business.category` como nullable. Eliminar el control de UI y el default no exige eliminar la columna ni ejecutar migración.
- Se encontraron ejemplos de barbería en README, estado de proyecto, baseline/specs, demos, semillas y pruebas. Los registros del worklog y archivos archivados tienen valor histórico y no se deben borrar como parte de un cambio de interfaz.

## Decisiones

### Decisión 1: retirar la categoría del negocio de la UI por ahora

**Razonamiento:** no habilita reglas ni capacidades y obliga al dueño a escoger una etiqueta que no beneficia su flujo actual. La lista existente además no puede representar de forma completa a cualquier negocio con citas.

**Alternativas consideradas:** ampliar el selector con más sectores o mantener “Otro”. Se descartan en esta fase porque no hay comportamiento dependiente de la clasificación y la lista introduciría mantenimiento y expectativas sin valor operativo.

### Decisión 2: conservar campo/API/base de datos de forma opcional

**Razonamiento:** conserva los datos históricos y la compatibilidad; elimina el default sesgado sin una migración destructiva. La API sigue aceptando category durante transición.

**Alternativa considerada:** quitar la columna y todas las propiedades inmediatamente. Se descarta porque no aporta beneficio al usuario y añade riesgo de migración y clientes incompatibles.

### Decisión 3: mantener `MessageEvent.category`

**Razonamiento:** el ledger la utiliza para identificar tarifa de WhatsApp por categoría y país; es necesaria para los costos. No es la categoría comercial del negocio.

### Decisión 4: modernizar documentos activos y neutralizar ejemplos ejecutables

Actualizar textos vigentes y ejemplos que puedan leerse como limitación del producto. Mantener intacta la historia de WORKLOG y marcar como históricos los diagramas o planes archivados si se decide intervenirlos.

## Riesgos y controles

- **Riesgo:** quitar el campo de tipos frontend podría romper consumidores existentes. **Control:** mantener el campo API opcional y probar lectura/actualización de registros antiguos.
- **Riesgo:** confundir el rubro de negocio con la categoría de tarifa WhatsApp. **Control:** preservar explícitamente la segunda y probar ledger/costos.
- **Riesgo:** el posicionamiento general puede exceder funciones probadas. **Control:** el copy hablará de gestión de citas, sin prometer reglas sectoriales no verificadas.
