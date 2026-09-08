# -*- coding: utf-8 -*-
"""Genera Version-10/15/20 a partir de Original — v2 (compilable Overleaf)."""
from __future__ import annotations
import re
from pathlib import Path

ROOT = Path(r"d:\Tesis\Bibliografia\Anteproyecto")
VER = ROOT / "Versiones"
ORIG = VER / "Original"
BIB_POOL = [
    ROOT / "referencias_adicionales.bib",
    ROOT / "referencias_similares.bib",
]

KEYS_10 = [
    "asai2024selfrag",
    "wang2022e5",
    "saadfalcon2024ares",
    "zhang2020bertscore",
    "li2023selective",
    "jiang2024longllmlingua",
    "ram2023incontext",
    "lewis2020bart",
    "xu2024retrievalmeets",
    "kudo2018sentencepiece",
]
KEYS_15 = KEYS_10 + [
    "jeong2024adaptive",
    "sarthi2024raptor",
    "guu2020realm",
    "pan2024llmlingua2",
    "nogueira2019passage",
]
KEYS_20 = KEYS_15 + [
    "gunther2024late",
    "ge2024icae",
    "ru2024ragchecker",
    "malkov2018efficient",
    "shi2024replug",
]

META = {
    "asai2024selfrag": ("Self-RAG", "recuperación adaptativa y crítica de evidencia", "Problemática / Estrategias"),
    "wang2022e5": ("E5 embeddings", "embeddings densos para retrieval/pruning", "Herramientas / Poda"),
    "saadfalcon2024ares": ("ARES", "evaluación automatizada complementaria a RAGAS", "RAGAS / Metodología"),
    "zhang2020bertscore": ("BERTScore", "métrica semántica de calidad de generación", "Evaluación cuantitativa"),
    "li2023selective": ("Selective Context", "poda/compresión por autoinformación", "Semantic Pruning"),
    "jiang2024longllmlingua": ("LongLLMLingua", "compresión de prompts en contextos largos", "Problemática / Compresión"),
    "ram2023incontext": ("In-Context RALM", "RAG in-context compatible con APIs", "RAG / Frameworks"),
    "lewis2020bart": ("BART", "base seq2seq para summarization", "Summarization"),
    "xu2024retrievalmeets": ("Retrieval meets Long Context", "retrieval vs/junto a ventanas largas", "LongRAG"),
    "kudo2018sentencepiece": ("SentencePiece", "tokenización subword (BPE/unigram)", "Token / DataSet"),
    "jeong2024adaptive": ("Adaptive-RAG", "enrutamiento según complejidad de consulta", "Estrategias / Metodología"),
    "sarthi2024raptor": ("RAPTOR", "indexación/resumen jerárquico + retrieval", "Chunking / Summarization"),
    "guu2020realm": ("REALM", "precursor histórico retrieval-augmented LM", "RAG fundamentos"),
    "pan2024llmlingua2": ("LLMLingua-2", "compresión extractiva task-agnostic", "Compresión"),
    "nogueira2019passage": ("Passage Re-ranking BERT", "re-ranking cross-encoder de pasajes", "XRAG / re-ranking"),
    "gunther2024late": ("Late Chunking", "embeddings de chunk con contexto documental", "Chunking"),
    "ge2024icae": ("ICAE", "compresión de contexto a memory slots", "xRAG / compresión"),
    "ru2024ragchecker": ("RAGChecker", "evaluación diagnóstica fine-grained de RAG", "Evaluación"),
    "malkov2018efficient": ("HNSW", "búsqueda ANN por grafos (índices vectoriales)", "FAISS"),
    "shi2024replug": ("REPLUG", "RAG sobre LLM caja negra vía API", "Frameworks / APIs"),
}


def extract_entries(keys: list[str]) -> str:
    pool = "\n".join(p.read_text(encoding="utf-8") for p in BIB_POOL)
    chunks = []
    for key in keys:
        m = re.search(rf"(^@\w+\{{{re.escape(key)},.*?^\}})", pool, flags=re.M | re.S)
        if not m:
            raise SystemExit(f"Missing bib entry: {key}")
        chunks.append(m.group(1).rstrip() + "\n")
    return "\n".join(chunks)


def N(s: str) -> str:
    """Texto + citas nuevas envueltos en \\nuevo (se colorean enteros en el PDF)."""
    return r"\nuevo{" + s.strip() + "}"


