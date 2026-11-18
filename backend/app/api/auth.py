from fastapi import APIRouter, Depends, HTTPException, status, Request, Header, Body
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
from slowapi.util import get_remote_address
from app.core.database import get_db
from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
    store_refresh_token,
    get_refresh_token_user,
    delete_refresh_token,
    generate_csrf_token,
    store_csrf_token,
    anonymize_email,
    verify_setup_token,
    get_setup_token,
    sanitize_text,
    blacklist_token,
    generate_password_reset_token,
    store_password_reset_token,
    get_password_reset_user,
    delete_password_reset_token,
    generate_oauth_state,
    store_oauth_state,
    consume_oauth_state,
)
from app.core.dependencies import get_current_user, verify_csrf
from app.core.config import settings, get_error_message
from app.core.password_validator import validate_password_strength
from app.models.user import User
from app.models.role import Role
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    LoginResponse,
    RefreshTokenRequest,
    LogoutRequest,
    MagicLinkRequest,
    RecuperarPasswordRequest,
    RestablecerPasswordRequest,
)
from app.schemas.user import UserOut, UserPasswordReset, UserChangePassword, UserUpdate
from app.core.logger import get_logger, ErrorCodes
from app.utils.user_helpers import build_user_out
from app.utils.role_helpers import has_admin_users, build_access_payload
from app.utils.rate_limit_helpers import apply_rate_limit
from app.services.microsoft_oauth import (
    build_microsoft_authorization_url,
    exchange_code_for_microsoft_user,
    ensure_microsoft_oauth_enabled,
)
from typing import Optional
from urllib.parse import urlencode, urlparse, urlunparse
import hashlib
import uuid

logger = get_logger(__name__)

router = APIRouter()

def get_rate_limit_key_login(request: Request, login_data: LoginRequest = None):
    """Obtiene la clave para rate limiting de login (IP + email + user-agent)"""
    ip = get_remote_address(request)
    user_agent = request.headers.get("user-agent", "unknown")[:50]
    ua_hash = hashlib.sha256(user_agent.encode()).hexdigest()[:16]
    
    if login_data and login_data.email:
        # Anonimizar email para evitar exponerlo en logs de rate limiting
        email = anonymize_email(login_data.email.lower())
        return f"login:{ip}:{email}:{ua_hash}"
    return f"login:{ip}:{ua_hash}"

def get_rate_limit_key_refresh(request: Request):
    """Obtiene la clave para rate limiting de refresh (IP + user-agent)"""
    ip = get_remote_address(request)
    user_agent = request.headers.get("user-agent", "unknown")[:50]
    ua_hash = hashlib.sha256(user_agent.encode()).hexdigest()[:16]
    return f"refresh:{ip}:{ua_hash}"

def get_rate_limit_key_create_first_admin(request: Request, register_data: RegisterRequest = None):
    """Obtiene la clave para rate limiting de create-first-admin (IP + email + user-agent)"""
    ip = get_remote_address(request)
    user_agent = request.headers.get("user-agent", "unknown")[:50]
    ua_hash = hashlib.sha256(user_agent.encode()).hexdigest()[:16]
    
    if register_data and register_data.email:
        # Anonimizar email para evitar exponerlo en logs de rate limiting
        email = anonymize_email(register_data.email.lower())
        return f"create_first_admin:{ip}:{email}:{ua_hash}"
    return f"create_first_admin:{ip}:{ua_hash}"

def is_https_request(request: Request) -> bool:
    """
    Detecta si la petición es HTTPS de manera robusta.
    Verifica múltiples headers comunes de proxies y asume HTTPS en producción.
    """
    # En producción, asumir siempre HTTPS
    if settings.ENVIRONMENT == "production":
        return True
    
    # Verificar esquema de la URL
    if request.url.scheme == "https":
        return True
    
    # Verificar headers comunes de proxies
    forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
    if forwarded_proto == "https":
        return True
    
    # Verificar otros headers comunes
    forwarded_ssl = request.headers.get("x-forwarded-ssl", "").lower()
    if forwarded_ssl == "on":
        return True
    
    # Verificar header de Azure (si está desplegado en Azure)
    front_end_https = request.headers.get("front-end-https", "").lower()
    if front_end_https == "on":
        return True
    
    # Verificar header X-Forwarded-Protocol
    forwarded_protocol = request.headers.get("x-forwarded-protocol", "").lower()
    if forwarded_protocol == "https":
        return True
    
    return False

