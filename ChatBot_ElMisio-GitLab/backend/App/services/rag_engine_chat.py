import os
import time
import re
import json
import unicodedata
from typing import List, Optional

from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from rank_bm25 import BM25Okapi

from App.embeddings.memory import rag_memory # No borrar este import
from App.embeddings.hf_embeddings import embeddings
from App.services.alias import get_category_aliases, get_global_categories
from App.services.chat_history import ensure_conversation, get_last_messages, get_tokens_used_in_last_day, save_message
from App.services.retrieval import get_context_docs_with_soft_routing, category_from_query
from App.services.user_suspension import check_bad_message, is_user_suspended, suspend_user
from App.utils.pdf_utils import read_pdf_with_category
from App.utils.faiss_utils import *

##-------------------------------------------------------------------------------------

# Carga de variables de entorno
load_dotenv()

# --------------------------------------------------------------------------------------
# Utilidades generales
# --------------------------------------------------------------------------------------

# Trunca un texto a un máximo de N caracteres
def truncate_text(text: str, max_chars: int = 3000) -> str:
    if not text:
        return ""
    return text if len(text) <= max_chars else (text[:max_chars] + "…")

# Normalizacion de strings
def norm(string: str) -> str:
    """Normaliza texto para matching robusto de categorías/alias."""
    if not string:
        return ""
    string = unicodedata.normalize("NFKD", string).encode("ascii", "ignore").decode("ascii")
    string = string.lower()
    string = re.sub(r"\b(s\.?a\.?|s\.?a\.?i\.?c\.?)\b", "", string)  # remueve sufijos societarios
    string = re.sub(r"[^a-z0-9]+", " ", string).strip()
    return string

# Devuelve el mtime mas reciente de todos los archivos de la ruta
def get_latest_mtime(path: str) -> float:

    latest = 0.0
    if not os.path.exists(path):
        return latest
    
    for root, _, files in os.walk(path):
        for f in files:
            try:
                mt = os.path.getmtime(os.path.join(root, f))
                if mt > latest:
                    latest = mt

            except Exception:
                continue

    return latest

# --------------------------------------------------------------------------------------
# Construccion del BM25
# --------------------------------------------------------------------------------------

TOKEN_RE = re.compile(r"\w+")

# Tokeniza un texto para operaciones lexicas (BM25)
def tokenize(text: str):
    return TOKEN_RE.findall(text.lower())

# Agrega metadata a los documentos para BM25
def enrich_text_for_lex(doc):

    meta = getattr(doc, "metadata", {}) or {}
    category = meta.get("category_norm", "")

    print(f"\nmetadata: {meta} - categoria: {category}")

    aliases = get_category_aliases().get(category, [])

    print(f"aliases: {aliases}")

    base = doc.page_content or ""
    extra = " ".join([category] + [norm(a) for a in aliases])
    return f"{base}\n{extra}"

# Construccion del BM25
def build_bm25(all_documents):

    print("\n----------------------------------------------------------------------")
    print("\nConstruyendo BM25\n\nAsignando alias a las categorias")

    bm25_corpus_tokens = [tokenize(enrich_text_for_lex(doc)) for doc in all_documents]
    bm25 = BM25Okapi(bm25_corpus_tokens)
    idx2doc = {i: doc for i, doc in enumerate(all_documents)}
    return bm25, idx2doc

# --------------------------------------------------------------------------------------
# Funciones utilizadas en el process_chain
# --------------------------------------------------------------------------------------

# Transforma el historial de conversacion en formato LLM
def build_history_messages(user_history):
    msgs = []
    for question, answer in user_history:
        if question:
            msgs.append({"role": "user", "content": question})
        if answer:
            msgs.append({"role": "assistant", "content": answer})
    return msgs

