# App/services/faqs.py
from datetime import datetime, timedelta
from typing import Optional, Sequence

from App.database.connection import SessionLocal
from App.models.tables import Faq, Message
from App.services.knowledge_base import get_all_category_names
from App.services.rag_engine_tools import llm_create_faqs

##--------------------------------------------------------------------------------------

# Actualiza las FAQs de una categoría de la BD (borrando las actuales y guardando los nuevos)
def replace_faqs(category: str, new_faqs: Sequence[dict]) -> tuple[bool, str | int]:
    
    if not category or not category.strip():
        return False, "La categoría no puede estar vacía."
    
    if not new_faqs:
        return False, "La lista de FAQs está vacía."

    # Normalizar/validar entrada
    rows = []
    for item in new_faqs:

        q = (item.get("question") or "").strip()
        a = (item.get("answer") or "").strip()
        il = (item.get("is_locked") or False)

        if not q or not a:
            continue
        rows.append(
            Faq(
                category=category.strip(),
                question=q,
                answer=a,
                is_locked=bool(il)
            )
        )

    with SessionLocal() as db:
        try:

            # Borrar las FAQs actuales
            db.query(Faq).filter(Faq.category == category).delete(synchronize_session=False)

            # Insertar nuevas (si hay)
            if rows:
                db.add_all(rows)

            db.commit()
            return True, len(rows)
        except Exception as e:
            db.rollback()
            return False, f"Error actualizando FAQs: {e}" 

# Genera FAQs para una categoría dada
def generate_faqs(category: str, start_at: Optional[datetime] = None, end_at: Optional[datetime] = None) -> tuple[bool, list[dict] | str]:

    if not category:
        return False, "El nombre de la categoría no puede estar vacío."

    if category not in get_all_category_names():
        return False, f"La categoría '{category}' no existe."

    ##--------------------------------------------------------

    with SessionLocal() as db:
        query = db.query(Message).filter(Message.detected_category == category)
        
        if start_at:
            query = query.filter(Message.created_at >= start_at)
        if end_at:
            query = query.filter(Message.created_at < end_at + timedelta(days=1))
        
        # Traer todos los mensajes en la categoría y rango dado
        messages = query.order_by(Message.created_at.desc()).all()

        if not messages:
            return False, f"No se encontraron mensajes para la categoría '{category}' en el rango de fechas especificado."

        # Traer FAQs bloqueadas de la categoría (para no crear duplicadas)
        locked_faqs = db.query(Faq).filter(Faq.category == category, Faq.is_locked.is_(True)).all()

        # Generar las FAQs con RAG
        success, faqs = llm_create_faqs(locked_faqs, messages, category_name=category)

        if not success: 
            return False, f"No se pudieron generar FAQs con los mensajes proporcionados - {faqs}"
        
        return True, faqs

##--------------------------------------------------------------------------------------

def get_all_faqs_in_category(category: str) -> tuple[bool, list[dict] | str]:

    if not category:
        return False, "El nombre de la categoría no puede estar vacío."

    with SessionLocal() as db:
        try:
            faqs = db.query(Faq).filter(Faq.category == category.strip()).all()
            result = [{"id": faq.id, "is_locked": faq.is_locked, "category": category, "question": faq.question, "answer": faq.answer} for faq in faqs]
            return True, result
        except Exception as e:
            return False, f"Error obteniendo FAQs: {e}"

def update_faq(faq_id: int, new_question: Optional[str] = None, new_answer: Optional[str] = None, is_locked: Optional[bool] = None) -> tuple[bool, str]:

    if not new_question:
        return False, "La nueva pregunta no puede estar vacía."
    
    if not new_answer:
        return False, "La nueva respuesta no puede estar vacía."

    with SessionLocal() as db:
        try:
            faq = db.query(Faq).filter(Faq.id == faq_id).first()
            if not faq:
                return False, f"No se encontró una FAQ con ID {faq_id}."

            if new_question and new_question.strip():
                faq.question = new_question.strip()
            if new_answer and new_answer.strip():
                faq.answer = new_answer.strip()

            if is_locked is not None:
                faq.is_locked = bool(is_locked)

            db.commit()
            return True, "FAQ actualizada correctamente."
        except Exception as e:
            db.rollback()
            return False, f"Error actualizando FAQ: {e}"

def delete_faq(faq_id: int) -> tuple[bool, str]:

    with SessionLocal() as db:
        try:
            faq = db.query(Faq).filter(Faq.id == faq_id).first()
            if not faq:
                return False, f"No se encontró una FAQ con ID {faq_id}."

            db.delete(faq)

            db.commit()
            return True, "FAQ eliminada correctamente."
        except Exception as e:
            db.rollback()
            return False, f"Error eliminando FAQ: {e}"
        