def get_cookie_config(request: Request) -> dict:
    """
    Obtiene la configuración de cookies para peticiones cross-origin.
    Retorna un diccionario con secure y samesite apropiados.
    """
    is_https = is_https_request(request)
    is_production = settings.ENVIRONMENT == "production"
    
    # En producción o HTTPS, usar Secure=True y SameSite=None para cross-origin
    use_secure = is_https or is_production
    same_site_value = "none" if use_secure else "lax"
    
    # Log para debug (solo en desarrollo)
    if settings.ENVIRONMENT != "production":
        logger.debug(
            f"Cookie config - HTTPS: {is_https}, Production: {is_production}, "
            f"Secure: {use_secure}, SameSite: {same_site_value}, "
            f"Scheme: {request.url.scheme}, "
            f"X-Forwarded-Proto: {request.headers.get('x-forwarded-proto', 'N/A')}"
        )
    
    return {
        "secure": use_secure,
        "samesite": same_site_value
    }


def _apply_session_cookies(response: Response, request: Request, user: User) -> dict:
    from app.core.tenancy import current_tenant_id

    access_token = create_access_token(data={"sub": user.id, "tid": current_tenant_id()})
    refresh_token = create_refresh_token()
    store_refresh_token(refresh_token, user.id)
    csrf_token = generate_csrf_token()
    store_csrf_token(csrf_token, user.id)

    cookie_config = get_cookie_config(request)
    use_secure = cookie_config["secure"]
    same_site_value = cookie_config["samesite"]
    max_age_access = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    max_age_refresh = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    max_age_csrf = 3600

    response.set_cookie(
        key="access_token",
        value=access_token,
        max_age=max_age_access,
        httponly=True,
        secure=use_secure,
        samesite=same_site_value,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        max_age=max_age_refresh,
        httponly=True,
        secure=use_secure,
        samesite=same_site_value,
        path="/",
    )
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        max_age=max_age_csrf,
        httponly=False,
        secure=use_secure,
        samesite=same_site_value,
        path="/",
    )
    if not getattr(user, "is_superadmin", False):
        # CWP 5.0: solo el superadmin cambia de empresa/departamento; se limpia cualquier resto.
        response.delete_cookie(key="cwp_tenant", path="/")
        response.delete_cookie(key="cwp_dept", path="/")
    response.headers["X-CSRF-Token"] = csrf_token
    response.headers["X-Access-Token"] = access_token
    response.headers["X-Refresh-Token"] = refresh_token
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "csrf_token": csrf_token,
    }


def _build_frontend_url(path: str) -> str:
    base = settings.frontend_base_url
    normalized = path if path.startswith("/") else f"/{path}"
    return f"{base}{normalized}" if base else normalized


def _build_oauth_error_redirect(reason: str) -> RedirectResponse:
    return RedirectResponse(
        url=f"{_build_frontend_url('/login')}?oauth_error={reason}",
        status_code=status.HTTP_302_FOUND,
    )


def _microsoft_success_redirect() -> str:
    if settings.MICROSOFT_SUCCESS_REDIRECT_URL.strip():
        return settings.MICROSOFT_SUCCESS_REDIRECT_URL.strip()
    return _build_frontend_url("/app")


def _check_login_tenant(db: Session, user: User) -> None:
    """Sin empresa (dominio raíz) o sin membresía: se indica a qué empresas puede entrar."""
    from app.core.tenancy import current_tenant_id
    from app.services.tenant_service import membership, tenant_url, user_tenants

    tid = current_tenant_id()
    if user.is_superadmin:
        return
    if tid:
        m = membership(db, user.id, tid)
        if m is not None and m.is_active:
            return
    empresas = [{"slug": t.slug, "nombre": t.name, "url": tenant_url(t.slug, "/login")} for t in user_tenants(db, user.id)]
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT if empresas else status.HTTP_403_FORBIDDEN,
        detail={"message": "Entra desde la dirección de tu empresa" if empresas else "No perteneces a esta empresa",
                "empresas": empresas},
    )