# Construye la lista de aliases que aparecen en la pregunta actual y en el historial
def build_grouped_aliases_for_api(
    question: str,
    user_history: list[tuple[str, str]] | None,
    max_history_turns: int = 3,
    normalize: bool = True
    ):

    # Normalizacion local
    def local_norm(s: str) -> str:
        return " ".join(s.lower().strip().split()) if (normalize and isinstance(s, str)) else s

    grouped_aliases: dict[str, list[str]] = {}

    # Agregar aliases de una categoria/organismo a grouped_aliases
    def add_category(category: str | None):

        if not category:
            return
        
        # Agregar la categoria si ya no fue agregada
        if category not in grouped_aliases:
            grouped_aliases[category] = []

        # traer aliases de la tabla
        aliases_list = get_category_aliases().get(category, []) or []
        
        # normalizar y deduplicar antes de agregar
        alias_seen = set(grouped_aliases[category])

        for alias in aliases_list:
            alias_norm = local_norm(alias)

            if alias_norm and alias_norm not in alias_seen:
                grouped_aliases[category].append(alias_norm)
                alias_seen.add(alias_norm)

    # Agregado de aliases de la pregunta actual
    add_category(category_from_query(question))

    # Agregado de aliases de las ultimas N preguntas del historial
    for prev_q, _prev_a in (user_history or [])[-max_history_turns:]:
        add_category(category_from_query(prev_q or ""))

    # Armar salida
    grouped_list = [{"organism": category, "aliases": grouped_aliases[category]} for category in grouped_aliases.keys()]
    debug_str = "\n".join(f"{category} tiene los aliases {', '.join(grouped_aliases[category])}" for category in grouped_aliases.keys())

    return grouped_list, debug_str

# Retornar el nombre canonico de una categoria (De categoria normalizada a nombre de carpeta)
def get_canonical_category(category_names: List[str], catn: str | None) -> str | None:
    if not catn:
        return None
    else:

        # Si no existen categorías definidas, se retorna el nombre normalizado
        if category_names is None or len(category_names) == 0:
            return catn
        
        # Si existen categorias definidas, se retorna el nombre canónico (Nombre de la carpeta)
        else:
            canonical_by_norm = { norm(name): name for name in category_names }
            canonical_category = canonical_by_norm.get(catn, catn)

            return canonical_category


# Combina y deduplica dos listas de documentos, priorizando current sobre previous
def merge_and_dedup_context(current_docs, previous_docs, final_k=10):

    merged_documents = []
    index_by_chunk = {}  

    #---------------------------------------------------------------------------------

    # Trae el chunk_id de un documento
    def get_cid(doc, fallback_prefix):
        meta = getattr(doc, "metadata", {}) or {}
        cid = meta.get("chunk_id")

        if not cid:
            cid = f"{fallback_prefix}_{abs(hash(doc.page_content))}"
            meta["chunk_id"] = cid
            doc.metadata = meta

        return cid

    # Trae el origen de un documento
    def get_origin(doc, default):
        meta = getattr(doc, "metadata", {}) or {}

        if "origin" not in meta:
            meta["origin"] = default
            doc.metadata = meta

        return meta["origin"]

    # Trae la fecha de modificacion de un documento
    def get_mod_date(doc):
        return (getattr(doc, "metadata", {}) or {}).get("mod_date", "")

    #---------------------------------------------------------------------------------

    # Decide si reemplazar un documento existente por uno nuevo
    def logic_replace(existing_doc, new_doc):
        existing_origin = get_origin(existing_doc, "unknown")
        new_origin = get_origin(new_doc, "unknown")

        # Si el documento nuevo es current y el existente es previous, reemplazar
        if existing_origin == "previous" and new_origin == "current":
            return True

        # Si ambos son del mismo origen y el nuevo es más reciente, reemplazar
        if existing_origin == new_origin:
            if get_mod_date(existing_doc) < get_mod_date(new_doc):
                return True

        # Si no se cumple ninguna, no reemplazar
        return False

    #---------------------------------------------------------------------------------

    # Insertar primero los documentos actuales
    for doc in current_docs:
        origin = get_origin(doc, "current")
        cid = get_cid(doc, "current")

        if cid in index_by_chunk:
            index = index_by_chunk[cid]
            if logic_replace(merged_documents[index], doc):
                merged_documents[index] = doc

        else:
            index_by_chunk[cid] = len(merged_documents)
            merged_documents.append(doc)

    # Insertar luego los documentos previos
    for doc in previous_docs:
        origin = get_origin(doc, "previous")
        cid = get_cid(doc, "previous")

        if cid in index_by_chunk:
            index = index_by_chunk[cid]
            if logic_replace(merged_documents[index], doc):
                merged_documents[index] = doc

        else:
            index_by_chunk[cid] = len(merged_documents)
            merged_documents.append(doc)

    # Truncar a final_k si se especifico 'final_k'
    if final_k is not None and final_k > 0:
        merged_documents = merged_documents[:final_k]

    return merged_documents