def apply_preamble_fixes(tex: str) -> str:
    """Preamble: babel sin shorthands + resaltado AZUL de todo el bloque nuevo (texto y citas)."""
    tex = tex.replace(
        r"\usepackage[spanish,es-tabla]{babel}",
        r"\usepackage[spanish,es-tabla,es-noshorthands]{babel}" + "\n"
        + r"\usepackage{csquotes}",
        1,
    )
    tex = tex.replace(r"\usepackage{hyperref}" + "\n", "", 1)
    bib_end = r"\addbibresource{bibliografia.bib}"
    if bib_end not in tex:
        raise SystemExit("addbibresource missing")
    macros = (
        bib_end
        + "\n\n"
        # hidelinks: las citas heredan el color del texto (necesario para que lo NUEVO se vea azul)
        + r"\usepackage[hidelinks]{hyperref}" + "\n\n"
        + "% ============================================================\n"
        + "% RESALTADO DE CAMBIOS vs ORIGINAL\n"
        + "% - Negro = texto del Original (sin cambios)\n"
        + "% - Azul  = texto NUEVO + citas NUEVAS (macro nuevo)\n"
        + "% ============================================================\n"
        + r"\definecolor{TextoNuevo}{RGB}{0,90,180}" + "\n"
        + r"\newcommand{\nuevo}[1]{{\color{TextoNuevo}#1}}" + "\n"
    )
    tex = tex.replace(bib_end, macros, 1)

    # Limpiar definiciones viejas si quedaran
    tex = re.sub(
        r"% --- Resaltado.*?\\newcommand\{\\nuevo\}\[1\].*?\n",
        "",
        tex,
        count=1,
        flags=re.S,
    )
    tex = re.sub(
        r"% Resaltado: solo marcador.*?\\newcommand\{\\nuevo\}\[1\].*?\n+",
        "",
        tex,
        count=1,
        flags=re.S,
    )

    old_img = r"\includegraphics[width=2.5in]{./media/image1.png}"
    new_img = (
        r"\IfFileExists{./media/image1.png}{%" + "\n"
        + r"    \includegraphics[width=2.5in]{./media/image1.png}%" + "\n"
        + r"}{%" + "\n"
        + r"    \fbox{\parbox{2.5in}{\centering\vspace{1.2cm}Logo no encontrado\\(media/image1.png)\vspace{1.2cm}}}%" + "\n"
        + r"}"
    )
    if old_img in tex:
        tex = tex.replace(old_img, new_img, 1)

    tex = tex.replace(
        r"\hypersetup{" + "\n"
        + r"    colorlinks=true," + "\n"
        + r"    linkcolor=black," + "\n"
        + r"    citecolor=black," + "\n"
        + r"    urlcolor=blue" + "\n}",
        r"\hypersetup{" + "\n"
        + r"    colorlinks=false," + "\n"
        + r"    plainpages=false," + "\n"
        + r"    pdfpagelabels=true" + "\n}",
        1,
    )
    # fallback if previous replace already mutated
    tex = tex.replace(
        r"urlcolor=blue," + "\n"
        + r"    plainpages=false," + "\n"
        + r"    pdfpagelabels=true" + "\n}",
        r"plainpages=false," + "\n"
        + r"    pdfpagelabels=true" + "\n}",
        1,
    )
    if "colorlinks=true" in tex and "citecolor=black" in tex:
        tex = tex.replace("colorlinks=true", "colorlinks=false", 1)
        tex = re.sub(r"\s*linkcolor=black,\n", "\n", tex, count=1)
        tex = re.sub(r"\s*citecolor=black,\n", "\n", tex, count=1)
        tex = re.sub(r"\s*urlcolor=blue,?\n", "\n", tex, count=1)
    tex = tex.replace(
        r"\begin{titlepage}",
        r"\hypersetup{pageanchor=false}" + "\n" + r"\begin{titlepage}",
        1,
    )
    tex = tex.replace(
        r"\end{titlepage}",
        r"\end{titlepage}" + "\n" + r"\hypersetup{pageanchor=true}",
        1,
    )
    tex = tex.replace(
        r"\tableofcontents" + "\n" + r"\newpage" + "\n\n" + r"\pagenumbering{arabic}",
        r"\tableofcontents" + "\n" + r"\clearpage" + "\n" + r"\pagenumbering{arabic}",
        1,
    )
    return tex


