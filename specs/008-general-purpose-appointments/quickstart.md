# Verificación manual del alcance general

Esta guía corresponde al plan; no implica que los cambios ya estén implementados.

1. Iniciar sesión como dueño de prueba y abrir el onboarding.
2. Crear un perfil con nombre y teléfono, dejando los campos opcionales vacíos. Confirmar que no se solicita categoría.
3. Abrir configuración del negocio. Confirmar que los datos se cargan y guardan sin selector de categoría.
4. Revisar un perfil antiguo con categoría almacenada y confirmar que el nombre, teléfono, dirección y descripción siguen disponibles.
5. Revisar README, especificación baseline y pantallas activas; confirmar que el texto es neutral y describe únicamente capacidades verificadas.
6. Ejecutar las pruebas enfocadas de creación/actualización de negocios y las pruebas de costos/ledger de WhatsApp.
7. Confirmar que no se generó migración y que el cambio de perfil no modificó categorías de eventos de mensajes.