# Imprime los chunks seleccionados para debug
def print_chunks(docs, title="CHUNKS SELECCIONADOS", max_chars=100):

    print("\n" + "=" * 8, title, "=" * 8)

    for i, d in enumerate(docs, 1):
        meta = getattr(d, "metadata", {}) or {}
        cat = meta.get("category") or meta.get("categoria")
        src = meta.get("origin") or meta.get("pdf_name") or meta.get("file") or "¿origen?"
        cid = meta.get("chunk_id", f"doc_{i}")
        mod = meta.get("mod_date") or meta.get("fecha")
        print(f"\n[{i:02d}] chunk_id={cid}  cat={cat}  src={src}  mod={mod}")
        text = (d.page_content or "").replace("\n", " ")

        if len(text) > max_chars:
            text = text[:max_chars] + "..."

        print(text)

    print("=" * 8 + "\n")

##-----------------------------------------------------------------------------------
# Deteccion de categoria con LLM
##-----------------------------------------------------------------------------------

# Construye candidatos de categorías a partir de la metadata de los documentos
def build_category_candidates(context_documents, per_cat_max=2):
    category_candidates = {}

    for doc in context_documents or []:
        category = (doc.metadata.get("category") or "").strip()

        if not category:
            continue

        category_candidates.setdefault(category, [])

        if len(category_candidates[category]) >= per_cat_max:
            continue

        category_candidates[category].append({
            "title": (doc.metadata.get("title") or doc.metadata.get("source") or "(sin título)")[:120],
            "snippet": (doc.page_content or "").replace("\n", " ")[:300],
        })
        
    return category_candidates

# Detectar la categoria que mejor responde a una pregunta, de categorias candidatas
def llm_detect_category_simple(
        question: str, 
        category_candidates: dict, 
        chatbot, 
        model: Optional[str] = None,
        aliases_for_api: Optional[list[dict]] = None
    ) -> Optional[str]:

    # Si no hay candidatos, retornar None
    if not category_candidates:
        return None, None

    ##-----------------------------------------------------------------------------------

    system_msg = (
        "Sos un adjudicador de categoría.\n"
        "Tarea: elegí UNA categoría de la lista 'candidates' que mejor responda la 'question'.\n"
        "\n"
        "Reglas:\n"
        "- Usá 'categories_aliases' como pistas de mapeo alias→organismo: si la pregunta contiene un alias listado para un organismo que está en 'candidates', elegí esa categoría.\n"
        "- Si la pregunta no corresponde claramente a ninguna categoría de 'candidates', devolvé null.\n"
        "- NO inventes categorías fuera de 'candidates'.\n"
        "- Devolvé JSON estricto SIN texto extra."
    )

    schema_hint = (
        'Respondé EXACTAMENTE este JSON: {"detected_category": "<string o null>"} '
        'Si ninguna categoría aplica, usá null.'
    )

    user_payload = {
        "question": question,
        "candidates": category_candidates,
        "categories_aliases": aliases_for_api or []
    }

    ##-----------------------------------------------------------------------------------

    judge = chatbot.bind(temperature=0.0)
    if model:
        judge = judge.bind(model=model)

    messages = [
        SystemMessage(content=system_msg),
        HumanMessage(content=schema_hint),
        HumanMessage(content=json.dumps(user_payload, ensure_ascii=False)),
    ]

    # Llamado del LLM
    t0 = time.perf_counter()
    response = judge.invoke(messages)
    latency_ms = int((time.perf_counter() - t0) * 1000)

    tokens_in = tokens_out = None
    usage = getattr(response, "usage_metadata", None) or getattr(response, "response_metadata", None) or {}
    tokens_in = usage.get("input_tokens") or usage.get("prompt_tokens")
    tokens_out = usage.get("output_tokens") or usage.get("completion_tokens")  

    llm_simple_metrics = {
        "latency_ms": latency_ms,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
    }

    ##-----------------------------------------------------------------------

    # Extraer texto de la respuesta (JSON)
    raw_text = (response.content or "").strip()
    extracted_text = re.search(r'\{.*\}', raw_text, re.S)
    raw_text = extracted_text.group(0) if extracted_text else None

    # Si no se extrajo JSON, retornar None
    if not raw_text:
        return None, llm_simple_metrics

    # Parsear JSON
    try:
        parsed_text = json.loads(raw_text)
    except Exception:
        return None, llm_simple_metrics

    # Conseguir la categoria detectada
    detected_category = parsed_text.get("detected_category", None)

    print(f"Categoria detectada por la LLM (Sin procesar): {detected_category}")

    # Si trajo un string, verificar que sea valida (Este en los candidatos)
    if isinstance(detected_category, str):
        detected_category = detected_category.strip()

        if not detected_category or detected_category not in category_candidates:
            return None, llm_simple_metrics
        else:
            return detected_category, llm_simple_metrics
        
    # Si trajo None/Null, retornar None
    return None, llm_simple_metrics

