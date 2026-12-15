# Modelo de datos

## Cambio planeado

No se agrega ni elimina ninguna entidad o columna.

### `Business.category`

- Sigue nullable en PostgreSQL.
- La API la conserva como atributo opcional durante esta fase.
- Se elimina el default `barbershop` del contrato de creación y el fallback equivalente del frontend.
- La UI deja de solicitarla y de enviarla.
- Los valores históricos se mantienen, pero dejan de ser editables desde las pantallas de negocio.

### `MessageEvent.category`

- Sin cambios.
- Continúa representando la categoría de tarifa de Meta que llegó con el evento de mensajería, no el tipo comercial del negocio.
- Se conserva para cálculo y auditoría de costos.

## Migración

No se requiere migración Alembic. La implementación deberá comprobar que la metadata ORM y el esquema existente coinciden, y que no se añadió accidentalmente un cambio de columna.
