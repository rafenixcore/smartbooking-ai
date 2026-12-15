# Contratos de interfaz propuestos para fase 010

El servicio de dominio común, sus fronteras transaccionales y el enrutamiento por Phone Number ID están definidos en [plan.md](../plan.md). Los nombres/rutas HTTP exactos se fijarán al implementar cada tarea; aquí se define el comportamiento que API, panel y WhatsApp deben compartir. No son endpoints implementados.

## Panel del dueño

- **Lista y selección de negocios:** devuelve solo negocios autorizados y paginados. Toda lectura/mutación de negocio recibe `business_id` explícito y lo vuelve a autorizar en el servidor. Teléfono público repetido no provoca selección automática.
- **Alta/edición:** permite repetir teléfono público de contacto; valida nombre y otros campos existentes. Dirección puede faltar. Al preparar menú con opciones indistinguibles, devuelve condición recuperable y los negocios que necesitan corrección, sin exponer clientes.
- **Disponibilidad:** recibe negocio, servicio y fecha local, calcula en zona IANA y devuelve horas elegibles o motivo recuperable. Si una oferta puede coincidir con el día local de una cita futura activa de intervalo histórico desconocido del mismo dueño, convertido a instantes y ampliado por traslado aplicable, devuelve `historical_interval_review_required`; no ofrece una hora basada en suposición, aunque la oferta sea de otro negocio.
- **Reserva/cambio:** confirma servicio y hora elegidos; comprueba disponibilidad transaccional global del dueño, horario, cierre, preparación, traslado, pertenencia y límites. Conflictos devuelven razón y alternativas sin datos de otra cita.
- **Revisión histórica:** expone evidencia disponible y campos desconocidos. El dueño puede confirmar un intervalo operativo para cita futura; se audita la acción y se comprueban conflictos antes de reabrir la fecha. El texto de la UI distingue «intervalo confirmado para operar» de «términos originales acordados».
- **Edición del traslado:** previsualiza incompatibilidades entre citas futuras activas de todos los negocios del dueño. Si las hay, conserva el margen anterior y devuelve las citas afectadas al dueño para resolución explícita. Solo activa el nuevo margen tras revalidar; no mueve ni cancela citas automáticamente.
- **Edición de dirección:** previsualiza citas futuras activas afectadas. Permite conservar su dirección comunicada o aplicar la nueva a citas elegidas, registra la decisión y muestra resultado de aviso o contacto manual. Las nuevas reservas usan la dirección nueva; los históricos sin dirección comprobable se presentan como desconocidos.
- **Preparación:** expone por separado capacidad manual, canal configurado y canal comprobado con su evidencia/vínculo vigente. Sin prueba WhatsApp, la reserva manual válida sigue disponible.

## Administración de plataforma

- Solo `/admin` puede vincular o reasignar Phone Number ID a un dueño. Conflicto con otro dueño produce rechazo; reasignación autorizada retira vínculo anterior sin duplicarlo y deja auditoría. El dueño no recibe IDs técnicos en su API.

## Conversación WhatsApp

- La clave de entrada es Phone Number ID del webhook. Con cero negocios activos: mensaje de indisponibilidad sin leer datos tenant. Con uno: flujo directo. Con varios: opciones de nombre y dirección registrada o aviso de ausencia, elección explícita y contexto persistido.
- No se ofrecen opciones indistinguibles; se pide corrección al dueño desde el panel. Una selección inválida, vínculo cambiado o negocio suspendido vuelve a paso seguro sin mutar datos.
- Toda confirmación inicial, cambio, cancelación o dirección aplicada a una cita identifica negocio y la dirección propia de esa cita cuando exista. Un envío solo se comunica como comprobado cuando el estado del proveedor lo sustenta; el operador ve fallo o instrucción de contacto manual.
- Un mismo evento de Meta conserva un único resultado aunque llegue de nuevo antes o después de elegir negocio.
