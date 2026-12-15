# Idea diferida: WhatsApp como entrada a un autoservicio de citas

**Fecha:** 2026-12-14
**Estado:** investigación para una posible actualización; no autoriza implementación ni despliegue.

## Recorrido propuesto

1. El cliente escribe al número de WhatsApp del dueño.
2. Un menú breve ofrece agendar, consultar, cambiar o cancelar una cita. Si el dueño tiene varios negocios activos, se identifica el negocio antes de mostrar sus datos.
3. La opción elegida presenta un botón que abre un proceso guiado para completar la acción. El usuario puede volver al chat de WhatsApp.
4. Turno confirma la operación con las reglas de disponibilidad, aislamiento, horario y capacidad de la fase 010.
5. Las confirmaciones, avisos y recordatorios que se acuerden continúan llegando por WhatsApp, con resultado de entrega verificable. El cron de recordatorios sigue apagado hasta autorización separada del WORKLOG #15.

## Dos variantes que requieren decisión

| Variante | Experiencia | Implicación principal |
|---|---|---|
| WhatsApp Flows | Pantallas y formularios nativos abiertos desde el chat; Turno aporta disponibilidad y confirmación por endpoint | Menos mensajes por paso, pero Meta controla la interfaz y sigue siendo dependencia para completar la acción |
| Autoservicio web propio | Botón que abre una página de Turno, posiblemente en el navegador integrado del dispositivo | Mayor control y acceso posible fuera de WhatsApp; exige interfaz de cliente, enlace seguro y pruebas del comportamiento móvil/escritorio |

No se ha identificado con certeza cuál variante usa actualmente EDEESTE a partir de las fuentes públicas. La descripción visual observada por el usuario tampoco basta para distinguirlas.

## Evidencia y límite de la investigación

- Meta documenta Flows para reservas con disponibilidad en tiempo real mediante un endpoint propio: https://whatsappbusiness.com/blog/whatsapp-flows-101/
- Farmacias del Ahorro usa Flows para solicitar consultas y WhatsApp para recordatorios. Reportó 160 % más consultas y 88 % de preferencia por el nuevo proceso entre encuestados; son resultados autodeclarados y no garantizan efecto comparable en Turno: https://whatsappbusiness.com/resources/success-stories/farmacias-del-ahorro/
- EDEESTE documenta atención por WhatsApp y autoservicio web, pero esas fuentes no prueban el recorrido visual específico ni un ahorro atribuible: https://edeeste.com.do/edeeste-inaugura-centro-de-contacto-virtual-para-bridar-mayores-facilidades-a-sus-clientes/ y https://edeeste.com.do/transparencia/index.php/wpdm-package/edeeste-ccc-pepu-2023-0005-renovacion-anual-licencias-control-m-sistema-power-monitoring-expert-pme-y-renovacion-servicio-heybot/
- Según las reglas de Meta vigentes desde octubre de 2026, los mensajes salientes de servicio entregados superados los 1.000 gratuitos mensuales por número, y las plantillas Utility entregadas, tienen tarifa; el mensaje entrante del usuario no. El costo depende del mercado y del volumen real: https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing

## Impacto potencial en Turno

- Conservar el motor transaccional de citas de la fase 010 como fuente de verdad. El nuevo proceso debe volver a comprobar cupos al confirmar, ser idempotente y respetar `business_id` y la agenda compartida del dueño.
- Definir identidad segura al pasar de WhatsApp al autoservicio. Conocer el número o abrir un enlace no debe bastar para consultar ni modificar citas ajenas. Evitar tokens permanentes en URL.
- Mantener una salida accesible para clientes que no puedan abrir el proceso y comprobar Android, iOS y escritorio.
- Separar el costo de mensajes de Meta del costo de construir y alojar la interfaz propia. Una reducción de mensajes no garantiza ahorro neto ni mayor conversión.
- Conservar avisos y recordatorios por WhatsApp mediante plantillas apropiadas, consentimiento y registro del estado real. Esta idea no reactiva WORKLOG #15 ni sustituye la prueba real del canal de #3.

## Antes de decidir

Comparar en un piloto pequeño el flujo actual, un Flow nativo y, si el objetivo prioritario es independencia de Meta, una página propia. Medir apertura del botón, abandono por paso, reservas terminadas, tiempo, mensajes salientes entregados, costo total y satisfacción; no inferir el ahorro de casos publicados. La elección requiere una nueva spec que actualice los contratos de la fase 010 y contemple el lanzamiento pendiente de esa fase.