def insert_leyenda(tex: str, n: int) -> str:
    """Caja de leyenda visible en el PDF (después de ficha técnica / al inicio del contenido)."""
    leyenda = (
        "\n"
        r"\noindent\fcolorbox{TextoNuevo}{blue!6!white}{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{%" + "\n"
        + r"\textbf{\color{TextoNuevo} Leyenda de esta versión (+" + str(n) + r" fuentes nuevas)}\\" + "\n"
        + r"Texto en negro = contenido del \textbf{Original} (sin cambios).\\" + "\n"
        + r"\textcolor{TextoNuevo}{Texto en azul = contenido agregado: frases nuevas y citas nuevas.}\\" + "\n"
        + r"En el archivo \texttt{bibliografia.bib}, las entradas nuevas están bajo el comentario "
        r"\texttt{\% FUENTES NUEVAS} (marcadas \texttt{\% >>> ENTRADA NUEVA})." + "\n"
        + r"}}" + "\n"
        + r"\vspace{0.8em}" + "\n\n"
    )
    # Insertar justo después de la ficha técnica (antes del planteamiento)
    marker = r"\section{Planteamiento General de la Propuesta}"
    if marker not in tex:
        raise SystemExit("planteamiento section missing for leyenda")
    return tex.replace(marker, leyenda + marker, 1)


def write_solo_cambios(folder: Path, tex: str, keys: list[str], n: int) -> None:
    """Archivo aparte: solo los bloques nuevos extraídos."""

    def extract_nuevo_args(s: str) -> list[str]:
        out = []
        i = 0
        token = r"\nuevo{"
        while True:
            j = s.find(token, i)
            if j < 0:
                break
            k = j + len(token)
            depth = 1
            while k < len(s) and depth:
                if s[k] == "{":
                    depth += 1
                elif s[k] == "}":
                    depth -= 1
                k += 1
            out.append(s[j + len(token) : k - 1])
            i = k
        return out

    blocks = extract_nuevo_args(tex)
    lines = [
        f"# Solo cambios — Version-{n}-nuevasFuentes",
        "",
        "Este archivo lista **únicamente** lo agregado respecto del Original.",
        "En el PDF (`main.tex`) eso aparece en **azul** (texto + citas).",
        "",
        f"## Fuentes nuevas en bibliografia.bib ({len(keys)})",
        "",
    ]
    for k in keys:
        short, rol, sec = META[k]
        lines.append(f"- `{k}` — {short} — {rol} → _{sec}_")
    lines += ["", f"## Bloques de texto nuevos en main.tex ({len(blocks)})", ""]
    for i, b in enumerate(blocks, 1):
        plain = b
        plain = re.sub(r"\\parencite\{([^}]+)\}", r"[cita: \1]", plain)
        plain = re.sub(r"\\textit\{([^}]*)\}", r"*\1*", plain)
        plain = re.sub(r"\\textbf\{([^}]*)\}", r"**\1**", plain)
        plain = re.sub(r"\\emph\{([^}]*)\}", r"*\1*", plain)
        plain = plain.replace("~", " ").replace(r"\,", " ").replace(r"\ ", " ")
        lines += [f"### Cambio {i}", "", plain.strip(), "", "---", ""]

    tex_bits = [
        r"% Fragmentos NUEVOS extraídos (referencia; no compilar solo)",
        f"% Version-{n}-nuevasFuentes",
        r"% En main.tex estos bloques van en \nuevo{...} = AZUL en el PDF",
        "",
    ]
    for i, b in enumerate(blocks, 1):
        tex_bits += [f"% --- Cambio {i} ---", r"\nuevo{" + b + "}", ""]

    (folder / "SOLO_CAMBIOS.md").write_text("\n".join(lines), encoding="utf-8")
    (folder / "SOLO_CAMBIOS.tex").write_text("\n".join(tex_bits), encoding="utf-8")


