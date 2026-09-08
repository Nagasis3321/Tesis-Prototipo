import json
import os
import re
from collections import defaultdict
from datetime import date, datetime
from typing import Dict, List, Optional, Sequence, Tuple

from reportlab.lib.pagesizes import A4, landscape, letter

from App.services.knowledge_base import get_all_category_names
from App.services.faqs import get_all_faqs_in_category
from App.services.metrics import *
from App.utils.pdf_utils import build_pdf_report, ensure_dir, safe_filename

##--------------------------------------------------------------------------------------

path_base_reportes = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "reports")
logo_path_left = os.path.join("images","misiones_completo_negro.png")
logo_path_right = os.path.join("images","elmisio_completo_negro.png")

##----------------------------------------------------------------------------------

# Listar los nombres de los reportes PDF disponibles
def get_pdf_report_names(report_type: Optional[str] = "all") -> List[Tuple[str, str]]:

    report_names = []

    try:
        if report_type == "faqs":
            path = os.path.join(path_base_reportes, "faqs")
            report_names.extend([("faqs", f) for f in os.listdir(path) if f.lower().endswith(".pdf")])

        elif report_type == "conversations":
            path = os.path.join(path_base_reportes, "conversations")
            report_names.extend([("conversations", f) for f in os.listdir(path) if f.lower().endswith(".pdf")])

        elif report_type == "categories":
            path = os.path.join(path_base_reportes, "categories")
            report_names.extend([("categories", f) for f in os.listdir(path) if f.lower().endswith(".pdf")])
        
        else:
            folders = ["faqs", "conversations", "categories"]
            for folder in folders:
                path = os.path.join(path_base_reportes, folder)
                report_names.extend([(folder, f) for f in os.listdir(path) if f.lower().endswith(".pdf")])

        return sorted(report_names, key=lambda x: (x[0], x[1]))

    except:
        return []

# Obtener un reporte existente en la carpeta de reportes
def get_report(report_type: str, report_name: str) -> Tuple[bool, str]:

    # Sanitizacion
    if not report_type:
        return False, "No se especifico el tipo de reporte."
    
    if not report_name:
        return False, "El nombre del reporte no puede estar vacío."
    
    ##-------------------------------------------------------------------------------

    report_path = os.path.join(path_base_reportes, report_type, report_name)

    if not os.path.isfile(report_path):
        return False, "El reporte no existe en esa categoría"
    
    return True, report_path

##--------------------------------------------------------------------------------------


# Generar un Reporte de FAQs de una categoria especifica
def build_report_faqs_of_category(
    category: str,
    period: Optional[Tuple[str, str]] = None,   # ("YYYY-MM-DD","YYYY-MM-DD")
    ttf_path: Optional[str] = None,
) -> str:

    # obtener FAQs
    success, faqs = get_all_faqs_in_category(category)

    if not success:
        return False, faqs, None

    # preparar salida
    fname = f"FAQs_{safe_filename(category)}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    output_path = os.path.join("reports", "faqs", fname)
    ensure_dir(output_path)

    # contadores
    total = len(faqs)
    locked = sum(1 for f in faqs if bool(f.get("is_locked", False)))
    unlocked = total - locked

    # encabezados/metadata
    header = f"Preguntas Frecuentes – {category}"
    subheader = f"Total: {total} | Bloqueadas: {locked} | No bloqueadas: {unlocked}"
    if period:
        subheader = f"Período: {period[0]} a {period[1]}"
    else:
        subheader = f"Total: {total} | Bloqueadas: {locked} | No bloqueadas: {unlocked}"

    # Seccion
    if period:
        section = [("Descripción", f"Este reporte muestra las FAQs/preguntas frecuentes del organismo {category} en el periodo especificado")]
    else:
        section = [("Descripción", f"Este reporte muestra las FAQs/preguntas frecuentes del organismo {category}.")]

    # armar tabla
    data = [["Pregunta", "Respuesta", "Bloqueada"]]
    for f in faqs:
        data.append([
            f.get("question", "").strip(),
            f.get("answer", "").strip(),
            "Sí" if bool(f.get("is_locked", False)) else "No"
        ])

    available = 760
    col_widths = [ 0.32*available, 0.60*available, 0.08*available]

    return build_pdf_report(
        output_path=output_path,
        header=header,
        subheader=subheader,
        sections=section,
        tables=[("Listado de FAQs", data, col_widths)],
        logo_path_left=logo_path_left,
        logo_path_right=logo_path_right,
        pagesize=landscape(A4),
        ttf_path=ttf_path,
    )

