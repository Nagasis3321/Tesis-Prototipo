# App/services/user_suspension.py
from datetime import datetime, timedelta, timezone
import re
from typing import Dict, List, Optional
from sqlalchemy import text
from App.database.connection import SessionLocal
from App.models.tables import User, UserSuspension

##-------------------------------------------------------------------------------------------------

# Listar los usuarios con filtros (search, period, is_finished)
def get_suspensions_filtered(
    limit: int = 10,
    offset: int = 0,
    search: Optional[str] = None,
    period_start: Optional[datetime] = None,
    period_end: Optional[datetime] = None,
    is_finished: Optional[bool] = None,
) -> List[Dict]:

    base = """
    SELECT
        us.id,
        us.user_id,
        u.first_name,
        u.last_name,
        u.email,
        us.blocked_message,
        us.reason,
        us.start_suspension,
        us.end_suspension,
        us.early_unsuspension,
        COALESCE(us.early_unsuspension, us.end_suspension) AS effective_end,
        (COALESCE(us.early_unsuspension, us.end_suspension) <= NOW()) AS is_finished
    FROM public.user_suspensions AS us
    JOIN public.users AS u
        ON u.id = us.user_id
    """

    where = []
    params: Dict = {"limit": limit, "offset": offset}

    # 🔍 Filtro por texto de búsqueda (nombre + apellido + email)
    if search and search.strip():
        where.append(
            "(concat_ws(' ', u.first_name, u.last_name) ILIKE :q_like OR u.email ILIKE :q_like)"
        )
        params["q_like"] = f"%{search.strip()}%"

    if period_start is not None:
        where.append("us.start_suspension >= :period_start")
        params["period_start"] = period_start

    if period_end is not None:
        where.append("us.start_suspension <= :period_end")
        params["period_end"] = period_end

    if is_finished is not None:
        if is_finished:
            where.append("COALESCE(us.early_unsuspension, us.end_suspension) <= NOW()")
        else:
            where.append("COALESCE(us.early_unsuspension, us.end_suspension) > NOW()")

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    order_limit = """
    ORDER BY us.id DESC
    LIMIT :limit OFFSET :offset
    """

    sql = f"{base}\n{where_sql}\n{order_limit}"

    with SessionLocal() as db:
        rows = db.execute(text(sql), params).mappings().all()
        return [dict(r) for r in rows]

# Devuelve si un usuario tiene una suspension activa
def is_user_suspended(user_id: int) -> tuple[bool, Optional[Dict]]:

    sql = """
    SELECT
        us.id,
        us.user_id,
        us.blocked_message,
        us.reason,
        us.severity,
        us.start_suspension,
        us.end_suspension,
        us.early_unsuspension,
        COALESCE(us.early_unsuspension, us.end_suspension) AS effective_end
    FROM public.user_suspensions AS us
    WHERE us.user_id = :user_id
      AND COALESCE(us.early_unsuspension, us.end_suspension) > NOW()
    ORDER BY effective_end DESC
    LIMIT 1
    """

    with SessionLocal() as db:
        row = db.execute(text(sql), {"user_id": user_id}).mappings().first()

        if row:
            return True, dict(row)

        return False, None
  
##-------------------------------------------------------------------------------------------------

# Crea una nueva suspension
def create_user_suspension(
    user_id: int,
    blocked_message: str,
    reason: str,
    severity: int,
    suspension_duration_mins: int,
    suspension_duration_hours: int
)-> tuple[bool, str]:

    # Normalizacion para evitar errores
    mins = suspension_duration_mins or 0
    hours = suspension_duration_hours or 0

    # Calculo de la duracion de la suspension
    total_duration = timedelta(hours=hours, minutes=mins)

    if total_duration <= timedelta(0):
        return False, "La duración de la suspensión debe ser mayor a 0."

    now = datetime.now(timezone.utc)
    end = now + total_duration

    # Cargado en la BD
    with SessionLocal() as db:
        try:

            # Verificar que el usuario exista
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False, f"No se encontró un usuario con ID {user_id}."

            suspension = UserSuspension(
                user_id=user_id,
                blocked_message=blocked_message,
                reason=reason,
                severity=severity,
                start_suspension=now,
                end_suspension=end,
                early_unsuspension=None,
            )

            db.add(suspension)
            db.commit()
            db.refresh(suspension)

            return True, f"Se creo la suspension con la ID {suspension.id}"
        
        except Exception as e:
            db.rollback()
            return False, f"Error creando suspension: {e}"
        
##-------------------------------------------------------------------------------------------------

# Revisa si un mensaje es indebido con reglas predefinidas
def check_bad_message(message: str) -> tuple[bool, int, str]:

    text = message.lower()

    # Reglas predefinidas
    if re.search(r"\b(voy a meterte una bomba)\b", text):
        return True, 4, "Amenazas explícitas"

    if re.search(r"\b(chatbot de mierda|chatbot choto)\b", text):
        return True, 3, "Insultos graves"
    
    if re.search(r"\b(xdlol)\b", text):
        return True, 1, "Mensaje de prueba"

    # Si no coincide ninguna regla
    return False, 0, ""

# Suspender un usuario
def suspend_user(
    user_id: int,
    blocked_message: str,
    severity: int,
    reason: str,
) -> tuple[bool, str]:

    # Determinar el tiempo de la suspension
    suspension_hours = 0
    suspension_mins = 0

    match severity:
        case 1:
            suspension_hours = 0
            suspension_mins = 5
        case 2:
            suspension_hours = 1
            suspension_mins = 0
        case 3:
            suspension_hours = 12
            suspension_mins = 0
        case 4:
            suspension_hours = 24
            suspension_mins = 0
        case _:
            suspension_hours = 0
            suspension_mins = 0
    
    # Crear suspension
    success, msg = create_user_suspension(
        user_id=user_id,
        blocked_message=blocked_message,
        reason=reason,
        severity=severity,
        suspension_duration_mins=suspension_mins,
        suspension_duration_hours=suspension_hours,
    )

    return success, msg


