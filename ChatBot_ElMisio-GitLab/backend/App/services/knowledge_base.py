
import os
import re
import shutil
import time

from typing import Dict, List, Optional
from fastapi import UploadFile

from App.services.rag_engine_tools import llm_resume_document
from App.utils.pdf_utils import read_pdf_with_category
from App.utils.helpers import humanize_age

##------------------------------------------------------

path_base_conocimiento_original = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "base_conocimiento_original")
path_base_conocimiento_resumido = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "base_conocimiento_resumido")

##------------------------------------------------------

def create_category(category_name: str) -> tuple[bool, str]:

    #Sanitizacion
    category_name = category_name.strip()

    if not category_name:
        return False, "El nombre de la categoría no puede estar vacío."

    if not re.match(r'^[\w\- ]+$', category_name):
        return False, "Nombre de categoría inválido. Solo se permiten letras, números, espacios, guion y guion bajo."

    ##------------------------------------------------------------------------------------

    path_new_category_original = os.path.join(path_base_conocimiento_original, category_name)
    path_new_category_resumed = os.path.join(path_base_conocimiento_resumido, category_name)

    if os.path.exists(path_new_category_original):
        return False, "La categoría ya existe."

    try:
        os.makedirs(path_new_category_original)
        os.makedirs(path_new_category_resumed)
        return True, f"Categoría '{category_name}' creada correctamente."
    except Exception as e:
        return False, f"Error al crear la categoría: {str(e)}"

def delete_category(category_name: str) -> tuple[bool, str]:

    #Sanitizacion
    category_name = category_name.strip()

    if not category_name:
        return False, "El nombre de la categoría no puede estar vacío."

    if not re.match(r'^[\w\- ]+$', category_name):
        return False, "Nombre de categoría inválido. Solo se permiten letras, números, espacios, guion y guion bajo."

    ##------------------------------------------------------------------------------------

    category_path_original = os.path.join(path_base_conocimiento_original, category_name)
    category_path_resumed = os.path.join(path_base_conocimiento_resumido, category_name)

    if not os.path.exists(category_path_original) or not os.path.isdir(category_path_original):
        return False, "La categoría no existe."

    try:
        # Eliminar carpeta y su contenido
        shutil.rmtree(category_path_original)
        shutil.rmtree(category_path_resumed)
        
        return True, f"Categoría '{category_name}' eliminada correctamente."
    except Exception as e:
        return False, f"Error al eliminar la categoría: {str(e)}"
 
def get_all_category_names() -> list[str]:
    try:
        categoryNames = [name for name in os.listdir(path_base_conocimiento_original) if os.path.isdir(os.path.join(path_base_conocimiento_original, name))]
        return categoryNames
    
    except Exception as e:
        return []

##------------------------------------------------------

def add_document(category_name: str, file: UploadFile) -> tuple[bool, str]:
    
    # Sanitizacion
    if not category_name:
        return False, "El nombre de la categoría no puede estar vacío."
    
    if not re.match(r'^[\w\- ]+$', category_name):
        return False, "Nombre de categoría inválido."
    
    if not file or file.filename == "":
        return False, "Por favor, ingrese un documento .pdf"

    # Validar que el archivo sea de tipo .pdf
    if file.content_type != "application/pdf":
        return False, "Solo se permiten archivos PDF."

    ##----------------------------------------------------------

    path_category = os.path.join(path_base_conocimiento_original, category_name)
    if not os.path.exists(path_category):
        return False, "La categoría no existe."

    # Definir path del nuevo archivo
    file_path = os.path.join(path_category, file.filename)

    try:
        with open(file_path, "wb") as f:
            f.write(file.file.read())
    
        # Creado y resumen del documento
        document = read_pdf_with_category(file_path, category_name)

        success, message = llm_resume_document(document[0], file.filename, category_name)
        if not success:
            return False, message

        return True, f"Archivo '{file.filename}' y su resumen, subido correctamente a la categoría '{category_name}'."

    except Exception as e:
        return False, f"Error al subir el archivo: {str(e)}"

def get_all_documents_names_in_category(category_name: str) -> tuple[bool, list[str] | str]:
    
    # Sanitizacion
    if not category_name:
        return False, "El nombre de la categoría no puede estar vacío."
    
    if not re.match(r'^[\w\- ]+$', category_name):
        return False, "Nombre de categoría inválido."

    ##-------------------------------------------------------------------------------------------

    category_path = os.path.join(path_base_conocimiento_original, category_name)

    if not os.path.exists(category_path) or not os.path.isdir(category_path):
        return False, "La categoría no existe"

    try:
        documents = [
            doc for doc in os.listdir(category_path)
            if os.path.isfile(os.path.join(category_path, doc))
        ]
        return True, documents
    except Exception as e:
        return False, f"Error al listar documentos: {str(e)}"
    