# --------------------------------------------------------------------------------------
# RECARGA DE LA BASE DE CONOCIMIENTO
# --------------------------------------------------------------------------------------

# Recarga la base de conocimiento, indices faiss y BM25 si hubo cambios, o si se fuerza el cambio
def reload_knowledge_base(force: bool = False) -> None:

    if force:
        print("\n--- Forzando recarga de la base de conocimiento... ---\n")
    else:
        print("\n--- Verificando cambios en la base de conocimiento... ---\n")

    # Utiliza las varibales globales
    global category_names, all_documents, bm25, idx2doc, indices_por_categoria, global_faiss, last_bc_mtime

    # Si no existe la carpeta de la base de conocimiento, lanza error
    if not os.path.exists(path_base_conocimiento_resumido):
        raise FileNotFoundError(f"La carpeta 'base_conocimiento_resumido' no existe: {path_base_conocimiento_resumido}")

    # Verifica si hubo cambios en la base de conocimiento, o si se fuerza la recarga
    current_bc_mtime = get_latest_mtime(path_base_conocimiento_resumido)

    if not force and current_bc_mtime and current_bc_mtime == last_bc_mtime:
        # Si no hubo cambios o no se fuerza, se retorna nada
        print(" - No se detectaron cambios en la base de conocimiento. No se recarga nada.\n")
        return

    #-----------------------------------------------------------------------------------

    # Leer todos los nombres de categorias (subcarpetas)
    category_names = [
        name
        for name in os.listdir(path_base_conocimiento_resumido)
        if os.path.isdir(os.path.join(path_base_conocimiento_resumido, name))
    ]

    print(" - Category_names cargados")

    # Leer e indexar todos los PDFs
    all_documents = []
    for category in category_names:
        pdf_dir = os.path.join(path_base_conocimiento_resumido, category)
        if not os.path.exists(pdf_dir):
            continue
        for file in os.listdir(pdf_dir):
            pdf_path = os.path.join(pdf_dir, file)
            docs = read_pdf_with_category(pdf_path, category)
            all_documents.extend(docs)

    print(" - all_documents cargados")

    # Asegurar metadata útil
    for i, doc in enumerate(all_documents):
        meta = getattr(doc, "metadata", {}) or {}
        if "chunk_id" not in meta:
            meta["chunk_id"] = f"chunk_{i}"
        cat_raw = meta.get("category") or meta.get("categoria") or ""
        meta["category_norm"] = norm(cat_raw)
        doc.metadata = meta

    print(" - all_documents metadata cargada")

    # Construir bm25 / idx2doc
    bm25, idx2doc = build_bm25(all_documents)

    print(" - BM25 construido")

    # FAISS indices por categoria (fallback/tooling)
    index_directory = os.path.join(os.path.dirname(os.path.dirname(__file__)), "faiss_index")
    indices_por_categoria = load_faiss_indices(category_names, embeddings, index_directory)
    if not indices_por_categoria or len(indices_por_categoria) < len(category_names):
        indices_por_categoria = create_faiss_indices(category_names, all_documents, embeddings, index_directory)

    print(" - FAISS indices por categoria cargados/creados")

    # FAISS global (preferido)
    global_faiss = load_global_faiss(embeddings, index_directory)
    if global_faiss is None:
        global_faiss = create_global_faiss(all_documents, embeddings, index_directory)

    print(" - FAISS global cargado/creado")

    # actualizar timestamp de referencia
    last_bc_mtime = current_bc_mtime

    print("\n--- Recarga de la base de conocimiento completada. ---\n")

