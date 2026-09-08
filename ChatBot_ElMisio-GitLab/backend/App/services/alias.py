import json
import os
import re
import unicodedata
from typing import Dict, List, Set, Optional, Tuple, Any

from fastapi import UploadFile

# ---------------------------------------------------------------------
# Ubicación del JSON de aliases
# ---------------------------------------------------------------------

path_aliases_json = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "aliases.json")
print(path_aliases_json)

# ---------------------------------------------------------------------
# Caché en memoria
# ---------------------------------------------------------------------

alias_cache: Dict[str, Any] = {
    "data": None,   # dict con el JSON parseado
    "mtime": None,  # float con la fecha de modificación del archivo
    "path": path_aliases_json,
}

# ---------------------------------------------------------------------
# Normalización
# ---------------------------------------------------------------------

# Normalizacion de strings
def norm(s: Optional[str]) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    s = re.sub(r"\b(s\.?a\.?|s\.?a\.?i\.?c\.?)\b", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return " ".join(s.split())

# ---------------------------------------------------------------------
# Lectura y caché
# ---------------------------------------------------------------------

# Permite leer el tiempo de modificación del archivo JSON de aliases
def read_alias_json_mtime(path: str) -> float:
    try:
        return os.path.getmtime(path)
    except OSError as e:
        raise FileNotFoundError(f"No se puede acceder a {path}: {e}") from e

# Lectura del archivo JSON
def read_alias_json(path: str) -> dict:
    if not os.path.exists(path):
        raise FileNotFoundError(f"aliases.json no encontrado en {path}")
    
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)

        if not isinstance(data, dict):
            raise ValueError(f"El contenido de {path} no es un objeto JSON válido.")
        
        return data

# Refresca la caché si el archivo cambio o si se fuerza el cambio
def refresh_cache(force_refresh: bool = False) -> None:

    path = alias_cache["path"]
    previous_mtime = alias_cache.get("mtime")

    try:
        actual_mtime = read_alias_json_mtime(path)

    except FileNotFoundError:
        raise
    
    # Si cambio el mtime o se fuerza la recarga o alias_cache esta vacio, sobrescribir el cache
    if force_refresh or alias_cache["data"] is None or previous_mtime != actual_mtime:
        data = read_alias_json(path)
        alias_cache["data"] = data
        alias_cache["mtime"] = actual_mtime

# Recarga el archivo de aliases desde una nueva ruta (si se provee)
def reload_aliases(new_path: Optional[str] = None) -> None:

    if new_path:
        alias_cache["path"] = new_path

    refresh_cache(force=True)

# ---------------------------------------------------------------------
# Funciones públicas
# ---------------------------------------------------------------------

# Devuelve la ruta del archivo de aliases en uso
def get_aliases_path() -> str:
    return alias_cache["path"]

# Devuelve un dict con las categorías/organismos y sus aliases
def get_category_aliases(
    normalize_categories: bool = True,
    normalize_aliases: bool = True,
    watch_file: bool = True
) -> Dict[str, List[str]]:

    # Si se pide, refrescar la caché si el mtime cambió
    if watch_file:
        refresh_cache()

    # Si no se pide, revisar que el cache esté tenga datos
    else:
        if alias_cache["data"] is None:
            refresh_cache(force_refresh = True)

    #--------------------------------------------------------------------------------

    raw_json = alias_cache["data"] or {}
    raw_cats = raw_json.get("categories", {}) or {}

    if not isinstance(raw_cats, dict):
        raise ValueError("El campo 'categories' del JSON debe ser un objeto {categoria: [aliases]}.")

    output: Dict[str, List[str]] = {}

    for category_name, aliases in raw_cats.items():

        # Asegurar que aliases es una lista
        if not isinstance(aliases, list):
            aliases = [str(aliases)]

        if normalize_categories:
            category = norm(category_name)
        else:
            category = str(category_name)

        if normalize_aliases:
            output[category] = [norm(alias) for alias in aliases]
        else: 
            output[category] = [str(alias) for alias in aliases]

    return output

# Devuelve un set con las categorías globales
def get_global_categories(
    normalize_categories: bool = True,
    watch_file: bool = True
) -> Set[str]:
    
    # Si se pide, refrescar la caché si el mtime cambió
    if watch_file:
        refresh_cache()

    # Si no se pide, revisar que el cache esté tenga datos
    else:
        if alias_cache["data"] is None:
            refresh_cache(force_refresh = True)

    #--------------------------------------------------------------------------------

    raw_json = alias_cache["data"] or {}
    globals_list = raw_json.get("global_categories", []) or []

    if not isinstance(globals_list, list):
        raise ValueError("El campo 'global_categories' del JSON debe ser una lista.")

    if normalize_categories:
        return {norm(category) for category in globals_list}
    else:
        return {str(category) for category in globals_list}

# Devuelve el json de los alias
def get_aliases_json() -> tuple[bool, str]:
    
    if not os.path.isfile(path_aliases_json):
        return False, "No se encuentra el json de aliases"
    
    return True, path_aliases_json

# Actualiza el json de los alias
def update_aliases_json(file: UploadFile) -> tuple[bool, str]:
    
    if not file or file.filename == "":
        return False, "Por favor, ingrese un documento .json"

    # Validar que el archivo sea de tipo .pdf
    if file.content_type != "application/json":
        return False, "Solo se permiten archivos JSON."
    
    try:
        with open(path_aliases_json, "wb") as f:
            f.write(file.file.read())

        return True, f"Nuevo archivo .json de aliases cargado correctamente."

    except Exception as e:
        return False, f"Error al subir el archivo: {str(e)}"