def patch_v10(tex: str) -> str:
    tex = apply_preamble_fixes(tex)

    # --- Problemática ---
    old = (
        r"Actualmente existen diversas estrategias teóricas para la optimización y compresión del contexto "
        r"(como \textit{Summarization}, \textit{Semantic Pruning} o \textit{xRAG}) "
        r"\parencite{jiang2023llmlingua,xu2024recomp,cheng2024xrag}, y han surgido múltiples bibliotecas y "
        r"\textit{frameworks} automatizados relacionados al estado del arte (como \textit{LangChain} "
        r"\parencite{chase2022langchain}, \textit{AutoRAG} o \textit{LlamaIndex}) que facilitan la implementación "
        r"algorítmica de estos métodos."
    )
    new = (
        old
        + " "
        + N(
            r"En este marco se incorporan enfoques de recuperación adaptativa y autoevaluación del tipo "
            r"Self-RAG \parencite{asai2024selfrag}, junto con variantes de compresión de prompts orientadas a "
            r"contextos largos, en particular LongLLMLingua \parencite{jiang2024longllmlingua}."
        )
    )
    if old not in tex:
        raise SystemExit("v10: problemática sentence not found")
    tex = tex.replace(old, new, 1)

    # DataSet BPE
    old = (
        r"Tomando algoritmos de tokenización estándar (Como \textit{Byte-Pair Encoding} (BPE) "
        r"\parencite{sennrich2016neural}), la base de conocimiento actual se traduce en un aproximado de 45.000 Tokens"
    )
    new = (
        old
        + ". "
        + N(
            r"En la práctica, esquemas equivalentes se materializan con herramientas como SentencePiece "
            r"\parencite{kudo2018sentencepiece}."
        )
    )
    tex = tex.replace(old, new, 1)

    # Token section
    old = (
        r"El token es la unidad de procesamiento fundamental utilizada por los LLMs. "
        r"El texto se convierte en tokens mediante algoritmos como \textit{Byte-Pair Encoding} (BPE) "
        r"\parencite{sennrich2016neural}."
    )
    new = (
        old
        + " "
        + N(
            r"En implementaciones modernas, tokenizadores como SentencePiece "
            r"\parencite{kudo2018sentencepiece} concretan ese tipo de segmentación subword."
        )
    )
    tex = tex.replace(old, new, 1)

    # RAG in-context
    old = (
        r"RAG es esencial para ChatBots que requieren fidelidad factual con respecto a una base de datos "
        r"específica, como el caso del ChatBot Ciudadano “ElMisio”."
    )
    new = (
        old
        + "\n\n"
        + N(
            r"Dado que el prototipo experimental consumirá LLMs vía API, el diseño se apoya en la formulación "
            r"de RAG \textit{in-context} \parencite{ram2023incontext}, que antepone evidencia recuperada al "
            r"prompt del modelo generador."
        )
    )
    tex = tex.replace(old, new, 1)

    # Summarization
    old = (
        r"Implica usar un modelo de resumen para condensar el texto recuperado antes de enviarlo al LLM principal. "
        r"Aunque reduce significativamente el número de tokens, introduce el riesgo de pérdida de detalle o "
        r"imprecisión fáctica \parencite{xu2024recomp}, lo que debe evaluarse rigurosamente en el contexto del "
        r"ChatBot Ciudadano."
    )
    new = (
        old
        + " "
        + N(
            r"Como base teórica de generación abstractiva seq2seq se toma la línea BART "
            r"\parencite{lewis2020bart}."
        )
    )
    tex = tex.replace(old, new, 1)

    # Semantic pruning
    old = (
        r"Técnica de extracción que evalúa la similitud semántica de cada oración o sub-unidad de los chunks "
        r"recuperados con la pregunta del usuario. Solo las unidades por encima de un umbral de relevancia son "
        r"conservadas. Mantiene la fidelidad del texto original pero su rendimiento depende del umbral de "
        r"relevancia y la capacidad del modelo de \textit{embedding} para capturar matices "
        r"\parencite{jiang2023llmlingua}."
    )
    new = (
        old
        + " "
        + N(
            r"En esta línea se incluye la poda y compresión por autoinformación (Selective Context) "
            r"\parencite{li2023selective}, y embeddings de recuperación de la familia E5 "
            r"\parencite{wang2022e5} como motor de similitud semántica."
        )
    )
    tex = tex.replace(old, new, 1)

    # LongRAG
    old = (
        r"Su eficiencia debe compararse con las técnicas de compresión explícita "
        r"(\textit{Summarization} y \textit{Pruning}) en términos de costo y tiempo "
        r"\parencite{jiang2024longrag}."
    )
    new = (
        old
        + " "
        + N(
            r"En la misma línea, \textit{Retrieval meets Long Context LLMs} "
            r"\parencite{xu2024retrievalmeets} aporta evidencia empírica sobre recuperación frente a "
            r"(o en combinación con) ventanas de contexto extendidas."
        )
    )
    tex = tex.replace(old, new, 1)

    # Subsection líneas adicionales
    old = r"\subsection{Frameworks de Optimización Automatizada para RAG}"
    new = (
        r"\subsubsection{Líneas adicionales de optimización}"
        "\n\n"
        + N(
            r"Además de las estrategias anteriores, el marco teórico incorpora: (i)~recuperación condicional "
            r"y crítica de evidencia (Self-RAG) \parencite{asai2024selfrag}; y (ii)~compresión de prompts "
            r"para escenarios de contexto largo (LongLLMLingua) \parencite{jiang2024longllmlingua}, "
            r"evaluables sobre el \textit{DataSet} de ``ElMisio'' en función de calidad y overhead."
        )
        + "\n\n"
        + old
    )
    tex = tex.replace(old, new, 1)

    # RAGAS
    old = (
        r"Para evaluar el desempeño de generación y recuperación del prototipo experimental, se implementarán "
        r"tres métricas fundamentales del framework RAGAS \parencite{es2024ragas}:"
    )
    new = (
        r"Para evaluar el desempeño de generación y recuperación del prototipo experimental, se implementarán "
        r"tres métricas fundamentales del framework RAGAS \parencite{es2024ragas}. "
        + N(
            r"Como complementos de auditoría se incorporan ARES \parencite{saadfalcon2024ares} para "
            r"evaluación automatizada de sistemas RAG y BERTScore \parencite{zhang2020bertscore} como "
            r"métrica semántica al comparar respuestas comprimidas versus baseline."
        )
        + r" Las métricas base de RAGAS son:"
    )
    tex = tex.replace(old, new, 1)

    # FAISS item
    old = (
        r"\item \textbf{FAISS} \parencite{johnson2019billion}: Para la indexación vectorial y recuperación "
        r"de Chunks de la base de conocimiento."
    )
    new = (
        old
        + " "
        + N(
            r"Como modelo de embedding se emplea la familia E5 \parencite{wang2022e5}."
        )
    )
    tex = tex.replace(old, new, 1)

    # ARES item
    old = (
        r"\item \textbf{RAGAS (\textit{Retrieval Augmented Generation Assessment})} \parencite{es2024ragas}: "
        r"\textit{Framework} de código abierto especializado en la evaluación cuantitativa y automatizada de "
        r"tuberías (\textit{pipelines}) RAG. Se utilizará como motor de métricas sin necesidad de referencias "
        r"humanas (\textit{reference-free evaluation}) para auditar la degradación semántica del ChatBot al "
        r"comprimir el contexto."
    )
    new = (
        old
        + "\n"
        + r"    \item "
        + N(
            r"\textbf{ARES / BERTScore}: ARES \parencite{saadfalcon2024ares} y BERTScore "
            r"\parencite{zhang2020bertscore} se utilizan como métricas complementarias a RAGAS "
            r"\parencite{es2024ragas} para reforzar la auditoría de calidad semántica."
        )
    )
    tex = tex.replace(old, new, 1)

    # Metodología cuantitativa
    old = (
        r"\item \textbf{Evaluación cuantitativa y recolección de métricas}: Se implementará el "
        r"\textit{framework} RAGAS (\textit{Retrieval Augmented Generation Assessment}) para medir con rigor "
        r"técnico la precisión de la recuperación, la fidelidad de la respuesta y la relevancia del contexto. "
        r"Adicionalmente, se calculará el \textit{overhead} temporal y el costo computacional/financiero "
        r"(consumo de tokens) de cada técnica."
    )
    new = (
        r"\item \textbf{Evaluación cuantitativa y recolección de métricas}: Se implementará el "
        r"\textit{framework} RAGAS (\textit{Retrieval Augmented Generation Assessment}) para medir con rigor "
        r"técnico la precisión de la recuperación, la fidelidad de la respuesta y la relevancia del contexto. "
        + N(
            r"La evaluación se complementa con ARES \parencite{saadfalcon2024ares} y BERTScore "
            r"\parencite{zhang2020bertscore}."
        )
        + r" Adicionalmente, se calculará el \textit{overhead} temporal y el costo computacional/financiero "
        r"(consumo de tokens) de cada técnica."
    )
    tex = tex.replace(old, new, 1)

    return tex


