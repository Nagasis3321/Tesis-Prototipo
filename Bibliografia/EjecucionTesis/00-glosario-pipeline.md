# Glosario del pipeline experimental (S1–S7)

No son “versiones de software”. Son **etapas del flujo** del diagrama
`Bibliografia/Anteproyecto/diagramas/pipeline-rag-tokens.mmd`,
las mismas que el prototipo llama “puertos” (cajas negras con entrada/salida fijas).

```
S1 Entrada  →  S2 Tokens  →  S3 Índice (offline)
                    ↓
              S4 Recuperar chunks
                    ↓
              S5 Comprimir (lo que se compara)
                    ↓
              S6 Armar prompt + LLM
                    ↓
              S7 Evaluar (RAGAS, ARES, Likert, tokens)
```

| Etapa | Nombre llano | Qué entra | Qué sale | Ejemplo ElMisio |
|-------|----------------|-----------|----------|-----------------|
| **S1** | Recibir la pregunta | Lo que manda el front (`question`, historial) | `UserMessage` (texto + historial) | “¿Cuándo inscribo el DNI?” + 2 turnos previos |
| **S2** | Contar / cortar en tokens | Texto | Cantidad de tokens (costo) | BPE ≈ 45 000 tokens toda la KB |
| **S3** | Preparar la base (offline, no en cada chat) | PDFs | Chunks + embeddings + FAISS | Split por párrafos, MiniLM, índice |
| **S4** | Buscar en la KB | La pregunta | 5–7 fragmentos candidatos | BM25 + FAISS de ElMisio |
| **S5** | **Reducir tokens** (el corazón del TFC) | Esos fragmentos (+ a veces la pregunta) | Contexto más corto | Truncar, resumir, LLMLingua, re-rank |
| **S6** | Preguntar al LLM | Mensaje + historial + contexto S5 + plantilla | Respuesta + tokens + latencia | Groq Llama |
| **S7** | Medir si sirvió | Pregunta, contexto, respuesta | Métricas y votos | RAGAS, ARES, Likert 1–5 |

**S2 no es una rama del experimento.** Cómo se tokeniza y qué tokenizer usa Groq/Llama se investiga en el **marco teórico** (unidad de costo). Lo que se compara es **S5**. Detalle: [`C1-marco/alcance-marco-vs-experimento.md`](C1-marco/alcance-marco-vs-experimento.md).

**C3 “Familias S5 → puerto”** significa: cada *familia* del marco teórico (summarization, pruning, re-ranking, xRAG, long context, LLMLingua) se enchufa en **un enchufe de software** (`ContextReducer`, `Reranker`, etc.) sin reescribir S1 ni S6.

El **documento de selección** (eso es lo que falta en C3) no es el mapa de enchufes. Es la decisión: *esta técnica entra al experimento ElMisio / esta se descarta y por qué* (p. ej. xRAG pide acceso al modelo; Groq es caja negra → descarte o matiz).

## C4 — DataSet versionado (con los 8 PDFs que ya tenés)

No hace falta “conseguir” los documentos. La Tabla 1 ya lista ATM, BEEG, Madariaga, Posadas, Policía, EMSA, RENAPER, Salud (~33 481 palabras, ~45 000 tokens).

**Versionar** = congelar *esa* foto para que un resultado de tesis sea reproducible:

1. Copia o lista con **hash/fecha** de los 8 PDFs usados en los experimentos (si Silicon actualiza la KB, el experimento no se mueve).
2. El **mismo set de preguntas** (queries) contra esa foto.
3. No mezclar PDFs de producción que cambien a mitad de C9.

El código de producto (`base_conocimiento_resumido/`) puede seguir vivo; el set experimental es un snapshot.

## C6 — “no replica retrieval en el compare”

El prototipo ya puede: tomar un mensaje, aplicar hasta 3 técnicas, llamar al LLM, armar la ficha ciega.

Lo que **aún no hace** el flujo `compare`: ir a buscar solo a ElMisio (BM25+FAISS) a partir de la pregunta. Hoy los `candidates` se **pasan a mano** (o quedan vacíos). Entonces estarías comparando compresores sobre texto que vos le diste, no sobre lo que ElMisio recuperaría para esa consulta.

**Qué se necesita:** una sola pasada S4 (`elmisio_hybrid`) → el mismo `CandidateSet` a las 3 ramas S5 → S6. Sin eso, C6 no “replica ElMisio”; replica solo el tramo comprimir+generar.
