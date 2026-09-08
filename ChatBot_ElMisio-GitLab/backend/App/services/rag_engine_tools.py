import json
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.documents import Document

from App.models.tables import Faq, Message
from App.utils.pdf_utils import build_pdf_resume

from dotenv import load_dotenv
load_dotenv()

##---------------------------------------------------------------------------------------------

path_base_conocimiento_resumido = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "base_conocimiento_resumido")

api_key = os.getenv("GROQ_API_KEY")
chat_groq = ChatGroq(temperature=0.3, model="llama-3.3-70b-versatile", api_key=api_key)

## Para el resumido de documentos
def llm_resume_document(document, filename, category_name) -> tuple[bool, str]:
    try:

        # Cargar el template del Prompt desde archivo externo
        template_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "resume_template.txt")
        with open(template_path, "r", encoding="utf-8") as f:
            prompt_template = f.read()

        prompt = ChatPromptTemplate.from_template(prompt_template)

        # Obtener el contenido de texto del documento LangChain
        context = document.page_content

        # Formatear el prompt con el contenido del documento
        formatted_prompt = prompt.format_messages(document=context)

        # Ejecucion del modelo Groq y retornado de la respuesta
        response = chat_groq.invoke(formatted_prompt)

        # Definir el path de guardado del resumen
        path_documento_resumido = os.path.join(path_base_conocimiento_resumido, category_name, filename)

        build_pdf_resume(path_documento_resumido, response.content)

        return True, f"Documento resumido correctamente en {path_documento_resumido}"

    except Exception as e:
        return False, f"Error el resumen del documento: {e}"

##--------------------------------------------------------------------------------------

# Serializacion de FAQs para el LLM
def _serialize_faqs_for_llm(locked_faqs: Sequence["Faq"], max_items: int = 50) -> str:

    if not locked_faqs:
        return "Ninguna."

    lines = ["FAQs YA APROBADAS / BLOQUEADAS (NO repetir ni reformular):"]
    for i, f in enumerate(locked_faqs[:max_items], 1):
        q = (f.question or "").replace("\n", " ").strip()
        a = (f.answer or "").replace("\n", " ").strip()
        # colapsar espacios para evitar ruido
        q = re.sub(r"\s+", " ", q)
        a = re.sub(r"\s+", " ", a)
        lines.append(f"{i}. P: {q}")
        lines.append(f"   R: {a}")
    if len(locked_faqs) > max_items:
        lines.append(f"... ({len(locked_faqs) - max_items} más)")
    return "\n".join(lines)

# Serializacion de mensajes para el LLM
def _serialize_messages_for_llm(messages: Sequence["Message"]) -> str:

    lines = []
    for m in messages:
        user_txt = (m.message or "").strip().replace("\n", " ")
        bot_txt = (m.response or "").strip().replace("\n", " ")
        lines.append(f"(id={m.id}) Q: {user_txt}")
        if bot_txt:
            lines.append(f"(id={m.id}) A: {bot_txt}")
    return "\n".join(lines)

# Sanitizacion de comas colgantes
def _clean_string(string: str) -> str:

    string = re.sub(r",\string*\]", "]", string)
    string = re.sub(r",\string*\}", "}", string)

    return string

# Transformacion de la salida del LLM a lista de faqs
def parse_faqs_raw(raw: Any, default_category: Optional[str] = None) -> List[Dict]:

    if isinstance(raw, dict):
        data = [raw]
    elif isinstance(raw, list):
        data = raw
    else:
        s = str(raw).strip()
        if not s.startswith("["):
            s = f"[{s}]"
        s = _clean_string(s)
        data = json.loads(s)

    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("La salida no es lista JSON.")

    out: List[Dict] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        cat = (item.get("category") or default_category or "").strip()
        q = (item.get("question") or "").strip()
        a = (item.get("answer") or "").strip()
        # aceptar is_locked si viene; default False
        il = item.get("is_locked")
        il = bool(il) if isinstance(il, (bool, int)) else False

        if q and a:
            out.append({"category": cat, "question": q, "answer": a, "is_locked": il})
    return out

##--------------------------------------------------------------------------------------

# Generacion de FAQs a partir de mensajes
def llm_create_faqs(locked_faqs: Sequence["Faq"], messages: Sequence["Message"], category_name: str, limit: int = 10) -> Tuple[bool, List[Dict] | str]:
    try:

        # Serializar el contexto para el LLM
        context_locked_faqs = _serialize_faqs_for_llm(locked_faqs)
        context_messages = _serialize_messages_for_llm(messages)

        # Cargar template
        template_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "templates",
            "faq_template.txt"
        )
        with open(template_path, "r", encoding="utf-8") as f:
            prompt_template = f.read()

        prompt = ChatPromptTemplate.from_template(prompt_template)

        # Formatear prompt
        formatted = prompt.format_messages(
            category=category_name,
            locked_faqs_text=context_locked_faqs,
            messages_text=context_messages,
            limit=limit
        )

        # Ejecutar modelo
        llm_msg = chat_groq.invoke(formatted)

        raw = getattr(llm_msg, "content", llm_msg)

        # Parsear respuesta a faqs
        faqs = parse_faqs_raw(raw, default_category=category_name)

        if not faqs:
            return False, "No se pudieron extraer FAQs válidas."

        return True, faqs

    except Exception as e:
        return False, f"Error generando FAQs: {e}"