@router.post("/login", response_model=LoginResponse)
async def login(
    request: Request,
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    """Login de usuario"""
    # Aplicar rate limiting usando helper centralizado con Redis
    rate_limit_key = get_rate_limit_key_login(request, login_data)
    
    # Log de intento de login (antes de rate limiting para tener contexto)
    ip = get_remote_address(request)
    logger.debug(
        "Intento de login recibido",
        extra_data={
            "ip": ip,
            "has_email": bool(login_data and login_data.email),
            "endpoint": "/auth/login"
        }
    )
    
    try:
        await apply_rate_limit(
            request,
            "10/minute",
            lambda: rate_limit_key,
            "Demasiados intentos de login. Intenta más tarde.",
            fail_open=True  # Permitir si Redis no está disponible (no bloquear usuarios legítimos)
        )
    except HTTPException as e:
        # Si es rate limit excedido, log de seguridad anonimizado
        if e.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            retry_after = e.headers.get("Retry-After", "60") if e.headers else "60"
            logger.log_security_event(
                "rate_limit_exceeded_login",
                {
                    "ip": ip,
                    "endpoint": "/auth/login",
                    "retry_after": retry_after,
                    "key_prefix": rate_limit_key[:50] if rate_limit_key else "unknown"
                },
                "warning"
            )
        raise
    email_lower = login_data.email.lower()
    logger.info("Intento de login", extra_data={"email_anon": anonymize_email(email_lower)})
    
    # Buscar usuario
    user = db.query(User).filter(User.email == email_lower).first()
    if not user:
        logger.log_security_event(
            "login_failed_user_not_found",
            {"email_anon": anonymize_email(email_lower)},
            "warning"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales inválidas"
        )
    
    # Verificar contraseña
    try:
        password_valid = verify_password(login_data.password, user.hashed_password)
    except Exception as e:
        logger.error(
            "Error técnico al verificar contraseña",
            ErrorCodes.INTERNAL_ERROR,
            exc_info=e
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al verificar contraseña"
        )
    
    if not password_valid:
        logger.log_security_event(
            "login_failed_invalid_password",
            {"user_id": str(user.id), "email_anon": anonymize_email(user.email)},
            "warning"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales inválidas"
        )
    
    # Verificar si está activo
    if not user.is_active:
        logger.log_security_event(
            "login_failed_user_inactive",
            {"user_id": str(user.id), "email_anon": anonymize_email(user.email)},
            "warning"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario desactivado"
        )
    
    # Multiempresa: el usuario debe pertenecer a la empresa de la dirección desde la que entra
    _check_login_tenant(db, user)

    # Actualizar last_login_at
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    logger.log_security_event(
        "login_success",
        {"user_id": str(user.id), "email_anon": anonymize_email(user.email)},
        "info"
    )
    
    user_data = build_user_out(user, db)
    login_response = LoginResponse(
        token_type="bearer",
        password_reset_required=user.password_reset_required,
        user=user_data,
    )
    response = JSONResponse(content=jsonable_encoder(login_response))
    _apply_session_cookies(response, request, user)
    return response


@router.get("/oauth/microsoft/status", response_model=dict)
async def microsoft_oauth_status():
    """Indica si el login con Microsoft está disponible (sin secretos)."""
    return {"enabled": settings.microsoft_oauth_configured}


@router.get("/oauth/microsoft/url", response_model=dict)
async def get_microsoft_oauth_url():
    """URL de autorización de Microsoft Entra ID."""
    ensure_microsoft_oauth_enabled()
    state = generate_oauth_state()
    store_oauth_state(state, "microsoft")
    return {"authorization_url": build_microsoft_authorization_url(state)}


@router.get("/oauth/microsoft/callback")
async def microsoft_oauth_callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Callback OAuth. Entra redirige a /oauth/callback o /api/auth/oauth/microsoft/callback."""
    ensure_microsoft_oauth_enabled()

    if error:
        logger.log_security_event(
            "microsoft_oauth_error_returned",
            {"error": error},
            "warning",
        )
        return _build_oauth_error_redirect("access_denied")

    if not state or not consume_oauth_state(state, "microsoft"):
        logger.log_security_event("microsoft_oauth_state_invalid", {"state": state}, "warning")
        return _build_oauth_error_redirect("invalid_state")

    if not code:
        logger.log_security_event("microsoft_oauth_missing_code", {}, "warning")
        return _build_oauth_error_redirect("missing_code")

    try:
        microsoft_profile = await exchange_code_for_microsoft_user(code)
    except HTTPException as exc:
        reason = "domain_blocked" if exc.status_code == 403 else "microsoft_error"
        logger.log_security_event(
            "microsoft_oauth_exchange_failed",
            {"detail": str(exc.detail)},
            "warning",
        )
        return _build_oauth_error_redirect(reason)

    email = microsoft_profile["email"]
    user = db.query(User).filter(User.email == email).first()

    if user and not user.is_active:
        logger.log_security_event(
            "microsoft_oauth_user_inactive",
            {"user_id": str(user.id), "email_anon": anonymize_email(user.email)},
            "warning",
        )
        return _build_oauth_error_redirect("account_disabled")

    first_name = (
        sanitize_text(microsoft_profile.get("first_name"), max_length=120)
        if microsoft_profile.get("first_name")
        else None
    )
    last_name = (
        sanitize_text(microsoft_profile.get("last_name"), max_length=120)
        if microsoft_profile.get("last_name")
        else None
    )

    if not user:
        if not settings.MICROSOFT_AUTO_PROVISION:
            logger.log_security_event(
                "microsoft_oauth_user_not_provisioned",
                {"email_anon": anonymize_email(email)},
                "warning",
            )
            return _build_oauth_error_redirect("user_not_provisioned")

        role_name = (settings.MICROSOFT_DEFAULT_ROLE or "operador").strip()
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            logger.error(
                f"Rol por defecto '{role_name}' no encontrado para login Microsoft",
                ErrorCodes.INTERNAL_ERROR,
            )
            return _build_oauth_error_redirect("role_missing")

        user = User(
            email=email,
            hashed_password=get_password_hash(str(uuid.uuid4())),
            first_name=first_name,
            last_name=last_name,
            role_id=role.id,
            is_active=True,
            is_verified=True,
            locale="es",
            auth_provider="microsoft",
            oauth_provider_id=microsoft_profile.get("microsoft_id"),
            password_reset_required=False,
            avatar_url=microsoft_profile.get("avatar_url"),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        logger.log_security_event(
            "microsoft_oauth_user_created",
            {"user_id": str(user.id), "email_anon": anonymize_email(user.email)},
            "info",
        )
    else:
        updated = False
        microsoft_id = microsoft_profile.get("microsoft_id")
        if microsoft_id and user.oauth_provider_id != microsoft_id:
            user.oauth_provider_id = microsoft_id
            updated = True
        if user.auth_provider != "microsoft":
            user.auth_provider = "microsoft"
            updated = True
        if first_name and user.first_name != first_name:
            user.first_name = first_name
            updated = True
        if last_name and user.last_name != last_name:
            user.last_name = last_name
            updated = True
        if not user.is_verified:
            user.is_verified = True
            updated = True
        if microsoft_profile.get("avatar_url") is not None:
            user.avatar_url = microsoft_profile["avatar_url"]
            updated = True
        if updated:
            db.commit()
            db.refresh(user)

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    logger.log_security_event(
        "microsoft_oauth_login_success",
        {"user_id": str(user.id), "email_anon": anonymize_email(user.email)},
        "info",
    )

    success_url = _microsoft_success_redirect()
    redirect_response = RedirectResponse(url=success_url, status_code=status.HTTP_302_FOUND)
    tokens = _apply_session_cookies(redirect_response, request, user)
    parsed = urlparse(success_url)
    fragment = urlencode({
        "oauth_token": tokens["access_token"],
        "oauth_refresh": tokens["refresh_token"],
    })
    redirect_response.headers["Location"] = urlunparse(
        (parsed.scheme, parsed.netloc, parsed.path, parsed.params, parsed.query, fragment)
    )
    return redirect_response


# ─────────────────────────────── Magic link ─────────────────────────────────
# Acceso sin contraseña: POST /magic-link envía un correo con un enlace de un
# solo uso (15 min) que apunta a GET /magic-link/verify del backend. Tras
# validar, se redirige a la consola de la empresa con los tokens en el fragmento
# (mismo mecanismo que el callback de Microsoft).

@router.post("/magic-link", response_model=dict)
async def request_magic_link(
    request: Request,
    body: MagicLinkRequest,
    db: Session = Depends(get_db),
):
    """Pide un enlace de acceso. Respuesta genérica siempre: no revela si el
    email existe, está activo o pertenece a esta empresa."""
    ip = get_remote_address(request)
    try:
        await apply_rate_limit(
            request,
            "30/hour" if settings.ENVIRONMENT != "production" else "5/hour",
            lambda: f"magic_link:{ip}",
            "Demasiados intentos. Intenta más tarde.",
            fail_open=False,
        )
    except HTTPException as e:
        if e.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            logger.log_security_event(
                "rate_limit_exceeded_magic_link",
                {"ip": ip, "endpoint": "/auth/magic-link"},
                "warning",
            )
        raise

    from app.core.tenancy import current_tenant_id
    from app.services import magic_link as ml
    from app.services.mailer import send_magic_link
    from app.services.tenant_service import membership

    email_lower = body.email.lower().strip()
    tid = current_tenant_id()
    user = (
        db.query(User)
        .filter(User.email == email_lower, User.is_active == True, User.deleted_at.is_(None))  # noqa: E712
        .first()
    )
    allowed = user is not None and (
        user.is_superadmin
        or (tid and membership(db, user.id, tid) is not None
            and membership(db, user.id, tid).is_active)
    )
    url = None
    sent = False
    if allowed:
        try:
            token = ml.create_token(str(user.id), tid)
            url = ml.verify_url(token)
            sent = send_magic_link(db, user.email, url)
            logger.log_security_event(
                "magic_link_requested",
                {"user_id": str(user.id), "email_anon": anonymize_email(user.email), "sent": sent},
                "info",
            )
            if not sent and settings.ENVIRONMENT == "production":
                logger.error(
                    "Magic link no enviado: sin SMTP configurado",
                    ErrorCodes.INTERNAL_ERROR,
                    extra_data={"user_id": str(user.id)},
                )
        except Exception as exc:  # noqa: BLE001
            logger.error("Error emitiendo magic link", ErrorCodes.INTERNAL_ERROR, exc_info=exc)
            url = None

    resp = {"message": "Si el correo está registrado, recibirás un enlace de acceso."}
    if url and not sent and settings.ENVIRONMENT != "production":
        # PRE/desarrollo sin SMTP: el enlace viaja en la respuesta para poder probar.
        resp["dev_link"] = url
    return resp


@router.get("/magic-link/verify")
def verify_magic_link(
    request: Request,
    token: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Canjea el enlace del correo: sesión + redirección a la consola de la empresa."""
    from app.core.tenancy import system_scope
    from app.services import magic_link as ml
    from app.services.tenant_service import tenant_url

    def _fail(reason: str) -> RedirectResponse:
        logger.log_security_event("magic_link_failed", {"reason": reason}, "warning")
        return _build_oauth_error_redirect(f"magic_{reason}")

    if not token:
        return _fail("invalid")
    consumed = ml.consume_token(token)
    if not consumed:
        return _fail("expired")
    user_id, tenant_id = consumed

    # El tenant del token es el que manda: todas las consultas van en system_scope
    # porque el host por el que entra el clic puede no resolver empresa.
    from app.models.tenant import Tenant

    with system_scope():
        if tenant_id and not ml.user_in_tenant(db, user_id, tenant_id):
            return _fail("not_member")
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active or user.deleted_at is not None:
            return _fail("inactive")
        t = db.query(Tenant).filter(Tenant.id == tenant_id).first() if tenant_id else None
        slug = t.slug if t else None
    success_url = tenant_url(slug, "/app") if slug else _build_frontend_url("/app")

    # La sesión se emite con el tenant del token en contexto: el JWT lleva su tid.
    from app.core.tenancy import reset_current_tenant, set_current_tenant

    ctx_token = set_current_tenant(tenant_id) if tenant_id else None
    try:
        user.last_login_at = datetime.now(timezone.utc)
        if not user.is_verified:
            user.is_verified = True
        if user.auth_provider == "local":
            user.auth_provider = "magic_link"
        db.commit()
        logger.log_security_event(
            "magic_link_login_success",
            {"user_id": str(user.id), "email_anon": anonymize_email(user.email)},
            "info",
        )

        redirect_response = RedirectResponse(url=success_url, status_code=status.HTTP_302_FOUND)
        tokens = _apply_session_cookies(redirect_response, request, user)
    finally:
        if ctx_token is not None:
            reset_current_tenant(ctx_token)
    parsed = urlparse(success_url)
    fragment = urlencode({
        "oauth_token": tokens["access_token"],
        "oauth_refresh": tokens["refresh_token"],
    })
    redirect_response.headers["Location"] = urlunparse(
        (parsed.scheme, parsed.netloc, parsed.path, parsed.params, parsed.query, fragment)
    )
    return redirect_response


@router.delete("/delete-account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    request: Request,
    current_user: User = Depends(verify_csrf),
    db: Session = Depends(get_db)
):
    """
    Eliminar cuenta de usuario (Derecho al Olvido - GDPR).
    Elimina permanentemente todos los datos del usuario de la base de datos.
    """
    try:
        # Obtener access token de las cookies para blacklistearlo
        access_token = request.cookies.get("access_token")
        if access_token:
            try:
                from jose import jwt
                payload = jwt.decode(access_token, settings.JWT_SECRET, algorithms=["HS256"])
                if payload and "exp" in payload:
                    from datetime import datetime, timezone
                    exp_timestamp = payload["exp"]
                    current_timestamp = datetime.now(timezone.utc).timestamp()
                    expires_in = max(0, int(exp_timestamp - current_timestamp))
                    if expires_in > 0:
                        blacklist_token(access_token, expires_in)
            except Exception:
                pass
        
        # Eliminar todos los refresh tokens del usuario
        # Nota: Necesitamos obtener todos los refresh tokens del usuario desde Redis
        # Por simplicidad, eliminamos el refresh token actual si existe
        refresh_token = request.cookies.get("refresh_token")
        if refresh_token:
            delete_refresh_token(refresh_token)
        
        # Eliminar tokens CSRF del usuario
        # Nota: Los tokens CSRF se eliminan automáticamente al expirar, pero podríamos
        # implementar una limpieza más agresiva si es necesario
        
        # Log de seguridad antes de eliminar
        logger.log_security_event(
            "account_deleted",
            {
                "user_id": str(current_user.id),
                "email_anon": anonymize_email(current_user.email)
            },
            "info"
        )
        
        # Eliminar el usuario de la base de datos
        # Esto eliminará automáticamente las relaciones debido a CASCADE si están configuradas
        db.delete(current_user)
        db.commit()
        
        # Eliminar todas las cookies
        from fastapi.responses import Response
        response = Response(status_code=204)
        
        # Configurar cookies para eliminación
        cookie_config = get_cookie_config(request)
        use_secure = cookie_config["secure"]
        same_site_value = cookie_config["samesite"]
        
        response.delete_cookie(
            key="access_token",
            path="/",
            secure=use_secure,
            samesite=same_site_value
        )
        response.delete_cookie(
            key="refresh_token",
            path="/",
            secure=use_secure,
            samesite=same_site_value
        )
        response.delete_cookie(
            key="csrf_token",
            path="/",
            secure=use_secure,
            samesite=same_site_value
        )
        
        logger.info(
            "Cuenta de usuario eliminada",
            extra_data={"user_id": str(current_user.id), "email_anon": anonymize_email(current_user.email)}
        )
        
        return response
        
    except Exception as e:
        db.rollback()
        logger.error(
            "Error al eliminar cuenta de usuario",
            ErrorCodes.INTERNAL_ERROR,
            exc_info=e,
            extra_data={"user_id": str(current_user.id) if current_user else None}
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=get_error_message("Error al eliminar la cuenta", "Error al procesar la solicitud")
        )

@router.post("/refresh")
async def refresh(
    request: Request,
    body: RefreshTokenRequest = Body(default=RefreshTokenRequest()),
    db: Session = Depends(get_db)
):
    """Refrescar access token. Cookie preferida; body como fallback OAuth cross-origin."""
    # Aplicar rate limiting usando helper centralizado con Redis
    ip = get_remote_address(request)
    rate_limit_key = get_rate_limit_key_refresh(request)
    
    logger.debug(
        "Intento de refresh token",
        extra_data={"ip": ip, "endpoint": "/auth/refresh"}
    )
    
    try:
        await apply_rate_limit(
            request,
            "10/minute",
            lambda: rate_limit_key,
            "Demasiados intentos de refresh. Intenta más tarde.",
            fail_open=True
        )
    except HTTPException as e:
        if e.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            retry_after = e.headers.get("Retry-After", "60") if e.headers else "60"
            logger.log_security_event(
                "rate_limit_exceeded_refresh",
                {
                    "ip": ip,
                    "endpoint": "/auth/refresh",
                    "retry_after": retry_after
                },
                "warning"
            )
        raise
    
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token and body and body.refresh_token:
        refresh_token = body.refresh_token
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token no encontrado"
        )
    
    # Verificar refresh token
    user_id = get_refresh_token_user(refresh_token)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token inválido o expirado"
        )
    
    # Verificar usuario
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario inválido"
        )
    from app.core.dependencies import ensure_tenant_access

    ensure_tenant_access(db, user, None)
    
    # Rotación: el token usado deja de valer. La sesión nueva va en cookies y
    # también en X-Access-Token / X-Refresh-Token: el front (otro subdominio)
    # no puede leer las cookies de be-cwp; sin el header, sessionStorage se
    # queda con el refresh ya invalidado y el siguiente /auth/me acaba en 401.
    delete_refresh_token(refresh_token)

    response = JSONResponse(
        content={
            "token_type": "bearer",
            "password_reset_required": user.password_reset_required,
        }
    )
    _apply_session_cookies(response, request, user)
    return response

