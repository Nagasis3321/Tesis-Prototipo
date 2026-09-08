# Genera índice general, carpetas por combinación y .mmd.
# Ejecutar: py -3 _gen_estructura.py
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

COMBOS = [
    dict(
        id="C-RT",
        folder="01-C-RT_rerank-truncate",
        titulo="Re-rank y después truncar",
        yaml="rerank_then_truncate",
        existe=True,
        pasos=["rerank", "truncate_chars"],
        params="top_n=5, luego max_chars=800",
        motivo=(
            "ElMisio ya corta el prompt a 1200 caracteres. El corte es ciego: "
            "si el buscador dejó primero un PDF de otro organismo, la tijera "
            "se queda con ese PDF. El rerank pone adelante el trámite pedido "
            "y recién entonces se corta. Es el mínimo cambio respecto del producto."
        ),
        impl="Bajo. YAML ya existe. Falta truncate real y un cross-encoder; el decorator ya encadena.",
        tok_out="~200",
        ratio="~24×",
        proc="Rerank ~120 ms + corte ~1 ms. Sin Groq extra en S5.",
        tresp="~0,5 s (S5 + Groq corto)",
        calidad="Media (3/5): el dato tiene que estar en los primeros 800 caracteres del mejor chunk.",
        veredicto="Recomendada — mínimo viable",
        ejemplo_q="¿Cuándo inscribo el DNI?",
        pasos_ext=(
            "1. Llegan 6 fragmentos (DNI, rentas, turno web, otro DNI, municipio, FAQ).\n"
            "2. El rerank puntúa cada uno contra la pregunta y deja 5. Sale el FAQ irrelevante.\n"
            "3. Se concatenan esos 5 en el orden nuevo (DNI primero).\n"
            "4. Se copian solo los primeros 800 caracteres. El anexo del segundo PDF no entra.\n"
            "5. Ese texto va a Groq."
        ),
        logica=(
            "Dos ideas distintas se complementan. El rerank decide *cuál documento*; "
            "el truncate decide *cuánto presupuesto*. Ninguno resume. Si el horario "
            "está al final de la ficha de DNI, igual se pierde: por eso C-RP y C-RL "
            "existen. No reprogramar rerank ni truncate: ver 00-shared."
        ),
        riesgo="Preguntas que necesitan dos PDFs: el segundo puede quedar fuera de los 800 caracteres.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank top_n=5"),
            ("T", "truncate 800 chars"),
            ("OUT", "texto corto a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "T"), ("T", "OUT")],
    ),
    dict(
        id="C-RL",
        folder="02-C-RL_rerank-llmlingua2",
        titulo="Re-rank y después LLMLingua-2",
        yaml="rerank_then_llmlingua2",
        existe=False,
        pasos=["rerank", "llmlingua2"],
        params="top_n=7, luego target_tokens=400",
        motivo=(
            "LLMLingua-2 tiene un presupuesto fijo de tokens. Si le das 6 PDFs "
            "mezclados, gasta parte de esos 400 tokens en el organismo equivocado. "
            "Filtrar antes es el truco de LongLLMLingua (coarse then fine) sin "
            "entrenar otro modelo. Es la mejor hipótesis calidad/tokens del set."
        ),
        impl="Medio. YAML nuevo + coser el adapter llmlingua al catálogo + rerank real.",
        tok_out="~400",
        ratio="~12×",
        proc="Rerank ~120 ms + LLMLingua-2 ~150 ms. Un PromptCompressor shared.",
        tresp="~0,7 s",
        calidad="Alta (4/5): extractivo, query-aware, no parafrasea plazos.",
        veredicto="Recomendada — hipótesis fuerte del TFC",
        ejemplo_q="¿Dónde saco turno para el DNI?",
        pasos_ext=(
            "1. Mismos 6 chunks.\n"
            "2. Rerank deja los 7 (o menos) más cercanos a 'turno' + 'DNI'.\n"
            "3. Se concatenan y LLMLingua-2 clasifica token a token: deja ~400.\n"
            "4. Frases de relleno legal caen; 'sede X de 8 a 14' debería quedar.\n"
            "5. Groq lee ese telegrama fiel al PDF."
        ),
        logica=(
            "El rerank achica *documentos*. LLMLingua-2 achica *palabras dentro* "
            "de los que quedaron. No es un resumen: no hay oraciones nuevas. "
            "Shared: misma clase rerank que C-RT; misma clase llmlingua2 que C-LT."
        ),
        riesgo="Si S4 no trajo la sede, Lingua no la alucina (bien) y Groq tampoco la sabe (mal de retrieval, no de S5).",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank"),
            ("L", "llmlingua2 a 400 tok"),
            ("OUT", "texto a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "L"), ("L", "OUT")],
    ),
    dict(
        id="C-RP",
        folder="03-C-RP_rerank-pruning",
        titulo="Re-rank y después pruning",
        yaml="rerank_then_pruning",
        existe=False,
        pasos=["rerank", "pruning"],
        params="top_n=5, luego keep_ratio=0.5",
        motivo=(
            "El truncate tira el *final* del texto. En un PDF de trámite el horario "
            "suele estar abajo. El pruning tacha relleno en cualquier parte y deja "
            "frases distribuidas. Primero se eligen los PDFs correctos para no "
            "podar la mitad de un documento inútil."
        ),
        impl="Medio. YAML + scorer de oraciones. Reusa rerank de C-RT.",
        tok_out="~2.000",
        ratio="~2,4×",
        proc="Rerank ~120 ms + pruning ~500 ms. Groq todavía ve un prompt largo.",
        tresp="~1,5 s",
        calidad="Alta (4/5) extractiva; comprime poco.",
        veredicto="Candidata — calidad sí, ahorro limitado",
        ejemplo_q="¿Qué requisitos tiene la inscripción?",
        pasos_ext=(
            "1. Rerank deja 5 chunks del trámite correcto.\n"
            "2. Cada chunk se parte en oraciones.\n"
            "3. Se tiran las de boilerplate hasta dejar ~50 % de tokens.\n"
            "4. Las oraciones sobrevivientes siguen en orden original.\n"
            "5. Groq recibe ~2000 tokens: más que Lingua, menos ciego que truncate."
        ),
        logica=(
            "Filtrar documentos + podar frases. No hay tope duro de API: si el "
            "producto exige 1200 caracteres, esta combinación sola no lo cumple "
            "(usar C-RPT). Shared: pruning keep=0.5 es la misma clase que C-RPm "
            "con otro ratio."
        ),
        riesgo="keep=0.5 puede borrar una oración que era el único 'excepto menores'.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank top_n=5"),
            ("P", "pruning keep 0.5"),
            ("OUT", "spans a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "P"), ("P", "OUT")],
    ),
    dict(
        id="C-RS",
        folder="04-C-RS_rerank-summarization",
        titulo="Re-rank y después resumir",
        yaml="rerank_then_summarization",
        existe=False,
        pasos=["rerank", "summarization"],
        params="top_n=5, luego max_tokens=256",
        motivo=(
            "Un resumen sobre 6 PDFs mezclados funde trámites. Si primero se "
            "dejan solo los documentos del DNI, el resumen (mejor extractivo) "
            "cuenta un solo procedimiento. Sirve para el capítulo extractivo vs "
            "abstractivo, no como primer compare."
        ),
        impl="Medio-alto. Modelo seq2seq o extractor RECOMP + rerank.",
        tok_out="~256",
        ratio="~19×",
        proc="Rerank ~120 ms + resumen ~350–800 ms.",
        tresp="~1,3 s",
        calidad="Media (3/5) si extractivo; baja si abstractivo.",
        veredicto="Candidata — solo con resumen extractivo",
        ejemplo_q="¿Cómo es el trámite completo de DNI?",
        pasos_ext=(
            "1. Rerank deja fichas de DNI.\n"
            "2. El summarizer (query-aware) elige oraciones o genera un párrafo de ≤256 tokens.\n"
            "3. Groq responde sobre ese condensado, no sobre los PDFs crudos."
        ),
        logica=(
            "El rerank reduce el riesgo de fusión cruzada. El resumen reduce tokens "
            "de golpe. En trámites, copiar oraciones (RECOMP extractivo) > reescribir "
            "(BART). Shared: mismo summarization que C-ST y C-RST."
        ),
        riesgo="Abstractivo: 'turno de 8 a 14 en sede web' mezclado. Medir faithfulness.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank"),
            ("S", "resumen max 256 tok"),
            ("OUT", "condensado a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "S"), ("S", "OUT")],
    ),
    dict(
        id="C-PT",
        folder="05-C-PT_pruning-truncate",
        titulo="Pruning y después truncar",
        yaml="pruning_then_truncate",
        existe=False,
        pasos=["pruning", "truncate_chars"],
        params="keep_ratio=0.5, luego max_chars=1200",
        motivo=(
            "Si todavía no hay cross-encoder, igual se puede podar boilerplate "
            "y aplicar el tope de producto. El pruning intenta salvar frases "
            "del final; el truncate garantiza el presupuesto de caracteres."
        ),
        impl="Bajo-medio. No requiere rerank. Pruning + truncate shared.",
        tok_out="~300",
        ratio="~16×",
        proc="Pruning ~500 ms + corte ~1 ms.",
        tresp="~0,9 s",
        calidad="Media (3/5): puede podar un PDF ajeno a la mitad y después cortarlo.",
        veredicto="Candidata — puente sin rerank",
        ejemplo_q="¿Cuál es el horario de atención?",
        pasos_ext=(
            "1. Los 6 chunks (mezclados) se podan al 50 %.\n"
            "2. Queda texto más denso, todavía de varios organismos.\n"
            "3. Truncate a 1200 caracteres: tope ElMisio.\n"
            "4. Si el horario quedó en una oración 'informativa', sobrevive al prune; "
            "si además estaba al inicio del concatenado, sobrevive al corte."
        ),
        logica=(
            "Semántica primero, tijera después. Sin rerank el concatenado puede "
            "empezar mal. Shared: no hay clase nueva."
        ),
        riesgo="Sin filtro de documentos, el cap puede llenarse de un trámite ajeno ya 'podado'.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("P", "pruning 0.5"),
            ("T", "truncate 1200 chars"),
            ("OUT", "tope producto a Groq"),
        ],
        mermaid_edges=[("IN", "P"), ("P", "T"), ("T", "OUT")],
    ),
    dict(
        id="C-LT",
        folder="06-C-LT_llmlingua2-truncate",
        titulo="LLMLingua-2 y después truncar",
        yaml="llmlingua2_then_truncate",
        existe=False,
        pasos=["llmlingua2", "truncate_chars"],
        params="target_tokens=400, luego max_chars=1200",
        motivo=(
            "LLMLingua-2 apunta a 400 tokens (~1600 caracteres). El producto "
            "exige 1200 caracteres. El truncate es un seguro por si el compressor "
            "se pasa o cuenta tokens distinto que Groq. Barato de sumar: un paso YAML."
        ),
        impl="Medio. Adapter lingua + truncate real. Sin rerank.",
        tok_out="~300",
        ratio="~16×",
        proc="Lingua ~150 ms + corte. El cap a veces no dispara.",
        tresp="~0,6 s",
        calidad="Media (3/5): Lingua gasta presupuesto en PDFs ajenos si S4 trajo ruido.",
        veredicto="Candidata — seguro de presupuesto",
        ejemplo_q="¿Necesito turno previo?",
        pasos_ext=(
            "1. Los 6 chunks van a LLMLingua-2 → ~400 tokens query-aware.\n"
            "2. Si eso supera 1200 caracteres, se corta el resto.\n"
            "3. Groq recibe el mínimo entre los dos topes."
        ),
        logica=(
            "Dos topes: uno en tokens del compressor, otro en caracteres del producto. "
            "Sin rerank es más débil que C-RLT. Shared: mismas dos clases."
        ),
        riesgo="Truncate ciego *después* de Lingua puede cortar el final ya comprimido (un requisito).",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("L", "llmlingua2 400 tok"),
            ("T", "truncate si pasa 1200 c"),
            ("OUT", "a Groq"),
        ],
        mermaid_edges=[("IN", "L"), ("L", "T"), ("T", "OUT")],
    ),
    dict(
        id="C-ST",
        folder="07-C-ST_summarization-truncate",
        titulo="Resumir y después truncar",
        yaml="summarization_then_truncate",
        existe=False,
        pasos=["summarization", "truncate_chars"],
        params="max_tokens=256, luego max_chars=1200",
        motivo=(
            "Simetría con C-LT: cap de producto sobre un condensado. En la práctica "
            "256 tokens ya entran en 1200 caracteres. El segundo paso casi no hace nada. "
            "Se documenta para no implementarla pensando que 'suma reducción'."
        ),
        impl="Medio (el costo es el summarizer). El truncate es gratis.",
        tok_out="~256",
        ratio="~19×",
        proc="Resumen ~800 ms. Truncate inútil la mayoría de las veces.",
        tresp="~1,2 s",
        calidad="Baja (2/5) por el resumen, no por el cap.",
        veredicto="Redundante",
        ejemplo_q="¿Qué es el trámite de DNI?",
        pasos_ext=(
            "1. Resumen a 256 tokens (con o sin rerank: acá sin).\n"
            "2. Truncate comprueba 1200 caracteres: no corta.\n"
            "3. Groq ve el resumen crudo, posiblemente mezclando PDFs."
        ),
        logica=(
            "No hay filtro de documentos. Peor que C-RS. Shared: no programar lógica "
            "especial; si se prueba, un YAML basta para demostrar que el cap no dispara."
        ),
        riesgo="Creer que dos pasos = más calidad. Acá el segundo es teatro.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("S", "resumen 256 tok"),
            ("T", "truncate casi no corta"),
            ("OUT", "a Groq"),
        ],
        mermaid_edges=[("IN", "S"), ("S", "T"), ("T", "OUT")],
    ),
    dict(
        id="C-R3T",
        folder="08-C-R3T_rerank3-truncate",
        titulo="Re-rank agresivo (n=3) y truncar",
        yaml="rerank3_then_truncate",
        existe=False,
        pasos=["rerank", "truncate_chars"],
        params="top_n=3, luego max_chars=1200",
        motivo=(
            "Misma receta que C-RT con menos documentos. Preguntas de un solo "
            "organismo ('horario DNI') ganan. Preguntas que cruzan dos PDFs pierden. "
            "No es una técnica nueva: es un parámetro."
        ),
        impl="Bajo. Copiar YAML de C-RT y cambiar top_n. Cero clases nuevas.",
        tok_out="~300",
        ratio="~16×",
        proc="Igual que C-RT (~120 ms + corte).",
        tresp="~0,5 s",
        calidad="Media (3/5); peor en multi-PDF.",
        veredicto="Candidata — ablación de top_n",
        ejemplo_q="¿Horario de RENAPER?",
        pasos_ext=(
            "1. Rerank deja solo 3 chunks.\n"
            "2. Concatenar y truncar a 1200 caracteres.\n"
            "3. Con tres fichas del mismo organismo, el cap suele alcanzar."
        ),
        logica=(
            "Ablación: C-RT vs C-R3T mide si bajar n ayuda más que alargar el "
            "truncate. Shared: idéntico código."
        ),
        riesgo="Turno DNI + pago municipal: el tercer chunk puede ser el pago y quedar afuera.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank top_n=3"),
            ("T", "truncate 1200 chars"),
            ("OUT", "a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "T"), ("T", "OUT")],
    ),
    dict(
        id="C-RPT",
        folder="09-C-RPT_rerank-pruning-truncate",
        titulo="Re-rank, pruning y tope de caracteres",
        yaml="rerank_pruning_truncate",
        existe=False,
        pasos=["rerank", "pruning", "truncate_chars"],
        params="top_n=5, keep_ratio=0.5, max_chars=1200",
        motivo=(
            "Tres oficios en el orden correcto: elegir PDFs, tachar relleno, "
            "respetar el presupuesto del producto. Es C-RP hecha compatible con "
            "ElMisio (1200 chars) sin pasar por un compressor de tokens."
        ),
        impl="Medio-alto. Tres pasos, dos modelos (rerank + prune). Truncate ya shared.",
        tok_out="~300",
        ratio="~16×",
        proc="~120 + ~500 + 1 ms. Groq corto.",
        tresp="~1,0 s",
        calidad="Alta (4/5) dentro del cap: el prune intenta salvar el final del PDF.",
        veredicto="Recomendada — calidad en el tope de producto",
        ejemplo_q="¿Qué llevo y a qué hora?",
        pasos_ext=(
            "1. Rerank: 5 chunks del trámite.\n"
            "2. Pruning: mitad de oraciones, incluyendo las del final (horario).\n"
            "3. Truncate: si aún pasa de 1200 caracteres, tijera final.\n"
            "4. Groq ve un texto denso y acotado."
        ),
        logica=(
            "Plantilla canónica filtrar → comprimir extractivo → cap. No usa "
            "llmlingua: útil si esa lib no instala. Shared: tres técnicas ya listadas, un YAML."
        ),
        riesgo="Tres etapas = tres sitios donde se puede borrar el mismo dato. Medir con Likert.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank"),
            ("P", "pruning"),
            ("T", "truncate"),
            ("OUT", "a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "P"), ("P", "T"), ("T", "OUT")],
    ),
    dict(
        id="C-RLT",
        folder="10-C-RLT_rerank-llmlingua2-truncate",
        titulo="Re-rank, LLMLingua-2 y tope de caracteres",
        yaml="rerank_llmlingua2_truncate",
        existe=False,
        pasos=["rerank", "llmlingua2", "truncate_chars"],
        params="top_n=5, target_tokens=400, max_chars=1200",
        motivo=(
            "Es C-RL con el seguro de producto. Si Lingua entrega 400 tokens "
            "que Groq cuenta distinto, el cap de 1200 caracteres igual cubre "
            "a ElMisio. Un YAML de 3 pasos; no una cascada de recetas."
        ),
        impl="Medio-alto. Reusa C-RL + truncate. No hay cuarta lib.",
        tok_out="~300",
        ratio="~16×",
        proc="~120 + ~150 + 1 ms.",
        tresp="~0,7 s",
        calidad="Alta (4/5).",
        veredicto="Recomendada — C-RL compatible con el cap",
        ejemplo_q="¿Cuándo inscribo el DNI y dónde?",
        pasos_ext=(
            "1. Rerank elige fichas DNI.\n"
            "2. LLMLingua-2 deja ~400 tokens query-aware.\n"
            "3. Truncate recorta solo si se pasó de 1200 caracteres.\n"
            "4. Groq."
        ),
        logica=(
            "No encadenar C-RT y después Lingua (eso corta ciego *antes*). "
            "El compressor tiene que ver oraciones enteras. Shared: no copiar "
            "código de C-RL; un YAML con tres steps."
        ),
        riesgo="El cap ciego al final puede comerse el último requisito si Lingua se fue largo en caracteres.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank"),
            ("L", "llmlingua2"),
            ("T", "truncate cap"),
            ("OUT", "a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "L"), ("L", "T"), ("T", "OUT")],
    ),
    dict(
        id="C-RST",
        folder="11-C-RST_rerank-summarization-truncate",
        titulo="Re-rank, resumir y tope de caracteres",
        yaml="rerank_summarization_truncate",
        existe=False,
        pasos=["rerank", "summarization", "truncate_chars"],
        params="top_n=5, max_tokens=256, max_chars=1200",
        motivo=(
            "Simétrico a C-RLT con resumen en lugar de Lingua. El cap casi no "
            "dispara (256 tok < 1200 chars). Queda para comparar familias en "
            "una segunda campaña, no para ahorrar un paso extra de verdad."
        ),
        impl="Alto si el resumen es un modelo nuevo. Truncate shared.",
        tok_out="~256",
        ratio="~19×",
        proc="Rerank + resumen largo. Truncate ~0.",
        tresp="~1,3 s",
        calidad="Media (3/5) extractivo.",
        veredicto="Candidata — cap redundante",
        ejemplo_q="Explícame el trámite de DNI",
        pasos_ext=(
            "1. Rerank.\n"
            "2. Resumen ≤256 tokens.\n"
            "3. Truncate no corta.\n"
            "4. Groq."
        ),
        logica=(
            "Equivalente práctico a C-RS. Se lista aparte para que nadie 'complete' "
            "C-RS con un truncate pensando que cambia el ratio. Shared: tres ids conocidos."
        ),
        riesgo="Pagar latencia de tres pasos por el mismo texto que C-RS.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank"),
            ("S", "resumen 256"),
            ("T", "truncate no corta"),
            ("OUT", "a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "S"), ("S", "T"), ("T", "OUT")],
    ),
    dict(
        id="C-PL",
        folder="12-C-PL_pruning-llmlingua2",
        titulo="Pruning y después LLMLingua-2 (evitar)",
        yaml="pruning_then_llmlingua2",
        existe=False,
        pasos=["pruning", "llmlingua2"],
        params="keep_ratio=0.5, luego target_tokens=400",
        motivo=(
            "Se documenta para no implementarla por error. Dos extractivos "
            "seguidos pisan el mismo texto: el pruning ya agujereó oraciones; "
            "Lingua vuelve a borrar tokens. Jha 2024: apilar poda suele perder "
            "calidad. El ratio final (~400 tok) se obtiene más limpio con C-RL."
        ),
        impl="Medio, pero no vale la pena. Reusa pruning + lingua.",
        tok_out="~400",
        ratio="~12×",
        proc="~500 + ~150 ms, sin ganancia clara vs C-RL.",
        tresp="~1,1 s",
        calidad="Baja (2/5): sobrecompresión.",
        veredicto="Evitar",
        ejemplo_q="¿Requisitos del DNI?",
        pasos_ext=(
            "1. Pruning deja 50 % de oraciones (a veces ajenas, no hubo rerank).\n"
            "2. Lingua comprime eso a 400 tokens, borrando más.\n"
            "3. Un requisito que sobrevivió al prune puede caer en Lingua."
        ),
        logica=(
            "Dos tijeras sobre el mismo paño. No hay filtro de documentos. "
            "Si se quisiera 'pruning + lingua', el diseño correcto sería C-RPT "
            "o C-RL, no esta suma. Shared: igual no instanciar dos pipelines."
        ),
        riesgo="Falsos negativos en faithfulness: el dato estaba en S4 y S5 lo mató dos veces.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("P", "pruning"),
            ("L", "llmlingua2"),
            ("OUT", "sobrecomprimido"),
        ],
        mermaid_edges=[("IN", "P"), ("P", "L"), ("L", "OUT")],
    ),
    dict(
        id="C-RPm",
        folder="13-C-RPm_rerank-pruning-suave",
        titulo="Re-rank y pruning suave (keep 0,7)",
        yaml="rerank_then_pruning_mild",
        existe=False,
        pasos=["rerank", "pruning"],
        params="top_n=5, keep_ratio=0.7",
        motivo=(
            "Ablación de C-RP: menos agresivo para no borrar 'excepto…'. "
            "Comprime poco (~1,7×). Sirve como control de que el pruning 0.5 "
            "no era el que rompía Likert."
        ),
        impl="Bajo sobre C-RP: un número en el YAML.",
        tok_out="~2.800",
        ratio="~1,7×",
        proc="Igual que C-RP; Groq más lento porque el prompt es más largo.",
        tresp="~1,9 s",
        calidad="Alta (4/5), conservadora.",
        veredicto="Candidata — ablación de keep_ratio",
        ejemplo_q="¿Hay excepciones para menores?",
        pasos_ext=(
            "1. Rerank a 5 chunks.\n"
            "2. Pruning deja 70 % de tokens (más cláusulas legales).\n"
            "3. Groq recibe casi todo el trámite útil, poco ahorro."
        ),
        logica=(
            "Misma clase pruning. El TFC puede correr C-RP y C-RPm en campañas "
            "distintas (tope 3 ramas) para ver el codo calidad/ratio."
        ),
        riesgo="Casi no justifica S5 frente a identity en costo Groq.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank"),
            ("P", "pruning keep 0.7"),
            ("OUT", "prompt largo a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "P"), ("P", "OUT")],
    ),
    dict(
        id="C-RL250",
        folder="14-C-RL250_rerank-llmlingua2-apretado",
        titulo="Re-rank y LLMLingua-2 a 250 tokens",
        yaml="rerank_then_llmlingua2_tight",
        existe=False,
        pasos=["rerank", "llmlingua2"],
        params="top_n=5, target_tokens=250",
        motivo=(
            "Ablación de C-RL hacia ratios de paper (10–20×). Mide cuánto "
            "faithfulness se pierde al apretar el presupuesto. Mismo código que C-RL."
        ),
        impl="Bajo sobre C-RL: target_tokens=250 en YAML.",
        tok_out="~250",
        ratio="~19×",
        proc="Igual S5 que C-RL; Groq un poco más corto.",
        tresp="~0,6 s",
        calidad="Media (3/5): más chance de perder un requisito.",
        veredicto="Candidata — ablación de presupuesto",
        ejemplo_q="¿Qué documentos llevo?",
        pasos_ext=(
            "1. Rerank.\n"
            "2. Lingua a 250 tokens (más tijera).\n"
            "3. Lista de documentos puede quedar incompleta."
        ),
        logica=(
            "No entrenar otro modelo. El informe reporta 400 vs 250 como sensibilidad, "
            "no como dos 'técnicas'."
        ),
        riesgo="Likert cae en preguntas enumerativas (requisitos 1 a 7).",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank"),
            ("L", "llmlingua2 250 tok"),
            ("OUT", "a Groq"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "L"), ("L", "OUT")],
    ),
    dict(
        id="C-PS",
        folder="15-C-PS_pruning-summarization",
        titulo="Pruning y después resumir (evitar)",
        yaml="pruning_then_summarization",
        existe=False,
        pasos=["pruning", "summarization"],
        params="keep_ratio=0.5, luego max_tokens=256",
        motivo=(
            "Peor que C-PL: primero se agujerea el texto y después un modelo "
            "reescribe los agujeros. Lento y de calidad ~1/5. Se escribe para "
            "cerrar la puerta en C3, no para cablearla."
        ),
        impl="Alto (dos modelos) y no se debe gastar.",
        tok_out="~256",
        ratio="~19×",
        proc="~500 + ~800 ms.",
        tresp="~1,7 s",
        calidad="Muy baja (1/5).",
        veredicto="Evitar",
        ejemplo_q="¿Cómo hago el trámite?",
        pasos_ext=(
            "1. Pruning borra oraciones (sin rerank: mezcla organismos).\n"
            "2. El summarizer genera un párrafo sobre un texto ya roto.\n"
            "3. Groq alucina con más ganas."
        ),
        logica=(
            "El resumen extractivo necesita oraciones completas. El pruning se las "
            "sacó. Abstractivo encima inventa puentes. Shared: aunque las clases "
            "existan para otras combos, este YAML no se crea."
        ),
        riesgo="Informe que 'probamos 16 y esta ganó en ratio' sin mirar Likert.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("P", "pruning"),
            ("S", "resumen"),
            ("OUT", "texto poco fiel"),
        ],
        mermaid_edges=[("IN", "P"), ("P", "S"), ("S", "OUT")],
    ),
    dict(
        id="C-R3LT",
        folder="16-C-R3LT_rerank3-llmlingua2-truncate",
        titulo="Re-rank n=3, LLMLingua-2 y cap corto (evitar en multi-PDF)",
        yaml="rerank3_llmlingua2_truncate",
        existe=False,
        pasos=["rerank", "llmlingua2", "truncate_chars"],
        params="top_n=3, target_tokens=400, max_chars=800",
        motivo=(
            "Máximo ahorro del set (~200 tok). En trámites que cruzan dos "
            "organismos tira evidencia en el primer paso. Se documenta como "
            "límite agresivo, no como política a publicar."
        ),
        impl="Medio-alto (igual que C-RLT, otros params). No merece sprint propio.",
        tok_out="~200",
        ratio="~24×",
        proc="Como C-RLT.",
        tresp="~0,6 s",
        calidad="Baja (2/5) en multi-PDF.",
        veredicto="Evitar como política general",
        ejemplo_q="¿DNI y pago de tasa municipal?",
        pasos_ext=(
            "1. Rerank n=3: puede quedar solo DNI.\n"
            "2. Lingua 400 tok sobre esos 3.\n"
            "3. Cap 800 caracteres: aún más corto.\n"
            "4. La tasa municipal no está."
        ),
        logica=(
            "C-RLT con n=3 y cap 800. Ablación extrema. Si se prueba, misma clase, "
            "otro YAML, campaña aparte, dominio de preguntas de un solo organismo."
        ),
        riesgo="Overfitting al ratio. El TFC privilegia calidad en trámites.",
        mermaid_nodes=[
            ("IN", "6 chunks S4"),
            ("R", "rerank n=3"),
            ("L", "llmlingua2"),
            ("T", "truncate 800"),
            ("OUT", "muy corto"),
        ],
        mermaid_edges=[("IN", "R"), ("R", "L"), ("L", "T"), ("T", "OUT")],
    ),
]