def patch_v15(tex: str) -> str:
    tex = patch_v10(tex)

    # Dentro de un \nuevo{...} ya azul: anexar texto plano (sin anidar \nuevo)
    marker = (
        r"orientadas a contextos largos, en particular LongLLMLingua \parencite{jiang2024longllmlingua}."
    )
    if marker not in tex:
        raise SystemExit("v15: longllmlingua marker missing")
    tex = tex.replace(
        marker,
        marker
        + " Asimismo, Adaptive-RAG \\parencite{jeong2024adaptive} introduce el enrutamiento de consultas "
        r"según su complejidad, lo que permite reducir el gasto de tokens en preguntas simples.",
        1,
    )

    old = (
        r"La arquitectura Recuperación Aumentada por Generación (RAG) \parencite{lewis2020retrieval} es un "
        r"paradigma que fusiona un modelo de Recuperación (Retriever) con un Modelo de Lenguaje (LLM)."
    )
    tex = tex.replace(
        old,
        old
        + " "
        + N(
            r"En la misma línea histórica, REALM \parencite{guu2020realm} constituye un precursor de "
            r"integración retriever--LM que fundamenta el marco teórico de recuperación aumentada."
        ),
        1,
    )

    old = (
        r"La problemática que aborda esta tesis es que los chunks recuperados a menudo contienen información "
        r"irrelevante o ruido, inflando el tamaño del \textit{Prompt} aumentado."
    )
    tex = tex.replace(
        old,
        old
        + " "
        + N(
            r"Como línea de indexación y resumen jerárquico se incorpora RAPTOR "
            r"\parencite{sarthi2024raptor}."
        ),
        1,
    )

    marker = r"se toma la línea BART \parencite{lewis2020bart}."
    tex = tex.replace(
        marker,
        marker
        + " RAPTOR \\parencite{sarthi2024raptor} aporta, además, summarization multi-nivel acoplada a "
        r"retrieval, aplicable a PDFs institucionales extensos.",
        1,
    )

    old = (
        r"Esta estrategia utiliza un modelo \textit{Cross-Encoder} \parencite{humeau2020poly} para re-clasificar "
        r"los documentos candidatos obtenidos por el Retriever inicial (Bi-Encoder). El \textit{Cross-Encoder} "
        r"examina la pregunta y el documento conjuntamente, produciendo una puntuación de relevancia superior. "
        r"El objetivo es seleccionar un conjunto más pequeño ($n$) de documentos más relevantes, reduciendo el "
        r"token count total a expensas de una mayor latencia en la fase de re-clasificación."
    )
    tex = tex.replace(
        old,
        old
        + " "
        + N(
            r"El re-ranking cross-encoder se alinea con el reordenamiento de pasajes con BERT "
            r"\parencite{nogueira2019passage}; en paralelo, xRAG \parencite{cheng2024xrag} apunta a "
            r"compresión extrema del contexto mediante representaciones compactas (familia distinta)."
        ),
        1,
    )

    # Reescribir el bloque de líneas adicionales (v10) para incluir LLMLingua-2 sin romper la frase
    old_lineas = (
        r"\subsubsection{Líneas adicionales de optimización}"
        "\n\n"
        + N(
            r"Además de las estrategias anteriores, el marco teórico incorpora: (i)~recuperación condicional "
            r"y crítica de evidencia (Self-RAG) \parencite{asai2024selfrag}; y (ii)~compresión de prompts "
            r"para escenarios de contexto largo (LongLLMLingua) \parencite{jiang2024longllmlingua}, "
            r"evaluables sobre el \textit{DataSet} de ``ElMisio'' en función de calidad y overhead."
        )
    )
    new_lineas = (
        r"\subsubsection{Líneas adicionales de optimización}"
        "\n\n"
        + N(
            r"Además de las estrategias anteriores, el marco teórico incorpora: (i)~recuperación condicional "
            r"y crítica de evidencia (Self-RAG) \parencite{asai2024selfrag}; (ii)~compresión de prompts "
            r"para escenarios de contexto largo (LongLLMLingua) \parencite{jiang2024longllmlingua}; y "
            r"(iii)~compresión extractiva \textit{task-agnostic} de menor latencia (LLMLingua-2) "
            r"\parencite{pan2024llmlingua2}, evaluables sobre el \textit{DataSet} de ``ElMisio'' en función "
            r"de calidad y overhead."
        )
    )
    if old_lineas not in tex:
        raise SystemExit("v15: lineas adicionales block missing")
    tex = tex.replace(old_lineas, new_lineas, 1)

    old = (
        r'Cada técnica será implementada como un módulo independiente, permitiendo aplicar el mismo conjunto '
        r'de datos (\textit{DataSet} "ElMisio") y el mismo set de \textit{queries} de prueba a cada una de ellas '
        r"para garantizar resultados comparables y replicables."
    )
    tex = tex.replace(
        old,
        old
        + " "
        + N(
            r"Adaptive-RAG \parencite{jeong2024adaptive} se evalúa como política de enrutamiento "
            r"según la complejidad de la consulta."
        ),
        1,
    )
    return tex