@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request):
    """Logout de usuario"""
    # Obtener access token de las cookies para blacklistearlo
    access_token = request.cookies.get("access_token")
    if access_token:
        # Decodificar el token directamente para obtener su expiración (sin verificar blacklist)
        try:
            from jose import jwt
            payload = jwt.decode(access_token, settings.JWT_SECRET, algorithms=["HS256"])
            if payload and "exp" in payload:
                # Calcular tiempo restante hasta expiración
                from datetime import datetime, timezone
                exp_timestamp = payload["exp"]
                current_timestamp = datetime.now(timezone.utc).timestamp()
                expires_in = max(0, int(exp_timestamp - current_timestamp))
                if expires_in > 0:
                    blacklist_token(access_token, expires_in)
        except Exception:
            # Si el token es inválido, no hacer nada
            pass
    
    # Obtener refresh token de las cookies
    refresh_token = request.cookies.get("refresh_token")
    if refresh_token:
        delete_refresh_token(refresh_token)
    
    # Eliminar cookies
    from fastapi.responses import Response
    response = Response(status_code=204)
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/")
    response.delete_cookie(key="csrf_token", path="/")
    response.delete_cookie(key="cwp_tenant", path="/")
    response.delete_cookie(key="cwp_dept", path="/")
    return response

@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Obtener perfil del usuario actual"""
    return build_user_out(current_user, db)


@router.get("/me/access")
def get_me_access(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permisos funcionales y pestañas del proyecto para el usuario actual."""
    return build_access_payload(current_user, db)


