import os
import re
import unicodedata
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor

from App.services.alias import get_category_aliases, get_global_categories
from App.utils.faiss_utils import *


def _env_flag(name: str, default: bool = True) -> bool:
    raw = (os.environ.get(name) or "").strip().lower()
    if not raw:
        return default
    return raw not in {"0", "false", "no", "off"}


def _env_int(name: str, default: int, *, lo: int = 1, hi: int = 200) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        return default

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

    # Boost léxico por intent (mejora recall BM25 hacia pasajes útiles).
    if any(
        k in norm_query
        for k in ("arancel", "costo", "precio", "cuanto", "tarifa", "gratis", "abonar")
    ):
        expansions.extend(["arancel", "costo", "precio", "gratis"])
    if any(
        k in norm_query
        for k in ("horario", "atiende", "abre", "cierra", "lunes", "viernes")
    ):
        expansions.extend(["horario", "lunes a viernes", "atencion"])
    if any(k in norm_query for k in ("telefono", "contacto", "whatsapp", "email", "llamar")):
        expansions.extend(["telefono", "contacto", "0800"])
    if any(k in norm_query for k in ("pago", "boleta", "pagar", "transferencia")):
        expansions.extend(["pago", "boleta", "debito"])
    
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
    # Expande la query; tope de expansiones para no multiplicar BM25.
    queries = expand_query(query)
    max_exp = _env_int("TESIS_S4_MAX_QUERY_EXPANSIONS", 2, lo=1, hi=8)
    if len(queries) > max_exp:
        # Conserva la original + primeras expansiones de alias.
        queries = [queries[0]] + [q for q in queries[1:] if q != queries[0]][: max_exp - 1]

    # Semántica: por defecto solo la query original (expansiones son léxicas).
    vec_all = _env_flag("TESIS_S4_VEC_ALL_QUERIES", default=False)
    vec_queries = queries if vec_all else queries[:1]

    def _run_lex() -> list:
        lex_candidates = []
        for q in queries:
            q_tokens = tokenize(q)
            lex_scores = bm25.get_scores(q_tokens)
            top_lex_index = lex_scores.argsort()[::-1][:topk_lex].tolist()
            lex_candidates.extend(
                [
                    (index, float(lex_scores[index]), idx2doc[index])
                    for index in top_lex_index
                ]
            )
        lex_dedup = {}
        for index, score, doc in lex_candidates:
            cid = doc.metadata.get("chunk_id", f"bm25_{index}")
            if cid not in lex_dedup or score > lex_dedup[cid][0]:
                lex_dedup[cid] = (score, doc)
        lex_final = [(cid, score, doc) for cid, (score, doc) in lex_dedup.items()]
        lex_final.sort(key=lambda t: t[1], reverse=True)
        return lex_final[:topk_lex]

    def _run_vec() -> list:
        vec_candidates = []
        if global_faiss is not None:
            per_q = max(5, topk_vec // max(1, len(vec_queries)))
            for q in vec_queries:
                pairs = global_faiss.similarity_search_with_score(q, k=per_q)
                for doc, dist in pairs:
                    sim = 1.0 / (1.0 + float(dist))
                    vec_candidates.append(
                        (doc.metadata.get("chunk_id", id(doc)), sim, doc)
                    )
        elif indices_por_categoria:
            per_index = max(3, topk_vec // max(1, len(indices_por_categoria)))
            for q in vec_queries:
                for _, vstore in indices_por_categoria.items():
                    try:
                        pairs = vstore.similarity_search_with_score(q, k=per_index)
                        for doc, dist in pairs:
                            sim = 1.0 / (1.0 + float(dist))
                            vec_candidates.append(
                                (doc.metadata.get("chunk_id", id(doc)), sim, doc)
                            )
                    except Exception:
                        pass
        vec_dedup = {}
        for cid, score, doc in vec_candidates:
            if cid not in vec_dedup or score > vec_dedup[cid][0]:
                vec_dedup[cid] = (score, doc)
        vec_final = [(cid, score, doc) for cid, (score, doc) in vec_dedup.items()]
        vec_final.sort(key=lambda t: t[1], reverse=True)
        return vec_final[:topk_vec]

    # BM25 ∥ FAISS: aprovecha holgura de CPU (numpy/torch liberan GIL).
    parallel = _env_flag("TESIS_S4_PARALLEL_LEX_VEC", default=True)
    if parallel:
        try:
            from prototipo.runtime_parallel import s4_executor

            pool = s4_executor()
            fut_lex = pool.submit(_run_lex)
            fut_vec = pool.submit(_run_vec)
            lex_final = fut_lex.result()
            vec_final = fut_vec.result()
        except Exception:
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_lex = pool.submit(_run_lex)
                fut_vec = pool.submit(_run_vec)
                lex_final = fut_lex.result()
                vec_final = fut_vec.result()
    else:
        lex_final = _run_lex()
        vec_final = _run_vec()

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

def _trim_debug_to_docs(dbg_post: dict, docs: list) -> dict:
    """Recorta details RRF al mismo top-k de documentos finales."""
    if not isinstance(dbg_post, dict) or not dbg_post.get("details"):
        return dbg_post
    keep_ids = set()
    for d in docs:
        meta = getattr(d, "metadata", None) or {}
        cid = meta.get("chunk_id") or meta.get("id")
        if cid is not None:
            keep_ids.add(cid)
    if not keep_ids:
        return dbg_post
    out = dict(dbg_post)
    out["details"] = [
        row for row in dbg_post["details"] if row.get("chunk_id") in keep_ids
    ]
    return out


def _docs_from_details(details: list, *, final_k: int) -> list:
    docs = []
    seen = set()
    for row in details:
        doc = row.get("doc")
        if doc is None:
            continue
        cid = row.get("chunk_id") or id(doc)
        if cid in seen:
            continue
        seen.add(cid)
        docs.append(doc)
        if len(docs) >= final_k:
            break
    return docs


def _fast_restrict_from_pre(pre, dbg_post, *, catn: str, final_k: int, hard: bool = False):
    """Filtra la pasada PRE por categoría (evita 2º hybrid_retrieve).

    hard=True: nunca rellena con docs de otras categorías (soft-route duro).
    """
    details = list((dbg_post or {}).get("details") or [])
    focused_details = [
        row for row in details if (row.get("catn") or "") == catn
    ]
    # Fallback: metadata del doc si catn del detail no matchea.
    if len(focused_details) < max(2, final_k // 2):
        focused_details = [
            row
            for row in details
            if get_category_from_doc(row.get("doc")) == catn
        ]
    min_keep = 1 if hard else max(2, final_k // 2)
    if len(focused_details) < min_keep:
        # Muy pocos hits en el pre → segunda pasada real / boost.
        return None, None
    docs = _docs_from_details(focused_details, final_k=final_k)
    if not hard and len(docs) < max(2, final_k // 2):
        # Soft legacy: completar con pre mixto para no devolver contexto vacío.
        for doc in pre:
            if doc in docs:
                continue
            docs.append(doc)
            if len(docs) >= final_k:
                break
    if hard and not docs:
        return None, None
    dbg = dict(dbg_post or {})
    dbg["details"] = focused_details[: max(final_k * 2, len(focused_details))]
    dbg["fast_soft_route"] = "hard" if hard else "restrict"
    dbg["soft_route_mode"] = "hard" if hard else "restrict"
    dbg["fast_soft_category"] = catn
    return docs[:final_k], _trim_debug_to_docs(dbg, docs[:final_k])


def _fast_boost_from_pre(pre, dbg_post, *, catn: str, final_k: int, boost_factor: float = 1.35):
    """Reordena PRE con boost de categoría (evita 2º hybrid_retrieve)."""
    details = list((dbg_post or {}).get("details") or [])
    if not details:
        return (pre[:final_k], dbg_post)
    boosted = []
    for row in details:
        row2 = dict(row)
        cat = row2.get("catn") or get_category_from_doc(row2.get("doc"))
        score = float(row2.get("rrf_score") or 0.0)
        if cat == catn:
            score *= float(boost_factor)
        row2["rrf_score"] = score
        row2["catn"] = cat
        boosted.append(row2)
    boosted.sort(key=lambda r: float(r.get("rrf_score") or 0.0), reverse=True)
    docs = _docs_from_details(boosted, final_k=final_k)
    dbg = dict(dbg_post or {})
    dbg["details"] = boosted
    dbg["fast_soft_route"] = "boost"
    dbg["fast_soft_category"] = catn
    return docs, _trim_debug_to_docs(dbg, docs)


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
    hard = _env_flag("TESIS_S4_HARD_SOFT_ROUTE", default=True)
    focused_k = _env_int("TESIS_S4_FINAL_K_FOCUSED", 4, lo=1, hi=12)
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
    fast = _env_flag("TESIS_S4_FAST_SOFT_ROUTE", default=True)
    alias_catn = category_from_query(question)
    # Soft-route duro: categoría dominante o alias claro → tope focalizado.
    route_cat = catn if (catn and p >= SOFT_ROUTE_THRESHOLD) else None
    if hard and alias_catn and (route_cat is None or route_cat == alias_catn):
        route_cat = alias_catn
    effective_k = focused_k if (hard and route_cat) else final_k

    def _maybe_debug(docs, dbg):
        if return_debug:
            return docs, dbg
        return docs

    if route_cat and (p >= SOFT_ROUTE_THRESHOLD or (hard and alias_catn == route_cat)):
        print(
            f"→ Soft routing {'duro' if hard else 'activado'}: {route_cat} "
            f"p={p:.2%} k={effective_k}"
        )
        if fast:
            focused, dbg_fast = _fast_restrict_from_pre(
                pre,
                dbg_post,
                catn=route_cat,
                final_k=effective_k,
                hard=hard,
            )
            if focused is not None:
                if print_debug:
                    print_cat_weights(
                        (dbg_fast or {}).get("cat_weights") or {},
                        title="PESOS POST (restrict-fast)",
                    )
                    print_rrf_top(
                        (dbg_fast or {}).get("details") or [],
                        title="TOP POST (restrict-fast)",
                    )
                return _maybe_debug(focused, dbg_fast)
        focused, dbg_post = hybrid_retrieve(
            question,
            bm25=bm25, idx2doc=idx2doc,
            global_faiss=global_faiss,
            indices_por_categoria=indices_por_categoria,
            topk_lex=topk_lex, topk_vec=topk_vec,
            final_k=effective_k,
            restrict_category_norm=route_cat,
            return_debug=True,
        )
        if isinstance(dbg_post, dict):
            dbg_post = dict(dbg_post)
            dbg_post["soft_route_mode"] = "hard" if hard else "restrict"
            dbg_post["fast_soft_category"] = route_cat

        if print_debug:
            print_cat_weights(dbg_post["cat_weights"], title="PESOS POST (restrict)")
            print_rrf_top(dbg_post["details"], title="TOP POST (restrict)")

        return _maybe_debug(focused, dbg_post)

    ##------------------------------------------------------------------------------------

    # Le da prioridad a los documentos de una categoria si esta es mencionada en la pregunta
    if alias_catn:
        print(f"→ Boost por alias en query: {alias_catn}")
        boost_k = focused_k if hard else final_k
        if hard and fast:
            # Alias claro en modo duro: intentar restrict puro antes del boost mixto.
            focused, dbg_hard = _fast_restrict_from_pre(
                pre, dbg_post, catn=alias_catn, final_k=boost_k, hard=True
            )
            if focused is not None:
                return _maybe_debug(focused, dbg_hard)
        if fast:
            boosted, dbg_boost = _fast_boost_from_pre(
                pre, dbg_post, catn=alias_catn, final_k=boost_k, boost_factor=1.35
            )
            if isinstance(dbg_boost, dict):
                dbg_boost = dict(dbg_boost)
                dbg_boost["soft_route_mode"] = "boost"
            if print_debug:
                print_cat_weights(
                    (dbg_boost or {}).get("cat_weights") or {},
                    title="PESOS POST (boost-fast)",
                )
                print_rrf_top(
                    (dbg_boost or {}).get("details") or [],
                    title="TOP POST (boost-fast)",
                )
            return _maybe_debug(boosted, dbg_boost)
        boosted, dbg_boost = hybrid_retrieve(
            question,
            bm25=bm25, idx2doc=idx2doc,
            global_faiss=global_faiss,
            indices_por_categoria=indices_por_categoria,
            topk_lex=topk_lex, topk_vec=topk_vec,
            final_k=boost_k,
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
    dbg_post = _trim_debug_to_docs(dbg_post, trimmed)
    if isinstance(dbg_post, dict):
        dbg_post = dict(dbg_post)
        dbg_post["soft_route_mode"] = "none"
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
