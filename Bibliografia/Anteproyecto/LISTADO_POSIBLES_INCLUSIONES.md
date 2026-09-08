# Listado detallado — posibles inclusiones (AnteProyecto)

> **Primero leé:** [`TRABAJOS_SIMILARES.md`](TRABAJOS_SIMILARES.md) — ahí está el emparejamiento **existente → trabajo similar** que pidió el director (“duplicar referencias”).

Guía operativa para **decidir** qué referencias adicionales incorporar al AnteProyecto *Comparación de estrategias de reducción de tokens en ChatBots basados en LLM con RAG* (caso **ElMisio**).

Cada fila enlaza a su **ficha de documentación** (verificación, conceptos, explicación, sección exacta, función). BibTeX: [`referencias_adicionales.bib`](referencias_adicionales.bib) + [`referencias_similares.bib`](referencias_similares.bib). Mapa: [`mapa_relevancia.md`](mapa_relevancia.md).

**Cómo usar este listado**

1. Abrí el hipervínculo de la ficha.
2. Verificá existencia con el checklist (ACL / OpenReview / arXiv / DOI).
3. Leé “qué es / qué NO es” y los conceptos previos.
4. Contrastá la sección de inclusión con `main.tex`.
5. Decidí: Incluir / Incluir con matiz / Opcional.

---



## Leyenda


| Columna                  | Significado                                             |
| ------------------------ | ------------------------------------------------------- |
| **Sección AnteProyecto** | Dónde iría en `main.tex` (números del documento actual) |
| **Complementa**          | Qué idea o cita ya existente refuerza o corrige         |
| **Función**              | Rol argumentativo breve                                 |
| **Decisión**             | Recomendación de la ficha                               |
| **Estado**               | Peer-reviewed vs preprint                               |


---



## A. Retrieval, embeddings y re-ranking