@router.put("/me", response_model=UserOut)
def update_me(
    request: UserUpdate,
    current_user: User = Depends(verify_csrf),
    db: Session = Depends(get_db)
):
    """Actualizar perfil del usuario actual"""
    update_data = request.dict(exclude_unset=True)
    
    if "first_name" in update_data:
        current_user.first_name = sanitize_text(update_data["first_name"], max_length=120) if update_data["first_name"] else None
    if "last_name" in update_data:
        current_user.last_name = sanitize_text(update_data["last_name"], max_length=120) if update_data["last_name"] else None
    if "locale" in update_data:
        current_user.locale = sanitize_text(update_data["locale"], max_length=10) if update_data["locale"] else None
    if "avatar_url" in update_data:
        current_user.avatar_url = update_data["avatar_url"]
    if "bio" in update_data:
        current_user.bio = sanitize_text(update_data["bio"], max_length=500) if update_data["bio"] else None
    if "background_image" in update_data:
        current_user.background_image = update_data["background_image"]
    
    db.commit()
    db.refresh(current_user)
    
    return build_user_out(current_user, db)

@router.post("/reset-password", response_model=dict)
def reset_password(
    request: UserPasswordReset,
    current_user: User = Depends(verify_csrf),
    db: Session = Depends(get_db)
):
    """Reset de contraseña forzado"""
    if not current_user.password_reset_required:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se requiere reset de contraseña"
        )
    
    # Validar fortaleza de contraseña
    is_valid, errors = validate_password_strength(request.new_password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="; ".join(errors)
        )
    
    current_user.hashed_password = get_password_hash(request.new_password)
    current_user.password_reset_required = False
    db.commit()
    
    return {"message": "Contraseña actualizada exitosamente"}