def mermaid_for(c: dict) -> str:
    lines = ["flowchart TD"]
    for nid, label in c["mermaid_nodes"]:
        lines.append(f'  {nid}["{label}"]')
    for a, b in c["mermaid_edges"]:
        lines.append(f"  {a} --> {b}")
    return "\n".join(lines) + "\n"


def table_block(c: dict) -> str:
    return (
        "| Dimensión | Valor (hipótesis) |\n"
        "|-----------|-------------------|\n"
        f"| Costo de implementación | {c['impl']} |\n"
        f"| Reducción esperada | {c['tok_out']} tokens de salida; ratio {c['ratio']} sobre ~4.800 de entrada |\n"
        f"| Costo de procesamiento (S5) | {c['proc']} |\n"
        f"| Tiempo de respuesta total | {c['tresp']} |\n"
        f"| Calidad esperada (trámites) | {c['calidad']} |\n"
        f"| Veredicto | {c['veredicto']} |\n"
        f"| YAML | `{c['yaml']}` ({'ya existe' if c['existe'] else 'a crear'}) |\n"
        f"| Params | {c['params']} |\n"
    )


def combo_md(c: dict) -> str:
    links = []
    mapping = {
        "rerank": "[re-ranking](../00-shared/tecnica-rerank.md)",
        "truncate_chars": "[truncado](../00-shared/tecnica-truncate.md)",
        "pruning": "[pruning](../00-shared/tecnica-pruning.md)",
        "llmlingua2": "[LLMLingua-2](../00-shared/tecnica-llmlingua2.md)",
        "summarization": "[summarization](../00-shared/tecnica-summarization.md)",
    }
    for p in c["pasos"]:
        links.append(f"- {mapping[p]}")
    mmd = mermaid_for(c)
    cadena = " → ".join(f"`{p}`" for p in c["pasos"])
    return f"""# {c['id']}: {c['titulo']}

Combinación S5. Cadena: {cadena}.
Las técnicas sueltas se explican una sola vez en [`00-shared/`](../00-shared/README.md).

## Técnicas que la componen

{chr(10).join(links)}

## Motivo

{c['motivo']}

## Lógica de la composición (simple)

{c['logica']}

## Flujo de proceso (pasos para la reducción)

Pregunta ejemplo: *{c['ejemplo_q']}*

{c['pasos_ext']}

```mermaid
{mmd.strip()}
```

Fuente del gráfico: [`flujo.mmd`](flujo.mmd).

## Qué resulta

{table_block(c)}

**Riesgo principal:** {c['riesgo']}

Cifras = orden de magnitud (escenario 6 chunks × ~800 tok). Los stubs del prototipo aún no comprimen. Groq caja negra: el tiempo total incluye S6.

## Cómo se haría en el prototipo

1. Confirmar que cada `method` del YAML existe en `compression/catalog/methods.yaml` (ya están los ids).
2. Crear `prototipo/compression/sequences/{c['yaml']}.yaml` con `name: {c['yaml']}` y los `steps` de esta combinación.
3. No tocar S1, S3, S6 ni `POST /answer/`.
4. Correrla como **una** rama: `["identity", "truncate_chars", "{c['yaml']}"]`.
5. Reusar modelos en memoria según [`matriz-reuso.md`](../00-shared/matriz-reuso.md).

Contrato de cadena: [`pipeline-comun.md`](../00-shared/pipeline-comun.md).
"""