def patch_v20(tex: str) -> str:
    tex = patch_v15(tex)

    # Anexos dentro de bloques ya azules: texto plano
    marker = (
        r"Como línea de indexación y resumen jerárquico se incorpora RAPTOR "
        r"\parencite{sarthi2024raptor}."
    )
    tex = tex.replace(
        marker,
        marker
        + " Late Chunking \\parencite{gunther2024late} permite obtener embeddings de fragmentos con "
        r"mayor contexto documental.",
        1,
    )

    marker = (
        r"xRAG \parencite{cheng2024xrag} apunta a "
        r"compresión extrema del contexto mediante representaciones compactas (familia distinta)."
    )
    tex = tex.replace(
        marker,
        marker
        + " En esa familia de compresión a representaciones compactas se incluye ICAE "
        r"\parencite{ge2024icae}.",
        1,
    )

    marker = (
        r"Como complementos de auditoría se incorporan ARES \parencite{saadfalcon2024ares} para "
        r"evaluación automatizada de sistemas RAG y BERTScore \parencite{zhang2020bertscore} como "
        r"métrica semántica al comparar respuestas comprimidas versus baseline."
    )
    tex = tex.replace(
        marker,
        marker
        + " Asimismo se incorpora RAGChecker \\parencite{ru2024ragchecker} como marco diagnóstico "
        r"fine-grained en la misma línea de auditoría.",
        1,
    )

    marker = r"Como modelo de embedding se emplea la familia E5 \parencite{wang2022e5}."
    tex = tex.replace(
        marker,
        marker
        + " A nivel de índice ANN, HNSW \\parencite{malkov2018efficient} es el algoritmo de grafos "
        r"que FAISS emplea para búsqueda aproximada.",
        1,
    )

    old = (
        r"Si bien las estrategias individuales de reducción de contexto (mencionadas anteriormente) proporcionan "
        r"la base teórica algorítmica para la compresión de tokens, la implementación en la industria actual "
        r"tiende hacia el uso de bibliotecas y \textit{frameworks} automatizados u orquestadores (tales como "
        r"\textit{AutoRAG}, \textit{DSPy} o los \textit{Context Compressors} de \textit{LangChain} "
        r"\parencite{chase2022langchain})."
    )
    tex = tex.replace(
        old,
        old
        + " "
        + N(
            r"Dado el uso de APIs (Groq/OpenAI), el diseño modular se fundamenta en la literatura de RAG "
            r"sobre modelos caja negra, en particular REPLUG \parencite{shi2024replug}."
        ),
        1,
    )

    old = (
        r"Esta fase contempla la automatización del proceso de evaluación sobre el prototipo experimental, "
        r"ejecutando un conjunto estandarizado de consultas (\textit{Test Dataset}) diseñado para someter al "
        r"sistema a diversos escenarios de complejidad sobre la base de conocimiento de ``ElMisio''."
    )
    tex = tex.replace(
        old,
        old
        + " "
        + N(
            r"La batería de evaluación incluye contrastes con ARES \parencite{saadfalcon2024ares} y "
            r"políticas adaptativas de recuperación \parencite{asai2024selfrag,jeong2024adaptive}."
        ),
        1,
    )
    return tex