@router.post("/recuperar-password", response_model=dict)
async def recuperar_password(
    request: Request,
    body: RecuperarPasswordRequest,
    db: Session = Depends(get_db),
):
    """
    Solicitar enlace para recuperar contraseña (olvidé mi contraseña).
    Siempre devuelve el mismo mensaje genérico para no revelar si el email existe.
    """
    ip = get_remote_address(request)
    rate_limit_key = f"recuperar_password:{ip}"
    # En desarrollo permitir más intentos para no bloquear al probar; en producción 5/hora
    rate_limit = "30/hour" if settings.ENVIRONMENT != "production" else "5/hour"
    try:
        await apply_rate_limit(
            request,
            rate_limit,
            lambda: rate_limit_key,
            "Demasiados intentos. Intenta más tarde.",
            fail_open=False,
        )
    except HTTPException as e:
        if e.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            logger.log_security_event(
                "rate_limit_exceeded_recuperar_password",
                {"ip": ip, "endpoint": "/auth/recuperar-password"},
                "warning",
            )
        raise

    email_lower = body.email.lower().strip()
    user = (
        db.query(User)
        .filter(
            User.email == email_lower,
            User.is_active == True,
            User.deleted_at.is_(None),
        )
        .first()
    )

    msg = "Si el correo está registrado, recibirás un enlace para restablecer la contraseña."

    if user:
        try:
            token = generate_password_reset_token()
            ttl = getattr(
                settings,
                "PASSWORD_RESET_TOKEN_EXPIRE_SECONDS",
                3600,
            )
            store_password_reset_token(token, str(user.id), ttl)
            expires_at = (datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"))
            from app.services.notificaciones import encolar_notificacion

            encolar_notificacion(
                db,
                "RECUPERAR_PASSWORD",
                str(user.id),
                payload={"reset_token": token, "expires_at": expires_at},
            )
        except Exception as e:
            logger.error(
                "Error al encolar notificación de recuperar contraseña: %s",
                str(e),
                exc_info=True,
                extra_data={"user_id": str(user.id), "email_anon": anonymize_email(user.email)},
            )
            # No revelar el error al cliente; mensaje genérico igual
    else:
        logger.debug(
            "Recuperar contraseña: email no encontrado o usuario inactivo (no se inserta notificación)",
            extra_data={"email_anon": anonymize_email(email_lower)},
        )

    return {"message": msg}


@router.post("/restablecer-password", response_model=dict)
def restablecer_password(
    body: RestablecerPasswordRequest,
    db: Session = Depends(get_db),
):
    """
    Restablecer contraseña con el token del enlace de email (sin estar autenticado).
    """
    user_id = get_password_reset_user(body.token)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace no es válido o ha expirado. Solicita uno nuevo.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace no es válido o ha expirado. Solicita uno nuevo.",
        )

    user.hashed_password = get_password_hash(body.new_password)
    user.password_reset_required = False
    db.commit()

    delete_password_reset_token(body.token)

    try:
        from app.services.notificaciones import encolar_notificacion

        encolar_notificacion(
            db,
            "CAMBIO_PASSWORD",
            str(user.id),
        )
    except Exception as e:
        logger.warning(
            "No se pudo encolar notificación de cambio de contraseña",
            exc_info=e,
        )

    return {"message": "Contraseña actualizada correctamente. Ya puedes iniciar sesión."}


