# App/services/metrics.py
from datetime import datetime, timedelta
import os
from typing import Optional, Sequence
from sqlalchemy.orm import Session
from sqlalchemy import func, text
from App.database.connection import SessionLocal
from App.models.tables import Conversation, Message

##-------------------------------------------------------------------------------------------------

# Aumenta el dia al dia siguiente si la hora es 00:00:00  
def _end_as_open(end_at: Optional[datetime]) -> Optional[datetime]:
    if end_at is None:
        return None
    if (end_at.hour, end_at.minute, end_at.second, end_at.microsecond) == (0,0,0,0):
        return end_at + timedelta(days=1)
    return end_at

##-------------------------------------------------------------------------------------------------

# Obtiene las metricas de tokens consumidos por dia en un periodo
def get_metric_tokens_by_day(
    start_at: Optional[datetime] = None,
    end_at: Optional[datetime] = None,
):
    base_sql = """
        SELECT
          DATE(m.created_at) AS day,
          COALESCE(SUM(m.tokens_input), 0)  AS tokens_in,
          COALESCE(SUM(m.tokens_output), 0) AS tokens_out,
          COUNT(*)                          AS interactions
        FROM public.messages AS m
        WHERE 1=1
    """
    where = []
    params = {}

    if start_at:
        where.append("m.created_at >= :start_at")
        params["start_at"] = start_at

    if end_at:
        where.append("m.created_at < :end_at")
        params["end_at"] = _end_as_open(end_at)

    where_sql = ""
    if where:
        where_sql = "\n  AND " + "\n  AND ".join(where)

    group_order = """
        GROUP BY DATE(m.created_at)
        ORDER BY day ASC
    """

    sql = base_sql + where_sql + "\n" + group_order

    with SessionLocal() as db:
        rows = db.execute(text(sql), params).mappings().all()
        return [dict(r) for r in rows]

# Obtiene las metricas de categorias detectadas en un periodo
def get_categories_per_time_period(
    start_at: Optional[datetime] = None,
    end_at: Optional[datetime] = None,
    limit: int = 100,
    offset: int = 0,
):
    base_sql = """
        SELECT
          m.detected_category AS category,
          COUNT(m.id)         AS frequency
        FROM public.messages AS m
        WHERE m.detected_category IS NOT NULL
          AND TRIM(m.detected_category) <> ''
    """
    where = []
    params = {"limit": limit, "offset": offset}

    # Filtro por PERÍODO (fecha del MENSAJE)
    if start_at:
        where.append("m.created_at >= :start_at")
        params["start_at"] = start_at
    if end_at:
        where.append("m.created_at < :end_at")
        params["end_at"] = _end_as_open(end_at)

    where_sql = ""
    if where:
        where_sql = "  AND " + "\n  AND ".join(where)

    group_order = """
        GROUP BY m.detected_category
        ORDER BY frequency DESC, category ASC
        LIMIT :limit OFFSET :offset
    """

    sql = base_sql + "\n" + where_sql + "\n" + group_order

    with SessionLocal() as db:
        rows = db.execute(text(sql), params).mappings().all()
        return [dict(r) for r in rows]

# Obtiene las metricas de conversaciones por dia en un periodo
def get_metric_conversations_by_day(
    start_at: Optional[datetime] = None,
    end_at: Optional[datetime] = None,
):
    base_sql = """
        SELECT
            DATE(c.created_at) AS day,
            COUNT(*) AS conversations
        FROM public.conversations AS c
        WHERE 1=1
    """
    where = []
    params = {}

    if start_at:
        where.append("c.created_at >= :start_at")
        params["start_at"] = start_at

    if end_at:
        where.append("c.created_at < :end_at")
        params["end_at"] = _end_as_open(end_at)

    where_sql = ""
    if where:
        where_sql = "\n  AND " + "\n  AND ".join(where)

    group_order = """
        GROUP BY DATE(c.created_at)
        ORDER BY day ASC
    """

    sql = base_sql + where_sql + "\n" + group_order

    with SessionLocal() as db:
        rows = db.execute(text(sql), params).mappings().all()
        return [dict(r) for r in rows]

##-------------------------------------------------------------------------------------------------
