from html import escape


def appointment_location_lines(business_name: str | None, address: str | None) -> str:
    """Render only the business/address values captured for this appointment."""
    name = escape(str(business_name or "Negocio"))
    location = str(address or "").strip()
    if not location:
        location = "no especificada; confirma con el negocio"
    else:
        location = escape(location)
    return f"📍 Negocio: {name}\n📍 Dirección: {location}"