def write_listado(folder: Path, keys: list[str], title: str) -> None:
    lines = [
        f"# {title}",
        "",
        "Fuentes **nuevas** (adicionales al Original).",
        "",
        f"**Total nuevas:** {len(keys)}",
        "",
    ]
    for k in keys:
        short, rol, sec = META[k]
        lines += [f"- `{k}` — {short}", f"  - Rol: {rol}", f"  - Sección: {sec}", ""]
    (folder / "LISTADO.md").write_text("\n".join(lines), encoding="utf-8")


def write_decisiones(folder: Path, keys: list[str], n: int) -> None:
    body = f"""# Decisiones — Version-{n}-nuevasFuentes

## Criterio
- Inclusiones como **dato del marco teórico / metodológico** (redacción de anteproyecto, sin disclaimers de «solo mención»).
- Texto nuevo en **azul** (`\\nuevo`).
- Logo: si falta `media/image1.png`, muestra un recuadro (no rompe la compilación).

## Fuentes ({n})
"""
    for k in keys:
        short, rol, sec = META[k]
        body += f"\n### `{k}` — {short}\n- {rol}\n- Sección: {sec}\n"
    (folder / "DECISIONES.md").write_text(body, encoding="utf-8")


def build_bib(keys: list[str]) -> str:
    orig = (ORIG / "bibliografia.bib").read_text(encoding="utf-8")
    extra = extract_entries(keys)
    # Marcar cada entrada nueva con comentario visible
    marked = []
    for block in extra.strip().split("\n\n"):
        if not block.strip():
            continue
        m = re.search(r"@\w+\{([^,]+),", block)
        key = m.group(1) if m else "?"
        marked.append(f"% >>> ENTRADA NUEVA: {key}\n{block.strip()}")
    header = (
        "\n\n% =============================================================================\n"
        "% FUENTES NUEVAS (no estaban en Original) — revisar / comparar vs arriba\n"
        "% =============================================================================\n\n"
    )
    return orig.rstrip() + header + "\n\n".join(marked) + "\n"


