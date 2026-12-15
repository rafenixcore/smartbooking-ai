"""
Agent Service - NLU con GPT-4o-mini para WhatsApp Bot
"""
import logging
import unicodedata
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.responses import JSONResponse

import sentry_sdk
from fastapi.middleware.cors import CORSMiddleware
from app.config import config
from app.api import (
    auth,
    password_reset,
    platform_auth,
    platform_invitations,
    platform_businesses,
    platform_audit,
    platform_metrics,
    owners,
    businesses,
    services,
    customers,
    appointments,
    schedules,
    dashboard,
    internal_jobs,
)
from app.services import db_service, whatsapp_client, conversation_manager
from app.core.database import AsyncSessionLocal
from app.services.background_tasks import (
    process_appointment_reminders,
    process_waitlist_expiration,
)
from app.services.telegram_inbound import process_telegram_update
from app.services.shared_usage_limits import (
    API_REQUEST_LIMIT,
    API_WINDOW_SECONDS,
    api_limit_identity,
    consume_api_request,
    is_webhook_path,
    purge_stale_counters,
)
from app.services.shared_usage_limits import consume_daily_quota
from app.services.guided_menu_router import (
    execute_guided_route,
    route_guided_message,
)
from app.services.whatsapp_renderer import render_bot_reply, strip_html
from app.core.response_builder import BotReply
from app.services.idempotency import should_process_channel_event
from app.services import inbound_events
from app.services.message_ledger import record_outbound_response, record_whatsapp_status_payload
from app.utils.channel_phone import normalize_channel_phone
from app.core.scheduler import start_scheduler, shutdown_scheduler, scheduler
from app.core.webhook_security import telegram_secret_is_valid

logger = logging.getLogger(__name__)


def _visible_business_options(businesses):
    """Build the same clipped labels that WhatsApp will display, to detect collisions."""
    options = []
    for business in businesses:
        name = " ".join(str(business.get("name") or "").split()) or "Negocio sin nombre registrado"
        address = " ".join(str(business.get("address") or "").split())
        title = whatsapp_client._clip(name, 24)
        description = whatsapp_client._clip(
            address or "Sin dirección registrada", 72
        )
        options.append({
            "business": business,
            "title": title,
            "description": description,
            "visible_key": (title.casefold(), description.casefold()),
        })
    return options


def _business_options_are_distinguishable(options):
    visible_keys = [option["visible_key"] for option in options]
    return len(visible_keys) == len(set(visible_keys))