# Generar un Reporte de FAQs de todas las categorias
def build_report_faqs_of_all_categories(
    period: Optional[Tuple[str, str]] = None,   # ("YYYY-MM-DD","YYYY-MM-DD")
    ttf_path: Optional[str] = None,
) -> str:

    category_names = get_all_category_names()

    all_faqs = []

    # obtener FAQs
    for category in category_names:
        success, faqs = get_all_faqs_in_category(category)

        if not success:
            continue

        all_faqs.extend(faqs)

    # preparar salida
    fname = f"FAQs_Todas_las_categorias_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    output_path = os.path.join("reports", "faqs", fname)
    ensure_dir(output_path)

    # contadores
    total = len(all_faqs)
    locked = sum(1 for f in all_faqs if bool(f.get("is_locked", False)))
    unlocked = total - locked

    # encabezados/metadata
    header = f"Preguntas Frecuentes – Todas las categorias"
    subheader = f"Total: {total} | Bloqueadas: {locked} | No bloqueadas: {unlocked}"
    if period:
        subheader = f"Período: {period[0]:%Y-%m-%d} a {period[1]:%Y-%m-%d}"
    else:
        subheader = f"Total: {total} | Bloqueadas: {locked} | No bloqueadas: {unlocked}"

    # Seccion
    if period:
        section = [("Descripción", f"Este reporte muestra las FAQs/preguntas frecuentes de todas las categorias en el periodo especificado")]
    else:
        section = [("Descripción", f"Este reporte muestra las FAQs/preguntas frecuentes de todas las categorias.")]

    # armar tabla
    data = [["Categoria", "Pregunta", "Respuesta", "Bloqueada"]]
    for f in all_faqs:
        data.append([
            f.get("category", "").strip(),
            f.get("question", "").strip(),
            f.get("answer", "").strip(),
            "Sí" if bool(f.get("is_locked", False)) else "No"
        ])

    available = 760
    col_widths = [ 0.12*available, 0.28*available, 0.52*available, 0.08*available]

    return build_pdf_report(
        output_path=output_path,
        header=header,
        subheader=subheader,
        sections=section,
        tables=[("Listado de FAQs", data, col_widths)],
        logo_path_left=logo_path_left,
        logo_path_right=logo_path_right,
        pagesize=landscape(A4),
        ttf_path=ttf_path,
    )

##--------------------------------------------------------------------------------------

def as_date(x):
    return x.date() if isinstance(x, datetime) else x

def _daterange(d0, d1):
    d0 = as_date(d0)
    d1 = as_date(d1)
    cur = d0
    while cur <= d1:
        yield cur
        cur += timedelta(days=1)