# --------------------------------------------------------------------------------------
# AL CARGAR EL PROGRAMA
# --------------------------------------------------------------------------------------

# Ruta a la carpeta raíz de la base de conocimiento
path_base_conocimiento_resumido = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "base_conocimiento_resumido",)

# Carga del comportamiento del chatbot (system prompt)
chatbot_behaviour_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "chatbot_behaviour_template.txt")
with open(chatbot_behaviour_path, "r", encoding="utf-8") as f:
    chatbot_behaviour = f.read()

# Carga de API externa
api_key = os.getenv("GROQ_API_KEY")
chat_groq = ChatGroq(temperature=1, model="llama-3.3-70b-versatile", api_key=api_key)

# Variables globales para el process_chain
category_names: list[str] = []
all_documents: list = []
bm25 = None
idx2doc = None
indices_por_categoria = None
global_faiss = None

# Ultima fecha de modificacion de la base de conocimiento
last_bc_mtime: float = 0.0

# Inicializacion de variables globales
reload_knowledge_base(force=True)

# --------------------------------------------------------------------------------------
# Definicion de variables que se utilizan en la funcion process_chain
# --------------------------------------------------------------------------------------

# Maximo de tokens del usuario en las ultimas 24 horas
max_tokens_daily = 20000

# Cantidad de mensajes previos a considerar en el historial
max_history_messages = 5

# Cantidad de mensajes previos a considerar para recuperar documentos
max_history_questions_for_context= 3

# Documentos extraidos por preguntas previas
documents_per_history_question = 4

# Documentos extraidos por pregunta actual
documents_per_current_question = 5

# Documentos totales a devolver (despues de unir y deduplicar)
max_final_context_documents = 7

# Truncar los documentos del contexto a N caracteres
truncate_context_documents = True
truncate_context_documents_chars = 1200
truncate_all_context_documents = False
truncate_all_context_documents_chars = 6000

# Imprimir mensajes debug en consola
enable_debug_prints = True

# --------------------------------------------------------------------------------------
# FUNCION PRINCIPAL DE PROCESAMIENTO DE CONSULTAS
# --------------------------------------------------------------------------------------

