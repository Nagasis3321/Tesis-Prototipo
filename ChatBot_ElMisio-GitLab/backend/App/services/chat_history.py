# App/services/chat_history.py
from datetime import datetime, timedelta
from typing import Optional, Sequence
from sqlalchemy.orm import Session
from sqlalchemy import func, text
from App.database.connection import SessionLocal
from App.models.tables import Conversation, Message

# Asegura que la conversacion exista con el 'conversation_id' y si no existe, crea una nueva
def ensure_conversation(user_id: int, conversation_id: int | None) -> int:
    with SessionLocal() as db:
        # Si existe el 'conversation_id' (Si NO es el primer mensaje de la conversacion)
        if conversation_id:
            conv_id = (db.query(Conversation.id)
                         .filter(Conversation.id == conversation_id,
                                 Conversation.user_id == user_id)
                         .scalar())
            if not conv_id:
                raise ValueError("Conversation not found or not owned by user")
            return conv_id
        
        # Si no existe el 'conversation_id' (Si es el primer mensaje de la conversacion)
        else:
            conv = Conversation(user_id=user_id)
            db.add(conv)
            db.commit()     
            db.refresh(conv)
            return conv.id

# Guarda un mensaje de la conversacion
def save_message(conversation_id: int, message_text: str, detected_category: str | None, response_text: str, tokens_in: int | None, tokens_out: int | None, latency_ms: int | None) -> int:
    with SessionLocal() as db:
        msg = Message(
            conversation_id=conversation_id,
            message=message_text,
            detected_category=detected_category,
            response=response_text,
            tokens_input=tokens_in,
            tokens_output=tokens_out,
            latency_ms=latency_ms,
        )
        db.add(msg)
        db.query(Conversation).filter(Conversation.id == conversation_id).update(
            {"last_update_at": func.now()}
        )
        db.commit()
        db.refresh(msg)
        return msg.id

def get_last_messages(conversation_id: int, limit: int = 10):
    with SessionLocal() as db:
        rows = (db.query(Message)
                  .filter(Message.conversation_id == conversation_id)
                  .order_by(Message.created_at.desc(), Message.id.desc())
                  .limit(limit)
                  .all())

        return [(m.message, m.response) for m in rows]

##-------------------------------------------------------------------------------------------------

# Aumenta el dia al dia siguiente si la hora es 00:00:00  
def _end_as_open(end_at: Optional[datetime]) -> Optional[datetime]:
    if end_at is None:
        return None
    if (end_at.hour, end_at.minute, end_at.second, end_at.microsecond) == (0,0,0,0):
        return end_at + timedelta(days=1)
    return end_at

##-------------------------------------------------------------------------------------------------

def get_last_chats_filtered(
    limit: int = 10,
    offset: int = 0,
    search: Optional[str] = None,
    start_at: Optional[datetime] = None,
    end_at: Optional[datetime] = None,
    categories: Optional[Sequence[str]] = None
):
    base = """
    SELECT 
        c.id, 
        u.first_name, 
        u.last_name, 
        u.email, 
        c.created_at, 
        COALESCE(cnt.msg_count, 0) AS messages, 
        lm.message AS last_message, 
        lm.created_at AS last_message_at
    FROM public.conversations AS c
    JOIN public.users AS u
        ON u.id = c.user_id
    LEFT JOIN (
        SELECT m.conversation_id, COUNT(*) AS msg_count
        FROM public.messages AS m
        GROUP BY m.conversation_id
    ) AS cnt
        ON cnt.conversation_id = c.id
    LEFT JOIN LATERAL (
        SELECT m.message, m.created_at
        FROM public.messages AS m
        WHERE m.conversation_id = c.id
        ORDER BY m.created_at DESC, m.id DESC
        LIMIT 1
    ) AS lm ON true
    """
    where = []
    params = {"limit": limit, "offset": offset}

    # Si se definio un texto de busqueda
    if search and search.strip():
        where.append("(concat_ws(' ', u.first_name, u.last_name) ILIKE :q_like OR u.email ILIKE :q_like)")
        params["q_like"] = f"%{search.strip()}%"

    # Si se definio un periodo de tiempo de busqueda
    if start_at:
        where.append("c.created_at >= :start_at")
        params["start_at"] = start_at

    if end_at:
        where.append("c.created_at < :end_at")
        params["end_at"] = _end_as_open(end_at)

    # Si se definieron categorias
    if categories:
        where.append("""
        EXISTS (
            SELECT 1
            FROM public.messages AS mcat
            WHERE mcat.conversation_id = c.id
              AND mcat."detected_category" = ANY(:categories)
        )
        """)

        params["categories"] = list(categories)

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    # Orden: primero por última actividad, luego fallback a creación
    order_limit = """
    ORDER BY
      COALESCE(lm.created_at, c.created_at) DESC,
      c.id DESC
    LIMIT :limit OFFSET :offset
    """

    sql = f"{base}\n{where_sql}\n{order_limit}"

    # Ejecucion de la consulta
    with SessionLocal() as db:
        rows = db.execute(text(sql), params).mappings().all()
        return [dict(r) for r in rows]
    
def get_chat_by_id(conversation_id: int, limit: Optional[int] = None, offset: int = 0):
    with SessionLocal() as db:
        # Datos de la conversacion y usuario
        conv = db.execute(text("""
            SELECT 
              c.id,
              c.created_at,
              u.id          AS user_id,
              u.first_name,
              u.last_name,
              u.email
            FROM public.conversations AS c
            JOIN public.users AS u ON u.id = c.user_id
            WHERE c.id = :conversation_id
        """), {"conversation_id": conversation_id}).mappings().first()

        if not conv:
            return None

        # Datos de los mensajes de la conversacion
        base_sql = """
            SELECT 
              m.id,
              m.message,
              m.response,
              m.detected_category,
              m.tokens_input,
              m.tokens_output,
              m.latency_ms,
              m.created_at
            FROM public.messages AS m
            WHERE m.conversation_id = :conversation_id
            ORDER BY m.created_at ASC, m.id ASC
        """
        params = {"conversation_id": conversation_id, "offset": offset}
        if limit is not None:
            base_sql += "\nLIMIT :limit OFFSET :offset"
            params["limit"] = limit
        rows = db.execute(text(base_sql), params).mappings().all()

        return {
            "conversation": dict(conv),
            "count": len(rows),
            "rows": [dict(r) for r in rows]
        }

##-------------------------------------------------------------------------------------------------

# Devuelve los tokens de entrada y salida, y mensajes en las ultimas 24 horas de un usuario
def get_tokens_used_in_last_day(user_id: int):
    sql = """
    SELECT
        COALESCE(SUM(m.tokens_input),  0) AS tokens_in,
        COALESCE(SUM(m.tokens_output), 0) AS tokens_out,
        COUNT(*)                          AS messages_count
    FROM public.messages AS m
    JOIN public.conversations AS c
      ON m.conversation_id = c.id
    WHERE c.user_id = :user_id
      AND m.created_at >= (NOW() - INTERVAL '24 hours')
    """
    with SessionLocal() as db:
        row = db.execute(text(sql), {"user_id": user_id}).mappings().first() or {}
    return {
        "tokens_in": int(row.get("tokens_in", 0) or 0),
        "tokens_out": int(row.get("tokens_out", 0) or 0),
        "messages_count": int(row.get("messages_count", 0) or 0),
    }