# Generar un Reporte de metricas de las conversaciones
def build_report_conversations_metrics(
    period_start: datetime,
    period_end: datetime,
    ttf_path: Optional[str] = None,
) -> str:
    
    tokens_usage = get_metric_tokens_by_day(period_start, period_end)
    conversations = get_metric_conversations_by_day(period_start, period_end)

    # Convertir tokens_usage y conversations en un solo dict
    metrics = defaultdict(lambda: {
        "conversations": 0,
        "interactions": 0,
        "tokens_in": 0,
        "tokens_out": 0
    })

    for r in tokens_usage:
        d = as_date(r["day"])
        metrics[d]["interactions"] += int(r.get("interactions", 0))
        metrics[d]["tokens_in"]    += int(r.get("tokens_in", 0))
        metrics[d]["tokens_out"]   += int(r.get("tokens_out", 0))

    for r in conversations:
        d = as_date(r["day"])
        metrics[d]["conversations"] += int(r.get("conversations", 0))

    # preparar salida
    fname = f"Conversaciones_y_Tokens_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    output_path = os.path.join("reports", "conversations", fname)
    ensure_dir(output_path)

    # encabezados
    header = f"Conversaciones – Metricas de uso"
    period = (period_start, period_end)
    subheader = f"Período: {period[0]:%Y-%m-%d} a {period[1]:%Y-%m-%d}"

    # Seccion
    section = [("Descripción", f"Este reporte muestra diferentes metricas de uso del chatbot en el periodo especificado")]

    # armar tabla
    data = [["Día", "Conversaciones iniciadas", "Mensajes recibidos", "Tokens de entrada", "Tokens de salida"]]
    for d in _daterange(period_start, period_end):

        m = metrics.get(d, {"conversations": 0, "interactions": 0, "tokens_in": 0, "tokens_out": 0})

        data.append([
            d.strftime("%Y-%m-%d"),
            m["conversations"],
            m["interactions"],
            m["tokens_in"],
            m["tokens_out"],
        ])

    total_conversations = sum(row[1] for row in data[1:])
    total_messages = sum(row[2] for row in data[1:])
    total_tokens_in = sum(row[3] for row in data[1:])
    total_tokens_out = sum(row[4] for row in data[1:])

    data.append(["TOTALES", total_conversations, total_messages, total_tokens_in, total_tokens_out])

    # Ancho de columnas
    available = 515
    col_widths = [0.14 * available,  0.22 * available,  0.22 * available,  0.21 * available,  0.21 * available]

    return build_pdf_report(
        output_path=output_path,
        header=header,
        subheader=subheader,
        sections=section,
        tables=[("Listado de Metricas por dia", data, col_widths)],
        logo_path_left=logo_path_left,
        logo_path_right=logo_path_right,
        pagesize=A4,
        ttf_path=ttf_path,
    )

##--------------------------------------------------------------------------------------

# Generar un Reporte de metricas de las conversaciones
def build_report_categories_metrics(
    period_start: datetime,
    period_end: datetime,
    ttf_path: Optional[str] = None,
) -> str:

    categories_usage = get_categories_per_time_period(period_start, period_end)
    category_names = get_all_category_names()

    # Si categories_usage es una lista de dicts, convertir a dict para acceso rápido  
    usage_dict = {item["category"]: item.get("frequency", 0) for item in categories_usage}  

    # preparar salida
    fname = f"Interacciones_a_Organismos_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    output_path = os.path.join("reports", "categories", fname)
    ensure_dir(output_path)

    # encabezados
    header = f"Conversaciones – Interacciones a organismos"
    period = (period_start, period_end)
    subheader = f"Período: {period[0]:%Y-%m-%d} a {period[1]:%Y-%m-%d}"

    # Seccion
    section = [("Descripción", f"Este reporte muestra diferentes metricas de organismos interactuados en el periodo especificado")]

    # armar tabla
    data = [["Categoría/Organismo", "Interacciones (Mensajes)"]]
    for category in category_names:
        interacciones = usage_dict.get(category, 0)
        data.append([category, interacciones])   

    # Ancho de columnas
    available = 515
    col_widths = [0.7 * available,  0.3 * available]

    return build_pdf_report(
        output_path=output_path,
        header=header,
        subheader=subheader,
        sections=section,
        tables=[("Listado de Interacciones de Organismos", data, col_widths)],
        logo_path_left=logo_path_left,
        logo_path_right=logo_path_right,
        pagesize=A4,
        ttf_path=ttf_path
    )