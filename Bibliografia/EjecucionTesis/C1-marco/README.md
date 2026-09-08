# C1 — Marco de ejecución (ampliado)

Esta carpeta **no reescribe** el Anteproyecto ni cierra C1 en `shared/seguimiento`. Es el **fundamento operativo** del TFC: papers, surveys, repositorios, bibliotecas, frameworks, tesis y trabajos similares, mapeados al pipeline S1–S7 y a ElMisio (8 PDFs, ~45 000 tokens, Groq API, FAISS+BM25).

**Alcance:** la tesis es de **compresión de contexto (S5)**. Tokenización, RAG, ventana de contexto y KV-cache se investigan **solo como marco teórico**. Ver [`alcance-marco-vs-experimento.md`](alcance-marco-vs-experimento.md).

Autores: Isaac Terleski y Mauricio Velázquez. TFC Ingeniería Informática, UGD.

## Lectura mínima

| Orden | Archivo | Para qué |
|-------|---------|----------|
| 1 | [`../00-glosario-pipeline.md`](../00-glosario-pipeline.md) | S1–S7, C3, C4, C6 |
| 2 | [`alcance-marco-vs-experimento.md`](alcance-marco-vs-experimento.md) | S5 = experimento; tokenización y el resto = marco teórico |
| 3 | [`mapa-al-prototipo.md`](mapa-al-prototipo.md) | No mezclar re-ranking con xRAG ni RAPTOR (S3) con LLMLingua (S5) |
| 4 | [`nucleo-reduccion.md`](nucleo-reduccion.md) | 12 trabajos del eje reducción: qué es / qué NO es |
| 5 | [`catalogo.md`](catalogo.md) | **221 citas distintas** agrupadas por familia |
| 6 | [`tesis-y-trabajos-similares.md`](tesis-y-trabajos-similares.md) | **Similar = comparar compresores** en un dataset (Jha, PCToolkit, LongBench), no chatbots RAG |
| 7 | [`huecos-bibliografia.md`](huecos-bibliografia.md) | Qué falta de verdad (fichas + TFC hermano) vs volumen ya cubierto |
| 8 | [`checklist-verificacion.md`](checklist-verificacion.md) | URL canónica antes de citar en el informe |

Machine-readable: [`catalogo.yaml`](catalogo.yaml) (`total: 221`). Regenerar: `py -3 _gen_catalogo.py` y `py -3 _gen_catalogo_md.py`. Software con HEAD 200: [`../C2-frameworks/catalogo-software.yaml`](../C2-frameworks/catalogo-software.yaml) (65 ítems).

Las **fichas largas** siguen en `../../Anteproyecto/documentacion/{key}.md`. No duplicarlas.

## Qué hay en el catálogo (2026-08-15)

| Tipo | N | Rol |
|------|---|-----|
| Papers + preprints + surveys + libro | 128 | Evidencia científica (ACL/ICLR/NeurIPS/SIGIR/KDD y arXiv) |
| Repos / bibliotecas / frameworks / SDK / benchmarks-código | 64 | Artefactos de implementación (C2) |
| Tesis / TFC / paper aplicado | 29 | Aplicaciones RAG (no son el experimento S5) |
| **Total ids únicos** | **221** | Una cita = un `id` |

Criterio de conteo: un **paper** y su **repo oficial** son dos citas (ciencia vs código). Las 45 keys ya citadas en los `.bib` del Anteproyecto quedan marcadas `ya_en_anteproyecto: true`; el resto es expansión de C1.

## Qué no es esta carpeta

- No es el PDF del Anteproyecto.
- No es la tabla de inclusión/descarte de bibliotecas (**C2**).
- No es la decisión “entra / no entra al experimento ElMisio” (**C3**).
- No es el protocolo experimental (**C5**).
- No marca C1 como “hecho” en seguimiento (siguen faltando fichas de keys del PDF original).

## Relación con el prototipo

El código tiene puertos S1–S7 y un catálogo YAML de métodos (varios *stubs*). El marco dice *qué familia* es cada cita; el prototipo dice *en qué enchufe* entra. Ver [`../../../prototipo/README.md`](../../../prototipo/README.md).
