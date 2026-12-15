# Especificación: Producto para negocios que trabajan con citas

**Feature Branch**: `008-general-purpose-appointments`
**Estado**: Propuesta de implementación; no implementada
**Entrada**: Ampliar el posicionamiento y la interfaz para negocios de distintos sectores que administran citas, eliminando supuestos de barbería.

## Contexto y decisión de categoría

El campo de categoría del negocio actualmente se presenta en configuración, se acepta en la API y se guarda, pero no determina reglas de disponibilidad, reservas, servicios ni comportamiento conversacional. El valor por defecto `barbershop` y las opciones del selector dan una señal sectorial que el producto no necesita.

Para esta fase, la UI dejará de pedir la categoría y el backend dejará de asignar `barbershop` como valor predeterminado. Se conservarán el campo nullable y los valores históricos de `business.category` en la base de datos y la respuesta API, para evitar una migración destructiva y mantener compatibilidad con clientes existentes. La categoría Meta de una plantilla o evento de WhatsApp es un concepto distinto y debe permanecer intacta porque interviene en el cálculo de costos.

## Historias de usuario y pruebas independientes

### Historia 1 — Crear un perfil de negocio neutral (P1)

Como dueño de un negocio con citas, quiero completar el perfil sin que la interfaz asuma mi sector, para usar el sistema aunque no tenga una categoría predefinida.

**Prueba independiente**: completar el onboarding y guardar la configuración con nombre y teléfono, sin seleccionar categoría; el perfil conserva sus datos y puede seguirse usando.

**Criterios de aceptación**:

1. El onboarding y la configuración no muestran un selector de categoría del negocio.
2. La interfaz no asigna ni muestra `barbershop` como categoría predeterminada.
3. Las cuentas existentes con categorías guardadas pueden cargar y actualizar sus otros datos sin perderlos.
4. La API sigue serializando el campo opcional para compatibilidad; crear una cuenta nueva sin categoría no persiste `barbershop` automáticamente.

### Historia 2 — Entender el alcance general del producto (P1)

Como dueño o evaluador, quiero que la información principal del producto explique que organiza citas para negocios de servicios, para reconocer si el flujo puede aplicar a mi operación.

**Prueba independiente**: revisar páginas y documentación activas y confirmar que describen funciones reales de citas sin identificar el producto exclusivamente con barberías.

**Criterios de aceptación**:

1. La descripción principal habla de negocios que trabajan con citas y no promete capacidades sectoriales que no se hayan verificado.
2. Los textos activos de onboarding, configuración y demostración usan ejemplos neutrales.
3. Los ejemplos de pruebas activas pueden usar negocios y servicios genéricos sin debilitar las aserciones de comportamiento.
4. Las referencias históricas del worklog y documentos archivados se conservan como historial, separadas de las instrucciones vigentes.

### Historia 3 — Mantener costos de mensajería correctos (P1)

Como administrador de plataforma, quiero que el cambio de categoría del negocio no altere la categoría de las plantillas de Meta, para conservar la atribución existente de costos WhatsApp.

**Prueba independiente**: ejecutar pruebas enfocadas de ledger y cálculo de costos, verificando que `MessageEvent.category` continúa alimentando la tarifa por categoría y país.

**Criterios de aceptación**:

1. Se distingue `Business.category` (clasificación opcional del perfil) de `MessageEvent.category` (categoría de precio de Meta).
2. La eliminación del selector de perfil no cambia modelos, reglas, importes ni registros de categorías de mensajes.
3. No se requiere migración de base de datos para esta fase.

## Requisitos funcionales

- **FR-001**: La aplicación debe permitir completar el perfil del negocio sin requerir una clasificación por sector.
- **FR-002**: El frontend no debe asignar `barbershop` como fallback para un perfil cuya categoría sea nula o ausente.
- **FR-003**: La API debe seguir aceptando y devolviendo de forma opcional `Business.category` durante esta fase, sin valor predeterminado sectorial.
- **FR-004**: Los textos activos de producto y documentación principal deben describir el sistema como una herramienta de citas para negocios de servicios.
- **FR-005**: Los ejemplos activos de UI y pruebas no deben presentar una barbería como el único tipo de negocio posible.
- **FR-006**: La categoría de plantilla de WhatsApp usada para costos debe permanecer independiente y sin cambios.
- **FR-007**: Los valores de categoría ya almacenados y las referencias históricas auditables no deben borrarse en esta fase.

## Fuera de alcance

- Crear categorías sectoriales nuevas o lógica que cambie según el sector.
- Afirmar soporte para requisitos particulares (recursos, múltiples sucursales, profesionales, equipos o autorizaciones) que no estén verificados en el flujo actual.
- Borrar datos de negocio de producción o modificar invitaciones, cuentas, citas, mensajes y registros históricos.
- Cambiar la categoría de Meta de plantillas o mensajes.
- Reescribir todos los documentos archivados o eliminar fixtures históricos sin valor funcional.

## Métricas de éxito

- **SC-001**: Un negocio nuevo puede completar el onboarding sin categoría y sin que se almacene `barbershop` por defecto.
- **SC-002**: Ninguna pantalla activa de creación/configuración asigna un rubro al negocio.
- **SC-003**: El cálculo de costos WhatsApp sigue pasando sus pruebas con categorías de evento.
- **SC-004**: README y especificaciones activas describen el propósito de forma neutral y no contradicen la funcionalidad verificada.

## Supuestos

- `Business.category` no tiene dependencias funcionales adicionales a las encontradas en el código consultado; verificarlo nuevamente durante implementación.
- Se prioriza no hacer migración: valores antiguos siguen legibles, aunque la interfaz ya no permita editarlos.
- En esta tarea “negocio que trabaja con citas” es posicionamiento general, no garantía de soporte de todos los flujos específicos de cada sector.
