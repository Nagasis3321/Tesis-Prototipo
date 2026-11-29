import re
import unicodedata
from collections import defaultdict, Counter

from App.services.alias import get_category_aliases, get_global_categories
from App.utils.faiss_utils import *

##------------------------------------------------------------------------------------
# Utilidades
#------------------------------------------------------------------------------------

# Normalizacion de strings
def norm(string: str) -> str:
    if not string:
        return ""
    string = unicodedata.normalize("NFKD", string).encode("ascii", "ignore").decode("ascii")
    string = string.lower()
    string = re.sub(r"\b(s\.?a\.?|s\.?a\.?i\.?c\.?)\b", "", string) 
    string = re.sub(r"[^a-z0-9]+", " ", string).strip()
    return string

TOKEN_RE = re.compile(r"\w+")

# Tokeniza un texto para operaciones lexicas (BM25)
def tokenize(text: str):
    return TOKEN_RE.findall(text.lower())

# --------------------------------------------------------------------------------------
# MANEJO DE ALIAS Y CATEGORÍAS
# --------------------------------------------------------------------------------------

# Retorna todos los organismos y alias que aparecen en un pregunta (Para el analizador lexico)
def expand_query(query: str):

    norm_query = norm(query)
    expansions = [query] 

    # Buscar categorías o alias en el 'query' y agregarlos a expansions
    for category, aliases in get_category_aliases().items():
        for alias in aliases:
            if norm(alias) in norm_query:
                expansions.append(category)
                expansions.extend([a for a in aliases if norm(a) != norm(alias)])
                break
    
    # Deduplicar expansiones
    seen = set()
    out = []

    for expansion in expansions:
        key = norm(expansion)
        if key not in seen:
            out.append(expansion)
            seen.add(key)

    return out

# Retorna el primer organismo o alias que aparece en la pregunta
def category_from_query(question: str) -> str | None:
    norm_question = norm(question)

    for category, aliases in get_category_aliases().items():

        if category in norm_question:
            return category
        
        for alias in aliases:
            if norm(alias) in norm_question:
                return category
            
    return None

# Retorna 'True' si hay al menos un organismo o alias en la pregunta
def query_mentions_specific_org(query: str) -> bool:
    q = norm(query)

    for catn, aliases in get_category_aliases().items():

        if catn in q:
            return True
        
        for alias in aliases:
            if norm(alias) in q:
                return True
            
    return False

##---------------------------------------------------------------------------------------

# Trae la categoria en metadata de un documento
def get_category_from_doc(d):
    meta = getattr(d, "metadata", {}) or {}
    return meta.get("category_norm") or norm(meta.get("category") or meta.get("categoria") or "")

# Trae la categoria del primer documento del contexto
def get_top_category_norm(docs):
    category_counter = Counter(get_category_from_doc(d) for d in docs if d is not None)

    if not category_counter:
        return None, 0.0
    
    category, count = category_counter.most_common(1)[0]
    return category, count / max(1, len(docs))

# --------------------------------------------------------------------------------------
# RETRIEVAL HÍBRIDO (BM25 + FAISS) CON RESTRICCIÓN/BOOST POR CATEGORÍA
# --------------------------------------------------------------------------------------

# Devuelve los documentos ordenados en base a puntaje (apariciones) usando RFF
def documents_rrf_fuse(result_lists, C=60, final_k=10):
    scores = defaultdict(float)
    documents = {}

    for results in result_lists:
        for rank, (doc_id, score, doc) in enumerate(results, start=1):
            scores[doc_id] += 1.0 / (C + rank)
            documents[doc_id] = doc

    # Ordenado de documentos por score (Mas puntaje primero)
    scored_items = list(scores.items())               
    scored_items.sort(key=lambda x: x[1], reverse=True)

    # Truncado a 'final_k' documentos
    topk_scores = scored_items[:final_k]                    
    result_docs = [documents[doc_id] for doc_id, score in topk_scores]

    return result_docs