def process_chain(question: str, user_id: int, conversation_id: Optional[int] = None) -> dict:

    try:

        #------------------------------------------------------------------------
        # Verificado de suspension y mensajes indebidos
        #------------------------------------------------------------------------

        bad_message, suspension_severity, suspension_reason = check_bad_message(question)

        if bad_message:

            if enable_debug_prints:
                print(f"Mensaje indebido detectado:\n{question}\nRazon: {suspension_reason}, Severidad {suspension_severity}")

            suspend_user(user_id, question, suspension_severity, suspension_reason)

        #-------------------------------------------------------------------------

        user_suspended, suspension_data = is_user_suspended(user_id)

        if user_suspended:
            reason = suspension_data.get("reason") or "Mensaje indebido"
            end = suspension_data.get("effective_end") or suspension_data.get("end_suspension")

            if enable_debug_prints:
                print(f"Usuario id {user_id} esta suspendido temporalmente, razon: {reason}, final de suspension: {end}")

            raise RuntimeError(f"Tu cuenta esta temporalmente suspendida, razon: {reason}. La suspension finaliza el {end}. 901")

        #------------------------------------------------------------------------
        # Verificado de tokens maximos diarios del usuario
        #------------------------------------------------------------------------

        #Trae las metricas de los mensajes de las ultimas 24 horas de un usuario
        daily_metrics_user = get_tokens_used_in_last_day(user_id = user_id)

        tokens_in  = daily_metrics_user.get("tokens_in")  or 0
        tokens_out = daily_metrics_user.get("tokens_out") or 0

        daily_tokens_used = tokens_in + tokens_out

        if enable_debug_prints:
            print(f"Tokens usados en las ultimas 24 horas: {daily_tokens_used}")
            print(f"Tokens diarios maximos permitidos: {max_tokens_daily}")

        # Si el monto de tokens utilizado supera el maximo diario, llama al error correspondiente
        if (daily_tokens_used >= max_tokens_daily):

            raise RuntimeError("max_tokens_achieved, 900")

        #------------------------------------------------------------------------
        # Procesado de la pregunta
        #------------------------------------------------------------------------

        # Define si la conversation_id existe o crea una nueva si es 'None'
        conv_id = ensure_conversation(user_id = user_id, conversation_id = conversation_id)

        # Recibe la conversación y devuelve las últimas N preguntas y respuestas
        user_history = get_last_messages(conv_id, limit = max_history_messages)

        if enable_debug_prints and user_history:
            memory_context = "\nHistorial:\n" + "\n".join(
                [f"Usuario: {question}\nBot: {answer}" for question, answer in user_history]
            )
            print(f"preguntas anteriores: {memory_context}")

        #-----------------------------------------------------------------------

        # Recuperacion de documentos de preguntas anteriores
        previous_context_documents = []

        if user_history:
            for previous_question, previous_answer in user_history[-max_history_questions_for_context:]:
                previous_context_documents_q = get_context_docs_with_soft_routing(
                    previous_question,
                    bm25 = bm25,
                    idx2doc = idx2doc,
                    global_faiss = global_faiss,
                    indices_por_categoria = indices_por_categoria,
                    topk_lex = 40,
                    topk_vec = 40,
                    final_k = documents_per_history_question,
                    print_debug = False
                )

                previous_context_documents.extend(previous_context_documents_q)

        if enable_debug_prints and user_history:
            # marcá origen para debug
            for d in previous_context_documents:
                meta = getattr(d, "metadata", {}) or {}
                meta.setdefault("origin", "previous")
                d.metadata = meta

            print_chunks(previous_context_documents, title="CHUNKS DE PREGUNTAS ANTERIORES")

        #-----------------------------------------------------------------------

        # Recuperacion de documentos de la pregunta actual
        current_context_documents = get_context_docs_with_soft_routing(
            question,
            bm25 = bm25,
            idx2doc = idx2doc,
            global_faiss = global_faiss,
            indices_por_categoria = indices_por_categoria,
            topk_lex = 80,
            topk_vec = 80,
            final_k = documents_per_current_question,
            print_debug = enable_debug_prints
        )
        
        if enable_debug_prints:
            # Marca origen para debug
            for d in current_context_documents:
                meta = getattr(d, "metadata", {}) or {}
                meta.setdefault("origin", "current")
                d.metadata = meta

            print_chunks(current_context_documents, title=f"CHUNKS PARA: {question}")

        #--------------------------------------------------------------------------

        # Combinar documentos de contexto actuales y anteriores, deduplicando
        context_documents = []

        context_documents = merge_and_dedup_context(
            current_context_documents,
            previous_context_documents,
            final_k = max_final_context_documents
        )

        if enable_debug_prints:
            print_chunks(context_documents, title="CONTEXT DOCUMENTS (unificado + dedup)")

        #-----------------------------------------------------------------------

        # Determinar los alias que aparecen en la pregunta actual y en el historial
        aliases_for_api, debug_str = build_grouped_aliases_for_api(
            question = question,
            user_history = user_history,
            max_history_turns = max_history_messages,              
            normalize = True    
        )

        if enable_debug_prints:
            print(debug_str)
      
        #-----------------------------------------------------------------------

        # Determinar la categoria de la pregunta actual
        category_candidates = build_category_candidates(context_documents, per_cat_max=2)

        detected_category, llm_simple_metrics = llm_detect_category_simple(
            question=question,
            category_candidates=category_candidates,
            chatbot=chat_groq,     
            aliases_for_api=aliases_for_api,            
            model=None                
        )

        detected_category = get_canonical_category(category_names, detected_category)

        if enable_debug_prints:
            print(f"Categoria detectada por la LLM: {detected_category}")

        #------------------------------------------------------------------------
        # Construccion del Prompt con todos los elementos
        #------------------------------------------------------------------------

        # 1 - Agregado de mensajes del comportamiento del sistema
        messages = [SystemMessage(content=chatbot_behaviour)]
        
        # 2 - Agregado de historial previo como mensajes
        history_msgs = build_history_messages(user_history or [])
        for m in history_msgs:
            if m["role"] == "assistant":
                messages.append(AIMessage(content=m["content"]))
            else:
                messages.append(HumanMessage(content=m["content"]))

        # 3 - Agregado de alias detectados en las preguntas actuales y anteriores
        if aliases_for_api:
            messages.append(AIMessage(content=f"[Nota de alias]: {aliases_for_api}"))

        # 4 - Agregado del contexto documental
        if truncate_context_documents:
            context_text = "\n\n".join([truncate_text(doc.page_content, truncate_context_documents_chars) for doc in context_documents])
        else:
            context_text = "\n\n".join([doc.page_content for doc in context_documents])
            
        if truncate_all_context_documents:
            messages.append(AIMessage(
                content=truncate_text(
                    "Contexto de documentos (no citar literalmente, usar para fundamentar):\n" + context_text,
                    max_chars=truncate_all_context_documents_chars
                )
            ))
            
        else:
            messages.append(AIMessage(
                content="Contexto de documentos (no citar literalmente, usar para fundamentar):\n" + context_text
            ))
        
        # 5 - Agregado de la pregunta actual del usuario
        messages.append(HumanMessage(content=question))

        #------------------------------------------------------------------------------

        # Ejecucion de la API externa
        t0 = time.perf_counter()
        response = chat_groq.invoke(messages)
        latency_ms = int((time.perf_counter() - t0) * 1000)

        # Metricas para la BD
        answer = getattr(response, "content", str(response))
        tokens_in = tokens_out = None
        usage = getattr(response, "usage_metadata", None) or getattr(response, "response_metadata", None) or {}
        tokens_in = usage.get("input_tokens") or usage.get("prompt_tokens")
        tokens_out = usage.get("output_tokens") or usage.get("completion_tokens")  

        # Agregado de métricas de la LLM simple
        if llm_simple_metrics:
            latency_ms += llm_simple_metrics.get("latency_ms", 0)
            tokens_in = (tokens_in or 0) + (llm_simple_metrics.get("tokens_in") or 0)
            tokens_out = (tokens_out or 0) + (llm_simple_metrics.get("tokens_out") or 0)

        # Guardado en la BD
        msg_id = save_message(
            conversation_id=conv_id,
            message_text=question,
            detected_category=str(detected_category) if detected_category is not None else None,
            response_text=answer,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
        )

        # Retornado de la respuesta
        return {
            "conversation_id": conv_id,
            "message_id": msg_id,
            "answer": answer,
            "category": str(detected_category) if detected_category is not None else None,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "latency_ms": latency_ms,
        }

    except Exception as e:
        
        error_msg = str(e)

        answer = error_msg

        # Si el error es por tokens maximos alcanzados en el sistema
        if "429" in error_msg or "rate limit" in error_msg.lower():
            answer = "Nuestros servidores están ocupados actualmente, intente de nuevo más tarde. 429"
        
        # Si el error es por mensaje demasiado largo para la API externa
        elif "413" in error_msg or "too large" in error_msg.lower():
            answer = "Nuestros servidores están ocupados actualmente, intente de nuevo más tarde. 413"

        # Si el error es por demasiados tokens consumidos por dia por usuario
        elif "900" in error_msg or "max_tokens_achieved" in error_msg.lower():
            answer = "Ha llegado al limite de mensajes diarios permitidos con este Chatbot, intente de nuevo mas tarde. 900" 

        elif "901" in error_msg or "temporalmente suspendida" in error_msg.lower():
            answer = error_msg

        else:
            answer = f"Error al generar la respuesta: {error_msg}"

        return {
            "conversation_id": conversation_id or 0,
            "message_id": 0,
            "answer": answer,
            "category": None,
            "tokens_in": None,
            "tokens_out": None,
            "latency_ms": None,
        }