def get_original_document(category_name: str, document_name: str) -> tuple[bool, str]:
    
    # Sanitizacion
    if not category_name:
        return False, "El nombre de la categoría no puede estar vacío."

    if not re.match(r'^[\w\- ]+$', category_name):
        return False, "Nombre de categoría inválido."
    
    if not document_name:
        return False, "El nombre del documento no puede estar vacío."
    
    ##-------------------------------------------------------------------------------

    category_path = os.path.join(path_base_conocimiento_original, category_name)
    
    if not os.path.exists(category_path) or not os.path.isdir(category_path):
        return False, "La categoría no existe"
    
    document_path = os.path.join(category_path, document_name)
    
    if not os.path.isfile(document_path):
        return False, "El documento no existe en esa categoría"
    
    return True, document_path

def get_resumed_document(category_name: str, document_name: str) -> tuple[bool, str]:
    
    # Sanitizacion
    if not category_name:
        return False, "El nombre de la categoría no puede estar vacío."

    if not re.match(r'^[\w\- ]+$', category_name):
        return False, "Nombre de categoría inválido."
    
    if not document_name:
        return False, "El nombre del documento no puede estar vacío."
    
    ##-------------------------------------------------------------------------------

    category_path = os.path.join(path_base_conocimiento_resumido, category_name)
    
    if not os.path.exists(category_path) or not os.path.isdir(category_path):
        return False, "La categoría no existe"
    
    document_path = os.path.join(category_path, document_name)
    
    if not os.path.isfile(document_path):
        return False, "El documento no existe en esa categoría"
    
    return True, document_path

def delete_document(category_name: str, document_name: str) -> tuple[bool, str]:
    
    # Sanitizacion
    if not category_name:
        return False, "El nombre de la categoría no puede estar vacío."

    if not re.match(r'^[\w\- ]+$', category_name):
        return False, "Nombre de categoría inválido."
    
    if not document_name:
        return False, "El nombre del documento no puede estar vacío."
    
    ##-------------------------------------------------------------------------------
    
    category_path_original = os.path.join(path_base_conocimiento_original, category_name)
    category_path_resumed = os.path.join(path_base_conocimiento_resumido, category_name)

    if not os.path.exists(category_path_original) or not os.path.isdir(category_path_original):
        return False, "La categoría no existe"

    document_path_original = os.path.join(category_path_original, document_name)
    document_path_resumed = os.path.join(category_path_resumed, document_name)

    if not os.path.isfile(document_path_original):
        return False, "El documento no existe en esa categoría"

    try:
        os.remove(document_path_original)
        os.remove(document_path_resumed)

        return True, "Documento eliminado correctamente"
    except FileNotFoundError:
        return False, "El documento no fue encontrado al intentar eliminarlo"
    except Exception as e:
        return False, f"Error inesperado al eliminar el documento: {str(e)}"

##------------------------------------------------------

# Devuelve los documentos más antiguos de cada categoría, ordenados del más viejo al más nuevo
def get_oldest_docs_by_category(limit: Optional[int] = None) -> List[Dict]:
    categoryNames = get_all_category_names()
    if not categoryNames:
        return []

    documents = []
    now = time.time()

    for category in categoryNames:
        path_category = os.path.join(path_base_conocimiento_original, category)
        if not os.path.isdir(path_category):
            continue

        files = [
            doc for doc in os.listdir(path_category)
            if os.path.isfile(os.path.join(path_category, doc))
        ]
        if not files:
            continue

        oldest_doc = min(files, key=lambda d: os.path.getmtime(os.path.join(path_category, d)))
        oldest_path = os.path.join(path_category, oldest_doc)
        ts = os.path.getmtime(oldest_path)
        age = now - ts

        documents.append({
            "docname": oldest_doc,
            "category": category,
            "antiguedad": age,
            "antiguedad_humanizada": humanize_age(age)
        })

    # Orden: más viejos primero
    documents.sort(
        key=lambda r: os.path.getmtime(os.path.join(path_base_conocimiento_original, r["category"], r["docname"]))
    )

    # Aplicar límite
    if limit is None:
        return documents
    if limit <= 0:
        return []
    return documents[:limit]





        
