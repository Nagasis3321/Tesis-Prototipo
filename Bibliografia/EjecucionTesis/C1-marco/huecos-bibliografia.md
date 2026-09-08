# Qué falta en la bibliografía (C1)

El mapa **no está corto de papers**. Hay más de 200 ids en [`catalogo.yaml`](catalogo.yaml). Lo que falta es de otra clase: **fichas**, **uso correcto en el informe**, y **un TFC hermano que no existe**.

C1 sigue `en_progreso` en `shared/seguimiento/pendiente.yaml`. Este archivo no lo cierra.

---

## 1. Lo que ya alcanza (no hace falta “100 papers más”)

| Rol | Qué hay | Alcance |
|-----|---------|---------|
| Núcleo S5 | LLMLingua, LongLLMLingua, LLMLingua-2, RECOMP, Selective Context, CompAct, EXIT, AttnComp | Técnicas que el TFC puede citar o adaptar |
| Estudios comparativos | Jha 2024, Zhang/Li empirical, PCToolkit, Wang EMNLP 2024, Fei NeurIPS 2025 | Plantilla de tabla técnica × métrica |
| Surveys | Li NAACL 2025 (prompt compression), Verma 2024 (compresión contextual RAG), Gao (RAG general) | Marco teórico |
| Aplicaciones RAG | ~29 tesis/TFC (UGR, INDECOPI, Nachabot, UBA, UPM, …) | Dominio institucional; **no** son el experimento |
| Tokenización | Sennrich, SentencePiece, tiktoken | Suficiente para el **marco**; no hay capítulo experimental de tokenizers |

Lista de similares (criterio: comparar compresores): [`tesis-y-trabajos-similares.md`](tesis-y-trabajos-similares.md).

---

## 2. Hueco real n.º 1 — fichas del PDF original

Criterio de cierre C1: mapa estable **y** fichas de las keys ya citadas. Faltan (prioridad S5 / RAG / eval):

| Key | Por qué importa |
|-----|-----------------|
| `jiang2023llmlingua` | Núcleo; el PDF original lo usó mal (no es “pruning por coseno”) |
| `xu2024recomp` | Núcleo summarization extractiva/abstractiva |
| `cheng2024xrag` | Contraste: *soft*; Groq no lo admite |
| `es2024ragas` | Instrumento S7 |
| `lewis2020retrieval` | Definición RAG |
| `liu2024lost` | Motiva comprimir / reordenar |
| `humeau2020poly`, `jiang2024longrag`, `gao2023ragsurvey` | Corregir etiquetas del PDF |

Fundacionales sin ficha (menos urgentes; hay *similares* ya fichados): Vaswani, Sennrich, FAISS, PaLM.

Detalle: [`nucleo-reduccion.md`](nucleo-reduccion.md) § huecos.

---

## 3. Hueco real n.º 2 — no hay TFC que haga *este* experimento

Se buscaron tesis de grado/máster cuyo **objeto** sea: mismo dataset × varias técnicas S5 (truncate vs LLMLingua vs RECOMP vs pruning) × tabla de calidad/tokens.

**No aparece.** Hay muchos chatbots RAG institucionales; ninguno aísla la compresión de contexto como variable. Ese triplete (KB trámites ElMisio + CandidateSet fijo + Likert ciego sobre Groq) es el hueco que cubre el TFC.

Más tesis RAG de ayuntamiento **no** cierran ese hueco.

---

## 4. Sí se puede (y se consiguió) más material *similar*

Citas comparativas que no estaban y ahora sí (alta prioridad S5):

| Id | Qué aporta |
|----|------------|
| `wang2024bestrag` | EMNLP 2024: RECOMP vs LongLLMLingua en NQ/TriviaQA/HotpotQA |
| `verma2024contextualsurvey` | Survey de compresión **contextual en RAG** (no el survey RAG de Gao) |
| `luo2025attncomp` | Findings EMNLP 2025: tabla vs RECOMP, CompAct, LongLLMLingua, EXIT, Provence |
| `yun2026itercomp` | ACL 2026: tabla vs LLMLingua familia, RECOMP, Selective Context (multi-hop) |
| `repo_selective_context` | Código oficial del baseline de Jha / PCToolkit |

Si se sigue ampliando (opcional, rendimiento decreciente): Provence (Chirkova et al.), papers 2026 de un solo método con tabla vs baselines. No sustituyen las fichas del §2.

Repos útiles ya catalogados: PCToolkit, Microsoft LLMLingua, HuggingFace RECOMP.

---

## 5. Lo que *no* hay que inflar

- **Tokenización experimental:** el alcance lo deja en marco ([`alcance-marco-vs-experimento.md`](alcance-marco-vs-experimento.md)).
- **KV-cache / H2O / SnapKV:** contraste teórico; Groq no expone KV.
- **Soft compression (xRAG, ICAE, Gist):** se cita para decir por qué **no** entra al `compare`.
- **Chatbots RAG “parecidos”:** producto, no réplica.

---

## Lectura para cerrar el uso (no el volumen)

1. Fichas de LLMLingua-1, RECOMP, RAGAS, Lewis RAG, Lost-in-the-middle.  
2. Capítulo de relacionados con Jha + Wang + PCToolkit + LongLLMLingua/RECOMP.  
3. Protocolo fino de métricas: **C5**, no más papers de RAGAS.
