import html
import json
import os
import re
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

from langchain_core.documents import Document
from PyPDF2 import PdfReader

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.pdfgen import canvas as _canvas
from reportlab.platypus import (
    Image, KeepTogether, LongTable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

##--------------------------------------------------------------------------------------

# Leer un PDF y retornar una lista de Document (langchain) con su categoria y fecha de modificacion
def read_pdf_with_category(pdf_path, category):
    # Verificar si el archivo existe antes de continuar
    if not os.path.isfile(pdf_path):
        raise FileNotFoundError(f"Archivo base de conocimiento no encontrado: {pdf_path}")

    # Obtener fecha de última modificación del archivo y mostrarla por log
    mod_timestamp = os.path.getmtime(pdf_path)
    mod_date = datetime.fromtimestamp(mod_timestamp).strftime("%Y-%m-%d")
    print(f"\tFecha de última modificación de '{pdf_path}': {mod_date}")

    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text()
    texts = [p.strip() for p in text.split('\n\n') if p.strip()]

    document = [Document(page_content=t, metadata={"category": category, "mod_date": mod_date}) for t in texts]
    return document

##--------------------------------------------------------------------------------------

# Generar un PDF simple con el texto del resumen
def build_pdf_resume(path_salida, texto_resumen):
    
    doc = canvas.Canvas(path_salida, pagesize=letter)
    width, height = letter
    doc.setFont("Helvetica", 12)

    x_margin = 50
    y = height - 50
    max_width = width - 2 * x_margin
    line_height = 20

    textobject = doc.beginText()
    textobject.setTextOrigin(x_margin, y)
    textobject.setFont("Helvetica", 12)

    for line in texto_resumen.split("\n"):
        words = line.split(" ")
        current_line = ""
        for word in words:
            # Calcular ancho de la línea actual con la nueva palabra
            if doc.stringWidth(current_line + " " + word, "Helvetica", 12) < max_width:
                current_line += " " + word if current_line else word
            else:
                # Agregar la línea actual y empezar una nueva
                textobject.textLine(current_line)
                current_line = word

        # Agregar la última parte de la línea
        if current_line:
            textobject.textLine(current_line)

        # Línea en blanco entre párrafos
        textobject.textLine("")

        # Nueva página si no hay espacio
        if textobject.getY() < 50:
            doc.drawText(textobject)
            doc.showPage()
            textobject = doc.beginText()
            textobject.setTextOrigin(x_margin, height - 50)
            textobject.setFont("Helvetica", 12)

    # Finalizar y guardar PDF
    doc.drawText(textobject)
    doc.save()

##--------------------------------------------------------------------------------------

def ensure_dir(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)

def safe_filename(name: str) -> str:
    return re.sub(r'[^A-Za-z0-9._-]+', '_', name).strip('_')

def register_font(ttf_path: Optional[str] = None, font_name: str = "DejaVuSans") -> str:
    """
    Registra una fuente TTF para soportar caracteres latino/UTF-8.
    Si no se pasa ruta o no existe, usa Helvetica (built-in).
    """
    if ttf_path and os.path.exists(ttf_path):
        pdfmetrics.registerFont(TTFont(font_name, ttf_path))
        return font_name
    return "Helvetica"

def _header_footer_factory(header: str, subheader: Optional[str] = None, logo_path_left: Optional[str] = None, logo_path_right: Optional[str] = None):
    """
    Devuelve callbacks onFirstPage/onLaterPages para encabezado/pie.
    """
    def draw_header_footer(canv: _canvas.Canvas, doc):
        width, height = doc.pagesize

        y = height - 40
        header_y = y
        header_x = 40
        subheader_x = width - 40
        subheader_y = header_y

        # Si hay logo izquierdo
        if logo_path_left:
            try:
                canv.drawImage(logo_path_left, x=40, y=header_y-10, width=100, height=35, preserveAspectRatio=True, mask='auto')
            except Exception:
                print ("Error al cargar el logo izquierdo para el PDF.")
                pass
            
            # Mover header a la derecha
            header_x = 155

        # Si hay logo derecho
        if logo_path_right:
            try:
                canv.drawImage(logo_path_right, x=width-140, y=header_y-8, width=100, height=33, preserveAspectRatio=True, mask='auto')
            except Exception:
                print ("Error al cargar el logo derecho para el PDF.")
                pass
            
            # Si hay subheader
            if subheader:

                # Apilar header y subheader a la izquierda
                subheader_x = header_x
                header_y = header_y + 10
                subheader_y = header_y - 11

        # Header y subheader
        if subheader:
            if logo_path_right:
                canv.setFont("Helvetica", 7)
                canv.drawString(subheader_x, subheader_y, subheader)
            else:
                canv.setFont("Helvetica", 9)
                canv.drawRightString(subheader_x, subheader_y, subheader)

        canv.setFont("Helvetica", 10)
        canv.drawString(header_x, header_y, header)

        # Línea separadora
        canv.setStrokeColor(colors.black)
        canv.setLineWidth(0.3)
        canv.line(40, y-8, width-40, y-8)

        # Footer
        canv.setFont("Helvetica", 8)
        date_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        canv.drawString(40, 25, f"Generado: {date_str}")
        canv.drawRightString(width - 40, 25, f"Página {doc.page}")

    return draw_header_footer, draw_header_footer

def _styles(font_name: str = "Helvetica"):
    ss = getSampleStyleSheet()
    ss["Normal"].fontName = font_name
    ss["Normal"].fontSize = 10
    ss["Normal"].leading = 14

    title = ParagraphStyle(
        "TitleBig", parent=ss["Normal"], fontName=font_name, fontSize=18,
        leading=22, alignment=TA_LEFT, spaceAfter=12
    )
    h1 = ParagraphStyle("H1", parent=ss["Normal"], fontSize=14, leading=18, spaceBefore=8, spaceAfter=6)
    h2 = ParagraphStyle("H2", parent=ss["Normal"], fontSize=12, leading=16, spaceBefore=6, spaceAfter=4)
    meta = ParagraphStyle("Meta", parent=ss["Normal"], fontSize=9, textColor=colors.grey, leading=12)
    mono = ParagraphStyle("Mono", parent=ss["Normal"], fontName=font_name, fontSize=9, leading=12)
    cell = ParagraphStyle("Cell",parent=ss["Normal"],fontName=font_name,fontSize=9,leading=12,wordWrap="CJK",spaceAfter=0,spaceBefore=0,)
    return ss, title, h1, h2, meta, mono, cell

TABLE_STYLE_BASE = TableStyle([
    ("FONT", (0, 0), (-1, -1), "Helvetica", 9),
    ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
    ("BOX", (0, 0), (-1, -1), 0.5, colors.black),
    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("ALIGN", (0, 0), (-1, 0), "CENTER"),
])

##--------------------------------------------------------------------------------------

# Genera un PDF genérico con secciones y tablas.
def build_pdf_report(
    output_path: str,
    title: Optional[str] = None,
    header: Optional[str] = "",
    subtitle: Optional[str] = None,
    subheader: Optional[str] = "",
    sections: Optional[List[Tuple[str, str]]] = None,   # [(heading, body_text)]
    tables: Optional[List[Tuple[str, List[List[str]], Optional[List[int]]]]] = None,  # [(title, data, colWidths)]
    logo_path_left: Optional[str] = None,
    logo_path_right: Optional[str] = None,
    pagesize=A4,
    ttf_path: Optional[str] = None,
) -> str:
    
    ensure_dir(output_path)
    font_name = register_font(ttf_path)
    ss, title_style, h1, h2, meta, mono, cell = _styles(font_name)

    doc = SimpleDocTemplate(
        output_path,
        pagesize=pagesize,
        leftMargin=40, rightMargin=40, topMargin=70, bottomMargin=40,
        title = title or header or "Documento sin nombre"
    )
    
    # Encabezado y pie
    header_cb, later_cb = _header_footer_factory(header, subheader, logo_path_left, logo_path_right)

    story: List = []

    # Titulos y subtitulos
    if title:
        story.append(Paragraph(title, title_style))

        if subtitle:
            story.append(Paragraph(subtitle, meta))

        story.append(Spacer(1, 12))

    # Ejemplo de como adjuntar texto suelto
    # story.append(Paragraph(f"Tamaño del documento = {doc.width:.0f} x {doc.height:.0f}", ss["Normal"]))

    # Secciones
    if sections:
        for head, body in sections:
            if head:
                story.append(Paragraph(head, h1))
            if body:
                for para in body.split("\n\n"):
                    story.append(Paragraph(para.strip(), ss["Normal"]))
                    story.append(Spacer(1, 6))
            story.append(Spacer(1, 8))

   # Tablas
    if tables:
        for table_title, data, col_widths in tables:
            if table_title:
                story.append(Paragraph(table_title, h2))
                story.append(Spacer(1, 4))

            # 1) Convertir strings → Paragraph (para que envuelva)
            conv = []
            for r, row in enumerate(data):
                if r == 0:
                    # encabezado en negrita
                    conv.append([Paragraph(f"<b>{html.escape(str(c))}</b>", cell) for c in row])
                else:
                    conv.append([Paragraph(html.escape(str(c)), cell) for c in row])

            # 2) Soportar anchos relativos (0–1) o absolutos
            widths = col_widths
            if col_widths and all(isinstance(w, (int, float)) and 0 < w <= 1 for w in col_widths):
                widths = [float(w) * doc.width for w in col_widths]

            # 3) LongTable para partir páginas y repetir header
            tbl = LongTable(conv, colWidths=widths, repeatRows=1)
            style = TableStyle(TABLE_STYLE_BASE.getCommands() + [
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
                ("LINEBEFORE", (0, 0), (0, -1), 0.25, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                # (opcional) si querés forzar wrap adicional:
                # ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ])
            tbl.setStyle(style)
            story.append(tbl)
            story.append(Spacer(1, 12))

    # Creado y construccion del documento
    document_name = os.path.basename(output_path)
    doc.build(story, onFirstPage=header_cb, onLaterPages=later_cb)

    return True, output_path, document_name