def general_md() -> str:
    parts = [
        "# Combinaciones de técnicas de reducción de tokens",
        "",
        "Índice de las **16 cadenas S5** del TFC ElMisio. Hipótesis, no resultados de laboratorio.",
        "",
        "Escenario: 6 fragmentos recuperados × ~800 tokens ≈ **4.800 tokens** de entrada. "
        "La KB (~45.000 tokens) no entra al prompt. Producto actual: corte a 1.200 caracteres.",
        "",
        "## Cómo leer esta carpeta",
        "",
        "| Qué | Dónde |",
        "|-----|-------|",
        "| Este índice (título, motivo, flujo, tabla por combinación) | este archivo |",
        "| Explicación extensa y flujo de pasos | una carpeta por combinación |",
        "| Lo que se programa una sola vez | [`00-shared/`](00-shared/README.md) |",
        "",
        "Una combinación = un YAML = **una** rama del compare (máximo 3 en paralelo).",
        "",
        "```mermaid",
        "flowchart LR",
        '  S4["S4 CandidateSet"] --> YAML["combinacion YAML"]',
        '  YAML --> S6["S6 Groq"]',
        '  S4 --> ID["identity control"]',
        "  ID --> S6",
        "```",
        "",
        "## Listado",
        "",
        "| # | Id | Carpeta | Cadena | Veredicto |",
        "|---|-----|---------|--------|-----------|",
    ]
    for i, c in enumerate(COMBOS, 1):
        cadena = " → ".join(c["pasos"])
        parts.append(
            f"| {i} | `{c['id']}` | [{c['folder']}/]({c['folder']}/flujo-y-logica.md) | `{cadena}` | {c['veredicto']} |"
        )
    parts += ["", "---", ""]
    for i, c in enumerate(COMBOS, 1):
        cadena = " → ".join(f"`{p}`" for p in c["pasos"])
        parts += [
            f"## {i}. {c['id']} — {c['titulo']}",
            "",
            f"**Carpeta:** [{c['folder']}/]({c['folder']}/flujo-y-logica.md)",
            "",
            "### 1.1 Título de combinación",
            "",
            f"{c['titulo']} (`{c['id']}`). Cadena {cadena}.",
            "",
            "### 1.2 Motivo de combinación",
            "",
            c["motivo"],
            "",
            "### 1.3 Flujo del proceso",
            "",
            f"Pregunta guía: *{c['ejemplo_q']}*",
            "",
            c["pasos_ext"],
            "",
            "```mermaid",
            mermaid_for(c).strip(),
            "```",
            "",
            "### 1.4 Tabla general de datos",
            "",
            table_block(c),
            "",
            "---",
            "",
        ]
    parts += [
        "## Qué no va como combinación",
        "",
        "| Orden / idea | Por qué no |",
        "|--------------|------------|",
        "| truncate → rerank | El rerank no ve las oraciones cortadas |",
        "| summarization → pruning | Ya no hay spans originales |",
        "| llmlingua2 → rerank | Texto token-mezclado, no hay chunks |",
        "| xRAG / ICAE | Groq no acepta embeddings |",
        "| 16 ramas en un compare | Tope 3; usar campañas en shared |",
        "",
        "Números: papers LLMLingua-2 (~150 ms), RECOMP (~80–350 ms), Jha 2024, Wang EMNLP 2024. "
        "No cierra C3.",
        "",
    ]
    return "\n".join(parts)


def main() -> None:
    (ROOT / "00-general-combinaciones.md").write_text(general_md(), encoding="utf-8")
    for c in COMBOS:
        d = ROOT / c["folder"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "flujo-y-logica.md").write_text(combo_md(c), encoding="utf-8")
        (d / "flujo.mmd").write_text(mermaid_for(c), encoding="utf-8")
    print("ok", len(COMBOS), "combinaciones en", ROOT)


if __name__ == "__main__":
    main()