async def _send_owner_business_choices(
    phone_number, phone_number_id, options, binding_version, page=0, event_id=None
):
    page_size = 10 if len(options) <= 10 else 8
    page_count = max(1, (len(options) + page_size - 1) // page_size)
    page = max(0, min(page, page_count - 1))
    start = page * page_size
    visible = options[start : start + page_size]
    rows = [
        {
            "id": f"owner-business:{binding_version}:{option['business']['id']}",
            "title": option["title"],
            "description": option["description"],
        }
        for option in visible
    ]
    if page_count > 1 and page > 0:
        rows.insert(0, {
            "id": f"owner-business-page:{binding_version}:{page - 1}",
            "title": "Página anterior",
            "description": "Ver los negocios anteriores",
        })
    if page_count > 1 and page < page_count - 1:
        rows.append({
            "id": f"owner-business-page:{binding_version}:{page + 1}",
            "title": "Más negocios",
            "description": f"Página {page + 2} de {page_count}",
        })
    args = dict(
        to=phone_number, body_text="¿En cuál negocio quieres reservar? Elige una opción.",
        sections=[{"title": "Negocios", "rows": rows}], phone_number_id=phone_number_id,
    )
    if event_id is None:
        await whatsapp_client.send_list_message(**args)
    else:
        await _send_channel_reply(event_id, None, "list", args)


async def _send_channel_reply(event_id: int, business_id: int | None, kind: str, args: dict):
    await inbound_events.prepare_reply(event_id, {"kind": kind, "args": args}, business_id)
    return await _send_prepared_reply(event_id)


async def _send_prepared_reply(event_id: int):
    payload = await inbound_events.begin_send(event_id)
    if payload is None:
        return None
    operation = {
        "text": whatsapp_client.send_text_message,
        "list": whatsapp_client.send_list_message,
        "button": whatsapp_client.send_interactive_buttons,
    }[payload["kind"]]
    try:
        response = await operation(**payload["args"])
        await inbound_events.finish_send(event_id, response)
        return response
    except Exception:
        await inbound_events.fail(event_id)
        raise


def _effect_reply(kind: str | None, effect: dict | None) -> BotReply:
    effect = effect or {}
    reference = f" #{effect['id']}" if effect.get("id") else ""
    descriptions = {
        "create_appointment": "Tu cita quedó registrada",
        "update_appointment": "El cambio de tu cita quedó registrado",
        "cancel_appointment": "La cancelación de tu cita quedó registrada",
    }
    return BotReply(
        f"{descriptions.get(kind, 'Tu solicitud quedó registrada')}{reference}. "
        "Consulta tus citas para ver su estado actual."
    )


def _parse_owner_business_choice(payload_id, businesses, binding_version):
    prefix = f"owner-business:{binding_version}:"
    if not isinstance(payload_id, str) or not payload_id.startswith(prefix):
        return None
    try:
        selected_id = int(payload_id[len(prefix):])
    except (TypeError, ValueError):
        return None
    return next(
        (business for business in businesses if business.get("id") == selected_id),
        None,
    )

# Sentry initialization
if config.SENTRY_DSN:
    sentry_sdk.init(
        dsn=config.SENTRY_DSN,
        traces_sample_rate=1.0,
        profiles_sample_rate=1.0,
    )

@asynccontextmanager
async def lifespan(app: FastAPI):
    if config.CRON_EXTERNAL:
        # Fase 4 MVP: el cron externo (Railway) dispara /internal/jobs/*;
        # el APScheduler en proceso queda desactivado.
        logger.info("CRON_EXTERNAL=true: APScheduler desactivado, cron externo activo")
        yield
        return

    # Startup: Start APScheduler and add jobs
    start_scheduler()

    # Run reminders every 30 minutes
    scheduler.add_job(process_appointment_reminders, 'interval', minutes=15, id='reminders_job', replace_existing=True)

    # MVP (fase 1): waitlist diferida tras flag — solo se crea el job si está activa
    if config.WAITLIST_ENABLED:
        scheduler.add_job(process_waitlist_expiration, 'interval', minutes=60, id='waitlist_job', replace_existing=True)

    scheduler.add_job(purge_stale_counters, 'interval', hours=24, id='purge_rate_limit_counters', replace_existing=True)

    # Agenda diaria del owner (8:00) diferida post-MVP: el código queda en
    # background_tasks.py pero el job no se registra (cron externo tampoco lo usa)

    yield

    # Shutdown: Stop scheduler
    shutdown_scheduler()

app = FastAPI(title="SmartBooking AI - Agent Service", lifespan=lifespan)

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    if (
        config.DISABLE_USAGE_LIMITS
        or request.method == "OPTIONS"
        or is_webhook_path(path)
        or not path.startswith("/api/")
    ):
        return await call_next(request)
    client_ip = request.client.host if request.client else "unknown"
    identity = api_limit_identity(request.headers.get("Authorization"), client_ip)
    try:
        count = await consume_api_request(identity)
    except Exception as exc:
        # The application request can still apply its own authentication and
        # transaction guards if the limiter store is temporarily unavailable.
        logger.warning("api_rate_limit_store_unavailable error=%s", type(exc).__name__)
        return await call_next(request)
    if count > API_REQUEST_LIMIT:
        return JSONResponse(
            status_code=429,
            content={"detail": "Demasiadas solicitudes para esta cuenta u origen. Intenta en un minuto."},
            headers={"Retry-After": str(API_WINDOW_SECONDS)},
        )
    response = await call_next(request)
    return response

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Health check"""
    return {"status": "ok", "service": "api-backend"}


@app.get("/api", include_in_schema=False)
@app.get("/api/", include_in_schema=False)
async def api_root():
    """Evita 404 al abrir /api o /api/ en el navegador o al probar el túnel."""
    return {
        "service": "SmartBooking API",
        "docs": "/docs",
        "redoc": "/redoc",
        "openapi_json": "/openapi.json",
        "health": "/",
    }


app.include_router(auth.router, prefix="/api/auth", tags=["Auth"])
app.include_router(password_reset.router, prefix="/api/auth", tags=["Password Reset"])
app.include_router(platform_auth.router, prefix="/api/platform/auth", tags=["Platform Auth"])
app.include_router(platform_invitations.router, prefix="/api/platform/invitations", tags=["Platform Invitations"])
app.include_router(platform_businesses.router, prefix="/api/platform/businesses", tags=["Platform Businesses"])
app.include_router(platform_audit.router, prefix="/api/platform/audit", tags=["Platform Audit"])
app.include_router(platform_metrics.router, prefix="/api/platform/metrics", tags=["Platform Metrics"])
app.include_router(owners.router, prefix="/api/owners", tags=["Owners"])
app.include_router(businesses.router, prefix="/api/businesses", tags=["Businesses"])
app.include_router(services.router, prefix="/api/businesses", tags=["Services"])
app.include_router(customers.router, prefix="/api/businesses", tags=["Customers"])
app.include_router(appointments.router, prefix="/api/businesses", tags=["Appointments"])
app.include_router(schedules.router, prefix="/api", tags=["Schedules"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Dashboard"])
app.include_router(internal_jobs.router)


def _meta_challenge_response(request: Request) -> Response:
    """Handshake GET de Meta: ?hub.mode=subscribe&hub.verify_token=...&hub.challenge=...

    Meta espera el challenge como string crudo (puede ser alfanumérico); devolver
    int() o JSON rompería la verificación en algunos casos.
    """
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if (
        mode == "subscribe"
        and token == config.META_VERIFY_TOKEN
        and challenge is not None
    ):
        return Response(content=str(challenge), media_type="text/plain")

    raise HTTPException(status_code=403, detail="Verification failed")


@app.get("/webhooks/whatsapp")
async def verify_webhook_callback(request: Request):
    """Verificación en la callback URL configurada en Meta.

    Meta hace el GET de verificación exactamente sobre la callback URL, no sobre
    una subruta. Antes solo existía `/webhooks/whatsapp/verify`, así que la
    verificación desde el App Dashboard fallaba con CALLBACK_VERIFICATION_FAILED.
    Esta ruta convive con el POST del webhook en la misma URL.
    """
    return _meta_challenge_response(request)


@app.get("/webhooks/whatsapp/verify")
async def verify_webhook(request: Request):
    """Alias histórico de la verificación (se mantiene por compatibilidad)."""
    return _meta_challenge_response(request)


@app.post("/webhooks/telegram")
async def telegram_webhook(request: Request):
    """Webhook Telegram: un solo bot, tenant por vínculo usuario↔negocio."""
    if not config.TELEGRAM_ENABLED:
        raise HTTPException(status_code=410, detail="Telegram está temporalmente desactivado")
    # Si TELEGRAM_WEBHOOK_SECRET está configurado, solo se acepta la cabecera
    # que Telegram firma con ese valor. Sin la variable, el bot sigue igual.
    if not telegram_secret_is_valid(
        request.headers.get("X-Telegram-Bot-Api-Secret-Token"),
        config.TELEGRAM_WEBHOOK_SECRET,
    ):
        logger.warning("Webhook Telegram rechazado: secret token inválido")
        raise HTTPException(status_code=403, detail="Forbidden")

    try:
        payload = await request.json()
    except Exception:
        logger.warning("Webhook Telegram: payload no es JSON válido")
        raise HTTPException(status_code=400, detail="Bad Request") from None

    try:
        return await process_telegram_update(payload)
    except Exception:
        # El detalle se queda en el log: la respuesta al cliente es genérica.
        logger.exception("Error en webhook Telegram")
        return {"status": "error"}


@app.post("/webhooks/whatsapp")
async def whatsapp_webhook(request: Request):
    """
    Webhook principal para recibir mensajes de WhatsApp

    Flow:
    1. Validar firma Meta
    2. Extraer mensaje
    3. Obtener contexto de conversación
    4. Resolver una opción guiada del cliente
    5. Ejecutar la operación validada para esa opción
    6. Enviar respuesta por WhatsApp
    7. Guardar en contexto
    """
    event_id = None
    event_token = None
    incoming_message = False
    try:
        # 1. Validar firma de Meta
        body = await request.body()
        signature = request.headers.get("X-Hub-Signature-256", "")

        if not whatsapp_client.validate_signature(body, signature):
            raise HTTPException(status_code=403, detail="Invalid signature")

        # 2. Parsear payload
        payload = await request.json()

        # Un callback puede contener varios estados. La evidencia se confirma
        # antes de responder 200 para que Meta pueda reintentar si falla la BD.
        try:
            async with AsyncSessionLocal() as db:
                ledger_result = await record_whatsapp_status_payload(db, payload)
                await db.commit()
        except Exception as exc:
            logger.exception("wa_ledger_status_failed")
            raise HTTPException(status_code=503, detail="Estado no registrado") from exc
        if ledger_result.unresolved:
            logger.warning("wa_status_unresolved count=%s", ledger_result.unresolved)

        # 3. Extraer mensaje
        message_data = whatsapp_client.extract_message_from_webhook(payload)

        if not message_data:
            # No es un mensaje válido
            return {"status": "ok"}

        if message_data.get("type") == "status_update":
            # El estado ya quedó registrado; no es un mensaje entrante.
            logger.info(
                "wa_status_update status=%s wamid=%s business_phone=%s recorded=%s",
                message_data.get("status"),
                message_data.get("message_id"),
                message_data.get("business_phone_number_id"),
                ledger_result.recorded,
            )
            return {"status": "ok"}
        incoming_message = True

        # Meta manda `from` en E.164 con formato libre (puede traer +, espacios…);
        # normalizar como punto único de entrada (clientes, contexto e idempotencia).
        phone_number = normalize_channel_phone(message_data["from"])
        # Respuesta interactiva (button_reply/list_reply): se rutea por el id
        # estructurado (nunca por el título visible, que es solo texto).
        payload_id = message_data.get("list_payload") or message_data.get("button_payload")
        message_text = payload_id if payload_id else (message_data.get("text") or "")
        message_id = message_data["message_id"]

        # 4. Resolver el Phone Number ID en el ámbito del dueño.
        phone_number_id = message_data["business_phone_number_id"]
        business_info = await db_service.get_business_by_phone_id(phone_number_id)

        if not business_info:
            print(f"Business not found for phone_number_id: {phone_number_id}")
            return {"status": "error", "message": "Business not found"}

        admission = await inbound_events.admit(
            provider_event_id=message_id,
            owner_id=business_info.get("owner_id"),
            phone_number_id=phone_number_id,
            sender=phone_number,
        )
        event_id = admission.event_id
        if admission.action == "done":
            return {"status": "ok"}
        if admission.action == "busy":
            raise HTTPException(status_code=503, detail="Evento en proceso; reintentar")
        try:
            await whatsapp_client.mark_as_read(message_id, phone_number_id)
        except Exception:
            logger.warning("wa_mark_read_failed event=%s", event_id)
        if admission.action == "reply":
            await _send_prepared_reply(event_id)
            return {"status": "ok"}
        if admission.action == "effect":
            effect_reply = _effect_reply(admission.effect_kind, admission.effect_result)
            await _send_channel_reply(event_id, admission.business_id, "text", dict(
                to=phone_number,
                message=strip_html(str(effect_reply)),
                phone_number_id=phone_number_id,
            ))
            return {"status": "ok"}
        event_token = inbound_events.activate_event(event_id)

        if "owner_id" in business_info:
            active_businesses = [
                item for item in business_info.get("businesses", [])
                if item.get("is_active", True)
            ]
            if not active_businesses:
                await _send_channel_reply(event_id, None, "text", dict(
                    to=phone_number,
                    message="No hay negocios disponibles para atender citas en este momento.",
                    phone_number_id=phone_number_id,
                ))
                return {"status": "ok"}
            owner_id = business_info["owner_id"]
            binding_version = business_info["binding_version"]
            selection = await db_service.get_owner_whatsapp_selection(
                owner_id, phone_number
            )
            active_ids = {item["id"] for item in active_businesses}
            selected_id = None
            if (
                selection
                and selection.get("binding_version") == binding_version
                and selection.get("selected_business_id") in active_ids
            ):
                selected_id = selection["selected_business_id"]
            selection_needs_confirmation = bool(
                selection
                and (
                    selection.get("binding_version") != binding_version
                    or selection.get("selected_business_id") not in active_ids
                )
            )
            if len(active_businesses) > 1 or selection_needs_confirmation:
                payload_id = message_data.get("list_payload")
                switch_command = " ".join(
                    unicodedata.normalize(
                        "NFKD", str(message_data.get("text") or "")
                    ).encode("ascii", "ignore").decode("ascii").casefold().split()
                )
                if selected_id is not None and switch_command in {
                    "cambiar negocio",
                    "cambiar de negocio",
                    "otro negocio",
                    "seleccionar negocio",
                }:
                    options = _visible_business_options(active_businesses)
                    if _business_options_are_distinguishable(options):
                        await _send_owner_business_choices(
                            phone_number, phone_number_id, options, binding_version, event_id=event_id
                        )
                    else:
                        await _send_channel_reply(event_id, None, "text", dict(
                            to=phone_number,
                            message=(
                                "No podemos distinguir estos negocios con los nombres y "
                                "direcciones registrados. Pide al dueño que corrija esos "
                                "datos visibles antes de reservar."
                            ),
                            phone_number_id=phone_number_id,
                        ))
                    return {"status": "ok"}

                page_prefix = f"owner-business-page:{binding_version}:"
                if isinstance(payload_id, str) and payload_id.startswith(page_prefix):
                    try:
                        page = int(payload_id[len(page_prefix):])
                    except ValueError:
                        page = 0
                    options = _visible_business_options(active_businesses)
                    if not _business_options_are_distinguishable(options):
                        await _send_channel_reply(event_id, None, "text", dict(
                            to=phone_number,
                            message=(
                                "No podemos distinguir estos negocios con los nombres y "
                                "direcciones registrados. Pide al dueño que corrija esos "
                                "datos visibles antes de reservar."
                            ),
                            phone_number_id=phone_number_id,
                        ))
                        return {"status": "ok"}
                    await _send_owner_business_choices(
                        phone_number, phone_number_id, options, binding_version, page, event_id=event_id
                    )
                    return {"status": "ok"}

                choice = _parse_owner_business_choice(
                    payload_id, active_businesses, binding_version
                )
                if choice is not None:
                    await db_service.save_owner_whatsapp_selection(
                        owner_id,
                        phone_number,
                        choice["id"],
                        binding_version,
                    )
                    business_id = choice["id"]
                    # El saludo inicia el menú guiado normal del negocio recién elegido.
                    message_text = "hola"

                elif isinstance(payload_id, str) and payload_id.startswith("owner-business"):
                    options = _visible_business_options(active_businesses)
                    if _business_options_are_distinguishable(options):
                        await _send_owner_business_choices(
                            phone_number, phone_number_id, options, binding_version, event_id=event_id
                        )
                    else:
                        await _send_channel_reply(event_id, None, "text", dict(
                            to=phone_number,
                            message=(
                                "No podemos distinguir estos negocios con los nombres y "
                                "direcciones registrados. Pide al dueño que corrija esos "
                                "datos visibles antes de reservar."
                            ),
                            phone_number_id=phone_number_id,
                        ))
                    return {"status": "ok"}

                elif selected_id is None:
                    options = _visible_business_options(active_businesses)
                    if not _business_options_are_distinguishable(options):
                        await _send_channel_reply(event_id, None, "text", dict(
                            to=phone_number,
                            message=(
                                "No podemos distinguir estos negocios con los nombres y "
                                "direcciones registrados. Pide al dueño que corrija esos "
                                "datos visibles antes de reservar."
                            ),
                            phone_number_id=phone_number_id,
                        ))
                        return {"status": "ok"}
                    await _send_owner_business_choices(
                        phone_number, phone_number_id, options, binding_version, event_id=event_id
                    )
                    return {"status": "ok"}
                else:
                    # La versión y pertenencia del negocio elegido se comprueban
                    # contra la resolución vigente antes de abrir cualquier dato tenant.
                    business_id = selected_id
            else:
                business_id = active_businesses[0]["id"]
        else:
            # Compatibilidad de los adaptadores antiguos durante el corte:
            # el resolver SQL vigente devuelve siempre la forma por dueño.
            business_id = business_info["id"]

        await inbound_events.set_business(event_id, business_id)

        # 4. Obtener contexto y decidir ruta guiada antes de contar cuota IA.
        context = admission.context_snapshot or await conversation_manager.get_context(business_id, phone_number)
        await inbound_events.save_context(event_id, context)
        decision = route_guided_message(message_text, context)

        quota = await consume_daily_quota(
            business_id=business_id,
            user_channel_id=phone_number,
            is_ai_message=decision.uses_ai,
            source="whatsapp",
            total_limit=config.TG_DAILY_TOTAL_LIMIT,
            ai_limit=config.TG_DAILY_AI_LIMIT,
        )
        if not quota["allowed"] and (context.get("state") or "idle") == "idle":
            await _send_channel_reply(event_id, business_id, "text", dict(
                to=phone_number,
                message=quota["message"],
                phone_number_id=message_data["business_phone_number_id"],
            ))
            return {"status": "ok"}

        resp = await execute_guided_route(business_id, phone_number, decision, context)
        effect_kind, effect_result = await inbound_events.get_effect(event_id)
        if effect_result is not None and (not resp or "problema" in str(resp).casefold()):
            resp = _effect_reply(effect_kind, effect_result)
        if resp:
            logger.info(
                "wa_route guided_router kind=%s business=%s user=%s",
                decision.kind,
                business_id,
                phone_number,
            )
            await conversation_manager.save_message(
                business_id, phone_number, "user", message_text
            )
            # Decisión #7: las decisiones van SIEMPRE en interactivos nativos
            # (reply buttons ≤3 / list ≤10), nunca menús numerados de texto.
            render = render_bot_reply(resp)
            pid = message_data["business_phone_number_id"]
            if render.kind == "list":
                await _send_channel_reply(event_id, business_id, "list", dict(
                    to=phone_number,
                    body_text=render.text,
                    sections=render.sections,
                    phone_number_id=pid,
                ))
            elif render.kind == "button":
                await _send_channel_reply(event_id, business_id, "button", dict(
                    to=phone_number,
                    body_text=render.text,
                    buttons=render.buttons,
                    phone_number_id=pid,
                ))
            else:
                await _send_channel_reply(event_id, business_id, "text", dict(
                    to=phone_number,
                    message=render.text,
                    phone_number_id=pid,
                ))
            await conversation_manager.save_message(
                business_id, phone_number, "assistant", resp
            )
            return {"status": "ok"}

        raise RuntimeError("La ruta guiada no produjo respuesta")

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error en webhook WhatsApp")
        state = None
        if event_id is not None:
            try:
                state = await inbound_events.fail(event_id)
            except Exception:
                logger.exception("wa_event_recovery_state_failed event=%s", event_id)
        if state == "delivery_unknown":
            return {"status": "delivery_unknown"}
        if state == "completed":
            return {"status": "ok"}
        if incoming_message:
            raise HTTPException(status_code=503, detail="Evento no completado; reintentar") from None
        return {"status": "error"}
    finally:
        if event_token is not None:
            inbound_events.reset_event(event_token)


async def _send_whatsapp_and_record(business_id: int, operation):
    """Guarda el ID de Meta sin repetir un envío que ya fue aceptado."""
    response = await operation
    try:
        async with AsyncSessionLocal() as db:
            if await record_outbound_response(db, business_id, response):
                await db.commit()
    except Exception:
        # El mensaje ya salió; un error de bitácora no debe reenviarlo.
        logger.exception("wa_ledger_outbound_failed business=%s", business_id)
    return response
