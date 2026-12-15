from app.prompts.system_prompt import get_system_prompt


def test_greeting_example_uses_business_services_without_sector_assumptions():
    prompt = get_system_prompt(
        business_name="Centro de atención",
        services=[{"name": "Consulta inicial", "price": 50, "duration_minutes": 30}],
        schedule_info="Lunes a viernes",
    )

    assert "Corte de Cabello" not in prompt
    assert "servicios disponibles" in prompt