# Retorna los documentos relevantes en base a una query (question)
def hybrid_retrieve(
    query: str,
    *,
    bm25,
    idx2doc,
    global_faiss=None,
    indices_por_categoria=None,
    topk_lex=80,
    topk_vec=80,
    final_k=12,
    restrict_category_norm: str | None = None,
    boost_category_norm: str | None = None,
    boost_factor: float = 1.5,
    return_debug = False,
):
    # Expande la query con aliases y categorias que aparecen en la pregunta
    queries = expand_query(query)

    #-------------------------------------------------------------------------------
    # ANALISIS LEXICO
    #-------------------------------------------------------------------------------
    
    lex_candidates = []

    # Junta todos los documentos candidatos tomando las expansiones del query
    for query in queries:
        q_tokens = tokenize(query)
        lex_scores = bm25.get_scores(q_tokens)
        top_lex_index = lex_scores.argsort()[::-1][:topk_lex].tolist()
        lex_candidates.extend([(index, float(lex_scores[index]), idx2doc[index]) for index in top_lex_index])

    # Dedupe por chunk_id, guardando el mejor score
    lex_dedup = {}

    for index, score, doc in lex_candidates:
        cid = doc.metadata.get("chunk_id", f"bm25_{index}")

        if cid not in lex_dedup or score > lex_dedup[cid][0]:
            lex_dedup[cid] = (score, doc)

    # Armado de lista final de resultados lexicos
    lex_final = [(cid, score, doc) for cid, (score, doc) in lex_dedup.items()]
    lex_final.sort(key=lambda t: t[1], reverse=True)
    lex_final = lex_final[:topk_lex]

    #-------------------------------------------------------------------------------
    # ANALISIS SEMANTICO
    #-------------------------------------------------------------------------------

    vec_candidates = []

    # Junta todos los documentos candidatos tomando las expansiones del query
    if global_faiss is not None:
        per_q = max(5, topk_vec // max(1, len(queries)))
        for q in queries:
            pairs = global_faiss.similarity_search_with_score(q, k=per_q)
            for doc, dist in pairs:
                sim = 1.0 / (1.0 + float(dist))
                vec_candidates.append((doc.metadata.get("chunk_id", id(doc)), sim, doc))

    elif indices_por_categoria:
        per_index = max(3, topk_vec // max(1, len(indices_por_categoria)))
        for q in queries:
            for _, vstore in indices_por_categoria.items():
                try:
                    pairs = vstore.similarity_search_with_score(q, k=per_index)
                    for doc, dist in pairs:
                        sim = 1.0 / (1.0 + float(dist))
                        vec_candidates.append((doc.metadata.get("chunk_id", id(doc)), sim, doc))
                except Exception:
                    pass

    # Dedupe por chunk_id, guardando el mejor score
    vec_dedup = {}
    for cid, score, doc in vec_candidates:

        if cid not in vec_dedup or score > vec_dedup[cid][0]:
            vec_dedup[cid] = (score, doc)

    # Armado de lista final de resultados semanticos
    vec_final = [(cid, score, doc) for cid, (score, doc) in vec_dedup.items()]
    vec_final.sort(key=lambda t: t[1], reverse=True)
    vec_final = vec_final[:topk_vec]

    #-------------------------------------------------------------------------------
    # RESTRICCIONES/BOOSTS POR CATEGORÍA
    #-------------------------------------------------------------------------------

    # Si la query menciona un organismo específico, filtramos documentos de categorías globales
    if query_mentions_specific_org(query):

        def filter_global_docs(items):
            out = []
            for cid, score, doc in items:
                category = (doc.metadata or {}).get("category_norm", "")
                if category not in get_global_categories():
                    out.append((cid, score, doc))
            return out
        
        lex_final = filter_global_docs(lex_final)
        vec_final = filter_global_docs(vec_final)

    # Filtra documentos de una categoría específica (Si se especifica)
    if restrict_category_norm:
        lex_final = [(cid, score, doc) for (cid, score, doc) in lex_final if get_category_from_doc(doc) == restrict_category_norm]
        vec_final = [(cid, score, doc) for (cid, score, doc) in vec_final if get_category_from_doc(doc) == restrict_category_norm]

    # Boostea documentos de una categoría específica (Si se especifica)
    elif boost_category_norm:

        def boost_items(items):
            out = []
            for cid, score, doc in items:
                if get_category_from_doc(doc) == boost_category_norm:
                    score *= boost_factor
                out.append((cid, score, doc))
                
            return out
        
        lex_final = boost_items(lex_final)
        vec_final = boost_items(vec_final)

    #-------------------------------------------------------------------------------
    # FUSION DE DOCUMENTOS CON RFF
    #-------------------------------------------------------------------------------

    # Asegurar que estén ordenados DESC para computar ranks correctos
    lex_sorted = sorted(lex_final, key=lambda t: t[1], reverse=True)
    vec_sorted = sorted(vec_final, key=lambda t: t[1], reverse=True)

    fused_documents = documents_rrf_fuse([lex_sorted, vec_sorted], C=60, final_k=final_k)

    if return_debug:
        details, cat_weights = compute_rrf_details(lex_sorted, vec_sorted, C=60.0)
        debug = {"lex": lex_sorted, "vec": vec_sorted, "details": details, "cat_weights": cat_weights}
        return fused_documents, debug

    return fused_documents

# Arma detalles de la fusion RRF por chunk y pesos por categoría
def compute_rrf_details(lex_sorted, vec_sorted, C=60.0):

    # Indexar ranks y scores crudos por lista
    lex_rank = {cid: r+1 for r, (cid, _, _) in enumerate(lex_sorted)}
    vec_rank = {cid: r+1 for r, (cid, _, _) in enumerate(vec_sorted)}
    lex_score = {cid: float(score) for cid, score, _ in lex_sorted}
    vec_score = {cid: float(score) for cid, score, _ in vec_sorted}

    # RRF por chunk
    rrf_score = defaultdict(float)
    docs_by_cid = {}
    for cid, _, d in lex_sorted:
        rrf_score[cid] += 1.0 / (C + lex_rank[cid])
        docs_by_cid[cid] = d
    for cid, _, d in vec_sorted:
        r = vec_rank[cid]
        rrf_score[cid] += 1.0 / (C + r)
        docs_by_cid[cid] = d

    # Armar detalles y pesos por categoría
    details = []
    cat_weights = defaultdict(float)
    for cid, sc in rrf_score.items():
        d = docs_by_cid[cid]
        meta = d.metadata or {}
        catn = meta.get("category_norm") or norm(meta.get("category") or meta.get("categoria") or "")
        details.append({
            "chunk_id": cid,
            "catn": catn or "(sin categoria)",
            "lex_rank": lex_rank.get(cid),
            "vec_rank": vec_rank.get(cid),
            "lex_score": lex_score.get(cid),
            "vec_score": vec_score.get(cid),
            "rrf_score": sc,
            "doc": d,
        })
        cat_weights[catn] += sc

    # Ordenar por score RRF desc
    details.sort(key=lambda x: x["rrf_score"], reverse=True)

    # Ordenar pesos por score
    cat_weights = dict(sorted(cat_weights.items(), key=lambda kv: kv[1], reverse=True))

    return details, cat_weights

# --------------------------------------------------------------------------------------
# RETRIEVAL CON SOFT ROUTING POR CATEGORÍA
# --------------------------------------------------------------------------------------

# Retorna los documentos del contexto en base a la pregunta
def get_context_docs_with_soft_routing(
    question,
    *,
    bm25,
    idx2doc,
    global_faiss=None,
    indices_por_categoria=None,
    topk_lex=80,
    topk_vec=80,
    final_k=12,
    print_debug=False,
    return_debug=False,
):
    # Pasada ancha (más docs) para estimar distribución de categorías
    pre, dbg_post = hybrid_retrieve(
        question,
        bm25=bm25,
        idx2doc=idx2doc,
        global_faiss=global_faiss,
        indices_por_categoria=indices_por_categoria,
        topk_lex=topk_lex,
        topk_vec=topk_vec,
        final_k=max(25, final_k),
        return_debug=True
    )

    if print_debug:
        print_cat_weights(dbg_post["cat_weights"], title="PESOS PRE")
        print_rrf_top(dbg_post["details"], title="TOP PRE")

    ##-----------------------------------------------------------------------

    # Trunca los documentos adjuntados si uno de los organismos tiene mucho mejor ranking que el resto
    catn, p = get_top_category_norm(pre)

    SOFT_ROUTE_THRESHOLD = 0.55

    def _maybe_debug(docs, dbg):
        if return_debug:
            return docs, dbg
        return docs

    if catn and p >= SOFT_ROUTE_THRESHOLD:
        print(f"→ Soft routing activado: {catn} con {p:.2%}")
        focused, dbg_post = hybrid_retrieve(
            question,
            bm25=bm25, idx2doc=idx2doc,
            global_faiss=global_faiss,
            indices_por_categoria=indices_por_categoria,
            topk_lex=topk_lex, topk_vec=topk_vec,
            final_k=final_k,
            restrict_category_norm=catn,
            return_debug=True,
        )
        
        if print_debug:
            print_cat_weights(dbg_post["cat_weights"], title="PESOS POST (restrict)")
            print_rrf_top(dbg_post["details"], title="TOP POST (restrict)")

        return _maybe_debug(focused, dbg_post)

    ##------------------------------------------------------------------------------------

    # Le da prioridad a los documentos de una categoria si esta es mencionada en la pregunta
    alias_catn = category_from_query(question)

    if alias_catn:
        print(f"→ Boost por alias en query: {alias_catn}")
        boosted, dbg_boost = hybrid_retrieve(
            question,
            bm25=bm25, idx2doc=idx2doc,
            global_faiss=global_faiss,
            indices_por_categoria=indices_por_categoria,
            topk_lex=topk_lex, topk_vec=topk_vec,
            final_k=final_k,
            boost_category_norm=alias_catn,
            boost_factor=1.35,
            return_debug=True,         
        )

        if print_debug:
            print_cat_weights(dbg_boost["cat_weights"], title="PESOS POST (boost alias)")
            print_rrf_top(dbg_boost["details"], title="TOP POST (boost alias)")

        return _maybe_debug(boosted, dbg_boost)

    ##-----------------------------------------------------------------
    
    # En el caso de que ningun alias se encuentre o ninguna categoria domine
    if print_debug:
        print("→ Soft routing NO activado; ninguna categoría domina.")

    trimmed = pre[:final_k]
    # Recortar details al mismo top-k final.
    if return_debug and isinstance(dbg_post, dict) and dbg_post.get("details"):
        keep = {getattr(d, "metadata", {}).get("chunk_id") for d in trimmed}
        keep |= {
            (getattr(d, "metadata", {}) or {}).get("id")
            for d in trimmed
        }
        # Preferir ids reales de Document.metadata.chunk_id
        keep_ids = set()
        for d in trimmed:
            meta = getattr(d, "metadata", None) or {}
            cid = meta.get("chunk_id") or meta.get("id")
            if cid is not None:
                keep_ids.add(cid)
        if keep_ids:
            dbg_post = dict(dbg_post)
            dbg_post["details"] = [
                row for row in dbg_post["details"] if row.get("chunk_id") in keep_ids
            ]
    return _maybe_debug(trimmed, dbg_post)

#--------------------------------------------------------------------------------------
# DEBUG PRINTS
#--------------------------------------------------------------------------------------

# Imprime en consola la distribucion de pesos 
def print_cat_weights(cat_weights: dict, title="PESOS POR CATEGORÍA (RRF)"):
    total = sum(cat_weights.values()) or 1.0
    print(f"\n--- {title} ---")
    for catn, sc in cat_weights.items():
        print(f"{catn}: {sc:.4f} ({sc/total:.2%})")
    print("---\n")

# Imprime en consola el ranking de los documentos traidos
def print_rrf_top(details, title="TOP RRF (por chunk)", limit=10, show_chars=120):
    print(f"\n--- {title} ---")
    for i, row in enumerate(details[:limit], 1):
        d = row["doc"]
        meta = d.metadata or {}
        cat = meta.get("category") or meta.get("categoria") or row["catn"]
        print(f"[{i:02d}] cid={row['chunk_id']}  cat={cat}  RRF={row['rrf_score']:.4f}  "
              f"lex#{row['lex_rank'] or '-'}  vec#{row['vec_rank'] or '-'}")
        txt = (d.page_content or "").replace("\n"," ")
        print("     ", (txt[:show_chars] + "...") if len(txt) > show_chars else txt)
    print("---\n")