| Key                   | Documentación                                                                                                                                                                                           | Sección AnteProyecto                                         | Complementa                                            | Función                                                                | Decisión              | Estado                     |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ | ------------------------------------------------------ | ---------------------------------------------------------------------- | --------------------- | -------------------------- |
| `karpukhin2020dpr`    | [ficha](documentacion/karpukhin2020dpr.md) · [ACL](https://aclanthology.org/2020.emnlp-main.550/) · [PDF](https://aclanthology.org/2020.emnlp-main.550.pdf) · [arXiv](https://arxiv.org/abs/2004.04906) | **§5.3** RAG (arquitectura / indexación); **§6** FAISS       | `lewis2020retrieval`, `johnson2019billion`             | Fundamentar *dense retrieval* dual-encoder detrás del índice vectorial | **Incluir**           | Peer-reviewed (EMNLP 2020) |
| `reimers2019sentence` | [ficha](documentacion/reimers2019sentence.md) · [ACL](https://aclanthology.org/D19-1410/) · [PDF](https://aclanthology.org/D19-1410.pdf)                                                                | **§5.4** Semantic Pruning; **§6** embeddings                 | Similaridad coseno del pruning; stack práctico         | Base de embeddings oracionales para poda semántica y retrieval         | **Incluir**           | Peer-reviewed (EMNLP 2019) |
| `wang2022e5`          | [ficha](documentacion/wang2022e5.md) · [arXiv](https://arxiv.org/abs/2212.03533)                                                                                                                        | **§6** / **§5.3** embeddings de recuperación                 | Alternativa moderna a SBERT; FAISS                     | Justificar familia E5 como encoder de retrieval de alto rendimiento    | **Incluir con matiz** | Preprint (muy citado)      |
| `khattab2020colbert`  | [ficha](documentacion/khattab2020colbert.md) · [ACM](https://dl.acm.org/doi/10.1145/3397271.3401075) · [DOI](https://doi.org/10.1145/3397271.3401075)                                                   | **§5.4** re-ranking / late interaction                       | `humeau2020poly`; **no** confundir con `cheng2024xrag` | Alternativa eficiente a cross-encoders para reordenar chunks           | **Incluir con matiz** | Peer-reviewed (SIGIR 2020) |
| `nogueira2019passage` | [ficha](documentacion/nogueira2019passage.md) · [arXiv](https://arxiv.org/abs/1901.04085)                                                                                                               | **§5.4** (el bullet que hoy llama “xRAG” a un cross-encoder) | Corregir etiqueta xRAG vs re-ranking; `humeau2020poly` | Referencia canónica de *passage re-ranking* con BERT (cross-encoder)   | **Incluir con matiz** | Preprint arXiv             |


---



## B. Línea histórica y arquitectura RAG


| Key                | Documentación                                                                                                                                            | Sección AnteProyecto                | Complementa                           | Función                                                                     | Decisión              | Estado                     |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------- | ------------------------------------- | --------------------------------------------------------------------------- | --------------------- | -------------------------- |
| `guu2020realm`     | [ficha](documentacion/guu2020realm.md) · [PMLR](https://proceedings.mlr.press/v119/guu20a.html)                                                          | **§5.3** fundamentos RAG            | Precursor de `lewis2020retrieval`     | Anclar la línea histórica retrieval + LM                                    | **Incluir**           | Peer-reviewed (ICML 2020)  |
| `izacard2021fid`   | [ficha](documentacion/izacard2021fid.md) · [ACL](https://aclanthology.org/2021.eacl-main.74/) · [PDF](https://aclanthology.org/2021.eacl-main.74.pdf)    | **§5.3** arquitectura (contraste)   | `lewis2020retrieval`                  | Explicar Fusion-in-Decoder vs prepend simple; **no** es reducción de tokens | **Incluir con matiz** | Peer-reviewed (EACL 2021)  |
| `ram2023incontext` | [ficha](documentacion/ram2023incontext.md) · [ACL/TACL](https://aclanthology.org/2023.tacl-1.75/) · [DOI](https://doi.org/10.1162/tacl_a_00605)          | **§5.3** + **§6** prototipo vía API | Justifica RAG sin fine-tuning del LLM | Formalizar RALM *in-context* (prepend)                                      | **Incluir**           | Peer-reviewed (TACL 2023)  |
| `shi2024replug`    | [ficha](documentacion/shi2024replug.md) · [ACL](https://aclanthology.org/2024.naacl-long.463/) · [PDF](https://aclanthology.org/2024.naacl-long.463.pdf) | **§6** Groq/OpenAI como caja negra  | `ram2023incontext`, LangChain         | RAG sobre LLM black-box (mismo patrón del prototipo)                        | **Incluir**           | Peer-reviewed (NAACL 2024) |


---



## C. Compresión / reducción de contexto (núcleo del TFC)


| Key                      | Documentación                                                                                                                                                                                           | Sección AnteProyecto                                        | Complementa                                    | Función                                                                        | Decisión    | Estado                            |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- | ---------------------------------------------- | ------------------------------------------------------------------------------ | ----------- | --------------------------------- |
| `li2023selective`        | [ficha](documentacion/li2023selective.md) · [ACL](https://aclanthology.org/2023.emnlp-main.391/) · [PDF](https://aclanthology.org/2023.emnlp-main.391.pdf)                                              | **§5.4** Semantic Pruning / poda; objetivos de relevamiento | `jiang2023llmlingua`, pruning del texto        | Técnica de compresión por autoinformación (Selective Context)                  | **Incluir** | Peer-reviewed (EMNLP 2023)        |
| `jiang2024longllmlingua` | [ficha](documentacion/jiang2024longllmlingua.md) · [ACL](https://aclanthology.org/2024.acl-long.91/) · [PDF](https://aclanthology.org/2024.acl-long.91.pdf) · [arXiv](https://arxiv.org/abs/2310.06839) | **§5.4** estrategias; **§1** costo/latencia                 | Extiende `jiang2023llmlingua`; `liu2024lost`   | Compresión *question-aware* en contextos largos (**prioridad máxima** del set) | **Incluir** | Peer-reviewed (ACL 2024)          |
| `pan2024llmlingua2`      | [ficha](documentacion/pan2024llmlingua2.md) · [ACL](https://aclanthology.org/2024.findings-acl.57/) · [PDF](https://aclanthology.org/2024.findings-acl.57.pdf)                                          | **§5.4** + **§6** módulo plug-and-play                      | Familia LLMLingua; contraste con LongLLMLingua | Compresión extractiva *task-agnostic*, baja latencia                           | **Incluir** | Peer-reviewed (Findings ACL 2024) |
| `sarthi2024raptor`       | [ficha](documentacion/sarthi2024raptor.md) · [OpenReview](https://openreview.net/forum?id=4wRj9kQjai)                                                                                                   | **§5.3** chunking; **§5.4** Summarization; DataSet          | Summarization del texto; PDFs largos ElMisio   | Resumen jerárquico (árbol) como condensación de conocimiento                   | **Incluir** | Peer-reviewed (ICLR 2024)         |


---



## D. RAG adaptativo / correctivo (ahorro selectivo de tokens)


| Key                 | Documentación                                                                                                                                                | Sección AnteProyecto                      | Complementa                                       | Función                                                        | Decisión              | Estado                     |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------- | ------------------------------------------------- | -------------------------------------------------------------- | --------------------- | -------------------------- |
| `asai2024selfrag`   | [ficha](documentacion/asai2024selfrag.md) · [OpenReview](https://openreview.net/forum?id=hSyW5go0v8)                                                         | **§5.4** / enfoque TFC (adaptabilidad)    | `lewis2020retrieval`; no exige copiar fine-tuning | Recuperar solo cuando hace falta + crítica de evidencia        | **Incluir con matiz** | Peer-reviewed (ICLR 2024)  |
| `yan2024crag`       | [ficha](documentacion/yan2024crag.md) · [arXiv](https://arxiv.org/abs/2401.15884)                                                                            | **§5.4** filtrado de contexto irrelevante | Semantic Pruning; corrección de retrieval         | Corrective RAG: evaluar y corregir lo recuperado               | **Incluir con matiz** | **Preprint**               |
| `jeong2024adaptive` | [ficha](documentacion/jeong2024adaptive.md) · [ACL](https://aclanthology.org/2024.naacl-long.389/) · [PDF](https://aclanthology.org/2024.naacl-long.389.pdf) | **§5.4** + metodología experimental       | Ahorro en consultas simples de trámites           | Routing por complejidad: no-retrieval / RAG simple / iterativo | **Incluir**           | Peer-reviewed (NAACL 2024) |


---



## E. Chunking / indexación


| Key               | Documentación                                                                         | Sección AnteProyecto                                   | Complementa                                 | Función                                                    | Decisión                         | Estado                 |
| ----------------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------ | ------------------------------------------- | ---------------------------------------------------------- | -------------------------------- | ---------------------- |
| `gunther2024late` | [ficha](documentacion/gunther2024late.md) · [arXiv](https://arxiv.org/abs/2409.04701) | **§5.3** *Fase de Indexación: Segmentación (Chunking)* | `liu2023chunking` (si se mantiene); DataSet | Late Chunking: embeddings de chunk con contexto documental | **Incluir con matiz** / Opcional | **Preprint** (Jina AI) |


---



## F. Evaluación y contexto largo


| Key                  | Documentación                                                                                                                                               | Sección AnteProyecto                          | Complementa                                                               | Función                                                      | Decisión                        | Estado                     |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------ | ------------------------------- | -------------------------- |
| `saadfalcon2024ares` | [ficha](documentacion/saadfalcon2024ares.md) · [ACL](https://aclanthology.org/2024.naacl-long.20/) · [PDF](https://aclanthology.org/2024.naacl-long.20.pdf) | **§5.5** Evaluación metrológica; **§6** fases | `es2024ragas`                                                             | Framework ARES como complemento/alternativa a RAGAS          | **Incluir**                     | Peer-reviewed (NAACL 2024) |
| `zhang2020bertscore` | [ficha](documentacion/zhang2020bertscore.md) · [OpenReview](https://openreview.net/forum?id=SkeHuCVFDr)                                                     | **§5.5** métricas de calidad de generación    | Complemento semántico a RAGAS; no reemplaza faithfulness                  | BERTScore para comparar respuestas comprimidas vs baseline   | **Incluir**                     | Peer-reviewed (ICLR 2020)  |
| `press2022alibi`     | [ficha](documentacion/press2022alibi.md) · [OpenReview](https://openreview.net/forum?id=R8sQPpGCv0)                                                         | **§5.2** Ventana de Contexto                  | **Unifica/reemplaza** `press2021train` del `main.tex`; `jiang2024longrag` | ALiBi y extrapolación de longitud; costo de contextos largos | **Incluir** (preferir esta key) | Peer-reviewed (ICLR 2022)  |


---



## Índice alfabético de fichas (hipervínculos locales)

1. [asai2024selfrag](documentacion/asai2024selfrag.md)
2. [guu2020realm](documentacion/guu2020realm.md)
3. [gunther2024late](documentacion/gunther2024late.md)
4. [izacard2021fid](documentacion/izacard2021fid.md)
5. [jeong2024adaptive](documentacion/jeong2024adaptive.md)
6. [jiang2024longllmlingua](documentacion/jiang2024longllmlingua.md)
7. [karpukhin2020dpr](documentacion/karpukhin2020dpr.md)
8. [khattab2020colbert](documentacion/khattab2020colbert.md)
9. [li2023selective](documentacion/li2023selective.md)
10. [nogueira2019passage](documentacion/nogueira2019passage.md)
11. [pan2024llmlingua2](documentacion/pan2024llmlingua2.md)
12. [press2022alibi](documentacion/press2022alibi.md)
13. [ram2023incontext](documentacion/ram2023incontext.md)
14. [reimers2019sentence](documentacion/reimers2019sentence.md)
15. [saadfalcon2024ares](documentacion/saadfalcon2024ares.md)
16. [sarthi2024raptor](documentacion/sarthi2024raptor.md)
17. [shi2024replug](documentacion/shi2024replug.md)
18. [wang2022e5](documentacion/wang2022e5.md)
19. [yan2024crag](documentacion/yan2024crag.md)
20. [zhang2020bertscore](documentacion/zhang2020bertscore.md)

---



## Contenido mínimo de cada ficha

En `documentacion/{key}.md` encontrarás siempre:

1. Identificación + checklist para **verificar que existe**
2. Definición precisa (**qué es / qué NO es**)
3. **Conceptos previos** necesarios
4. **Explicación detallada** del trabajo
5. **Dónde incluirlo** en el AnteProyecto + texto sugerido con `\cite{...}`
6. **Función** argumentativa
7. Relación con **ElMisio** y reducción de tokens
8. Matices, riesgos y **decisión**

---



## Prioridad sugerida de lectura (para el director / autores)

**Primera oleada (núcleo del aporte):**  
`jiang2024longllmlingua` → `pan2024llmlingua2` → `li2023selective` → `reimers2019sentence` → `karpukhin2020dpr` → `ram2023incontext` → `shi2024replug` → `saadfalcon2024ares` → `press2022alibi`

**Segunda oleada (marco y variantes):**  
`guu2020realm` → `sarthi2024raptor` → `jeong2024adaptive` → `asai2024selfrag` → `khattab2020colbert` → `nogueira2019passage` → `zhang2020bertscore` → `izacard2021fid`

**Con matiz preprint / opcional:**  
`yan2024crag` · `wang2022e5` · `gunther2024late`

---



## Nota sobre inconsistencias detectadas en `main.tex`

Al usar estas fichas, conviene corregir en el documento:


| En `main.tex` hoy                        | Problema                                                                     | Acción sugerida                                                                                    |
| ---------------------------------------- | ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Bullet “xRAG” = Cross-Encoder Re-Ranking | El paper `cheng2024xrag` es **compresión extrema a un token**, no re-ranking | Separar: re-ranking (`nogueira2019passage` / `khattab2020colbert` / `humeau2020poly`) vs xRAG real |
| `press2021train`                         | Versión arXiv                                                                | Preferir `press2022alibi` (ICLR 2022)                                                              |
| `long2023longrag` vs `jiang2024longrag`  | Keys/autores distintos en biblio pegada vs texto                             | Unificar con la ficha LongRAG del set original del proyecto                                        |