def emit(n: int, keys: list[str], patcher) -> None:
    folder = VER / f"Version-{n}-nuevasFuentes"
    folder.mkdir(parents=True, exist_ok=True)
    tex = (ORIG / "main.tex").read_text(encoding="utf-8")
    # safety: unicode Delta
    tex = tex.replace("$ΔC$", r"$\Delta C$")
    tex = patcher(tex)
    tex = insert_leyenda(tex, n)
    banner = (
        f"% >>> VERSION +{n} FUENTES NUEVAS <<<\n"
        f"% Negro = Original | Azul (macro nuevo) = texto y citas AGREGADOS\n"
        f"% Ver también SOLO_CAMBIOS.md / SOLO_CAMBIOS.tex en esta carpeta\n"
    )
    tex = tex.replace(r"\begin{document}", r"\begin{document}" + "\n" + banner, 1)
    (folder / "main.tex").write_text(tex, encoding="utf-8")
    (folder / "bibliografia.bib").write_text(build_bib(keys), encoding="utf-8")
    write_listado(folder, keys, f"Listado — {n} nuevas fuentes")
    write_decisiones(folder, keys, n)
    write_solo_cambios(folder, tex, keys, n)
    (folder / "README.md").write_text(
        f"""# Version-{n}-nuevasFuentes

## Cómo se distingue lo nuevo

| Dónde | Original | Nuevo |
|-------|----------|-------|
| **PDF** (`main.pdf`) | Texto negro | Texto y citas en **azul** |
| **Código** (`main.tex`) | Sin `\\nuevo` | Dentro de `\\nuevo{{...}}` |
| **Bibliografía** | Entradas arriba del comentario | Bajo `% FUENTES NUEVAS` |
| **Lista aparte** | — | `SOLO_CAMBIOS.md` y `SOLO_CAMBIOS.tex` |

## Compilar (TeXstudio)
1. Abrí **`main.tex`** (documento maestro)
2. pdfLaTeX → **Biber** → pdfLaTeX
3. Mirá la caja de **Leyenda** al inicio del contenido y el texto azul

Archivos: `LISTADO.md`, `DECISIONES.md`, `SOLO_CAMBIOS.md`, `main.tex`, `bibliografia.bib`
""",
        encoding="utf-8",
    )
    if r"longllmlingua}.}, y han" in tex:
        raise SystemExit("broken problemática still present")
    n_nuevo = tex.count("\\" + "nuevo{")
    print(f"OK Version-{n}: keys={len(keys)} nuevo_blocks={n_nuevo}")


def main() -> None:
    emit(10, KEYS_10, patch_v10)
    emit(15, KEYS_15, patch_v15)
    emit(20, KEYS_20, patch_v20)
    print("DONE")


if __name__ == "__main__":
    main()