@router.post("/change-password", response_model=dict)
def change_password(
    request: UserChangePassword,
    current_user: User = Depends(verify_csrf),
    db: Session = Depends(get_db)
):
    """Cambiar contraseña del usuario actual"""
    # Verificar contraseña actual
    if not verify_password(request.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual es incorrecta"
        )
    
    # Verificar que la nueva contraseña sea diferente
    if verify_password(request.new_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La nueva contraseña debe ser diferente a la actual"
        )
    
    # Validar fortaleza de contraseña
    is_valid, errors = validate_password_strength(request.new_password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="; ".join(errors)
        )
    
    # Actualizar contraseña
    current_user.hashed_password = get_password_hash(request.new_password)
    db.commit()
    
    return {"message": "Contraseña actualizada exitosamente"}

@router.get("/needs-first-admin", response_model=dict)
def needs_first_admin(db: Session = Depends(get_db)):
    """Verificar si se necesita crear el primer administrador"""
    has_admin = has_admin_users(db)
    return {"needs": not has_admin}

@router.get("/setup-token", response_model=dict)
def get_setup_token_endpoint(db: Session = Depends(get_db)):
    """Obtener token de inicialización (solo si no hay administrador)"""
    # Verificar que no haya administradores
    if has_admin_users(db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ya existe un administrador en el sistema"
        )
    
    # Obtener o generar token
    from app.core.security import generate_setup_token, store_setup_token
    token = get_setup_token()
    if not token:
        # Generar nuevo token si no existe
        token = generate_setup_token()
        store_setup_token(token)
    
    return {"setup_token": token}

@router.post("/create-first-admin", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_first_admin(
    request: Request,
    register_data: RegisterRequest,
    x_setup_token: Optional[str] = Header(None, alias="X-Setup-Token"),
    db: Session = Depends(get_db)
):
    """Crear el primer administrador del sistema (solo si no existe ninguno)"""
    # Verificar token de inicialización
    if not x_setup_token or not verify_setup_token(x_setup_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token de inicialización requerido o inválido. Obtenga el token desde /api/auth/setup-token"
        )
    
    # Rate limiting estricto para prevenir fuerza bruta
    ip = get_remote_address(request)
    rate_limit_key = get_rate_limit_key_create_first_admin(request, register_data)
    
    logger.debug(
        "Intento de creación de primer administrador",
        extra_data={"ip": ip, "endpoint": "/auth/create-first-admin"}
    )
    
    try:
        await apply_rate_limit(
            request,
            "3/hour",
            lambda: rate_limit_key,
            "Demasiados intentos de creación de administrador. Intenta más tarde.",
            fail_open=False  # Fail closed para creación de admin (más estricto)
        )
    except HTTPException as e:
        if e.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            retry_after = e.headers.get("Retry-After", "3600") if e.headers else "3600"
            logger.log_security_event(
                "rate_limit_exceeded_create_first_admin",
                {
                    "ip": ip,
                    "endpoint": "/auth/create-first-admin",
                    "retry_after": retry_after
                },
                "warning"
            )
        raise
    
    # Verificar que no haya administradores existentes
    if has_admin_users(db):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un administrador en el sistema"
        )
    
    # Verificar si el email ya existe
    existing_user = db.query(User).filter(User.email == register_data.email.lower()).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El email ya está registrado"
        )
    
    # Rol super_admin de la empresa en contexto, si lo hay. En una instalación limpia
    # (CWP10: cero empresas) aún no existe ningún rol porque los roles viven por empresa:
    # el primer admin queda como superadmin de plataforma y recibirá su rol cuando la
    # primera empresa se cree vía /api/setup.
    from app.core.tenancy import current_tenant_id, system_scope

    with system_scope():
        admin_role = db.query(Role).filter(Role.name == "super_admin").first()

    # Validar fortaleza de contraseña
    is_valid, errors = validate_password_strength(register_data.password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="; ".join(errors)
        )

    # Crear usuario administrador
    hashed_password = get_password_hash(register_data.password)

    user = User(
        email=register_data.email.lower(),
        hashed_password=hashed_password,
        first_name=sanitize_text(register_data.first_name or "Administrador", max_length=120),
        last_name=sanitize_text(register_data.last_name or "Sistema", max_length=120),
        is_superadmin=True,
        is_active=True,
        is_verified=True,
        locale=register_data.locale or "es"
    )
    if admin_role and current_tenant_id():
        user.role_id = admin_role.id
    db.add(user)
    db.commit()
    db.refresh(user)

    try:
        from app.services.notificaciones import encolar_notificacion
        encolar_notificacion(db, "BIENVENIDA", str(user.id))
    except Exception as e:
        logger.warning(
            "No se pudo encolar notificación de bienvenida",
            extra_data={"user_id": str(user.id), "detail": str(e)},
            exc_info=e,
        )

    logger.info(f"Administrador inicial creado exitosamente: {anonymize_email(user.email)}")

    return {
        "id": user.id,
        "email": user.email,
        "message": "Administrador inicial creado exitosamente"
    }

