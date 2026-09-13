# Identity — control \(C_0\) (memoria TFC)

Técnica del catálogo S5: `identity`. Motor: `IdentityEngine`. Fachada:
`prototipo.compression.techniques.identity.IdentityTechnique`. Habla el
lenguaje de `contract.py` (`TechniqueInput` → `TechniqueOutput`, sellos
`s5_*`). **No comprime.**

No confundir con `prototipo.core.identity` (Null Objects del grafo S1–S7:
retriever, reducer, prompt builder, …). Aquel patrón mantiene el pipeline
armado cuando *un puerto* no aplica. Este módulo es la **rama experimental
sin reducción** que entra al compare.

---

## 1. Qué ES

Control \(C_0\): Null Object de *compresión*. Misma lista de chunks, mismo
texto concatenado, mismos tokens. El decorator la trata como cualquier otra
técnica; el motor no recorta, no reordena, no resume.

En el TFC el compare admite **≤ 3 ramas** sobre los *mismos* candidatos
(`generate_labeled_contexts`). Identity es la rama que deja el contexto
tal cual salió de S4. Las otras dos miden *qué se pierde o se gana* al
reducir.

Rol en la tabla de evaluación (Jha / PCToolkit): **baseline sin compresor**.
Las métricas de calidad, latencia y \(\Delta C = C_0 - C_{comp}\) se
reportan contra esta rama, no contra un “vacío”.

Familia de catálogo: `control` (no es `truncate` ni `prune`). Unidad:
`chunk`. Extractivo: `true` (no reescribe; el texto es el original).

---

## 2. Qué NO ES

No es una “técnica de paper de compresión”. No aparece como método en
LLMLingua, RECOMP, Selective Context ni CompAct. Es el **contrafactual
experimental**: *identity vs compressors*, el mismo protocolo que Jha et
al. 2024 (*Characterizing Prompt Compression…*) y PCToolkit (Zhang et al.):
varias políticas sobre el mismo contexto, más una condición sin reducir.

Tampoco es:

- el baseline de *producto* ElMisio (`truncate_chars`, 1200 caracteres);
- un stub que “todavía no comprime” (no hay warning de stub; la no-reducción
  *es* la especificación);
- LongRAG / contexto largo: mandar más texto es decisión de S3/S4, no de
  este motor.

Si el YAML de una cadena no la incluye, no “falta un paso de compresión”:
identity no es un eslabón obligatorio de la serie.

---

## 3. Por qué hace falta en ElMisio

Sin identity, `truncate_chars` y `pruning` no tienen contrafactual. El
producto hoy corta a 1200 caracteres a ciegas; el pruning borra spans. Si
el compare solo enfrenta tijera vs poda, no se sabe:

- si la respuesta peor viene de **comprimir de más** (se perdió sede,
  horario o requisito del PDF correcto);
- si ya S4 trajo ruido y *cualquier* reducción empeora;
- cuánto vale \(\Delta C\) (hace falta \(C_0\) = costo del prompt sin
  tijera).

El techo de cobertura es esta rama: todo el texto de los 5–7 chunks
recuperados. Calidad alta en evidencia, peor en ruido y
*lost-in-the-middle*. Las alertas S7 (`FAITHFULNESS_COLLAPSE`,
`LATENCY_10X`, …) se definen como delta **vs C0** del mismo `query_id`.

El compare canónico del TFC es precisamente \(C_0\) + lo que hace el
producto + la lib de C7 (p. ej. `identity`, `truncate_chars`,
`llmlingua2`). Tope 3; identity ocupa una ranura a propósito.

---

## 4. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto público | `TechniqueModule.compress(chunks, params, query) -> list[Chunk]` |
| Puerto interno | `IdentityEngine.apply(TechniqueInput) -> TechniqueOutput` |
| `requires_query` | `false` (query-agnostic; la pregunta se ignora) |
| `default_params` | `{}` (no hay presupuesto) |
| Familia `s5_family` | `control` |
| Unidad `s5_unit` | `chunk` |
| `s5_extractive` | `true` |
| `s5_backend` | `offline` |
| `s5_method` | `identity` (o el `method_id` del input) |

**Entrada.** `chunks` del `CandidateSet` (S4). `params` y `query` no
cambian el texto: C0 no es question-aware.

**Salida.** Clones de esos chunks. El texto concatenado
(`joined_text`, mismo join `\n\n` que el resto de S5) es **idéntico** al
de entrada (integridad byte-a-byte del contenido de cada `text`). Metadata
`s5_*` sellada. `warnings` vacía en el camino feliz; edge lista vacía →
un aviso (`identity: lista vacía…`), nunca warning de stub.

**Extras** (además de `family` / `unit` / `extractive` / `backend` /
`method_id` que pone `stamped`):

- `tokens_in` = `tokens_out` (mismo `count_tokens` ~4 chars que S2);
- `ratio` = `1.0`.

Inmutabilidad: el motor **no muta** los `Chunk` de entrada. Clona id,
texto, score y un `dict` nuevo de metadata. Quien reciba la lista de
salida puede sellar o anotar sin pisar el `CandidateSet` original (el
compare paralelo copia por rama; identity no debe romper esa copia).

---

## 5. Cómo se encadena

Dos modos, mismos candidatos:

**Paralelo (compare ≤ 3).** Cada id es una rama. Identity es *una* rama,
no un paso previo. Ejemplo: `["identity", "truncate_chars", "pruning"]`.
Las tres ven el mismo S4; solo cambia S5.

**Cadena YAML.** Un archivo en `compression/sequences/` es *una* rama del
compare (toda la serie cuenta como 1). El YAML **puede** empezar con
`identity` (noop explícito) o **no incluirla**. Las 16 cadenas actuales
no la ponen: no aporta reducción. Meterla al inicio no cambia el texto;
meterla al final tampoco, salvo el sello `s5_*` de control encima del
último paso (evitar: pisa familia/método de la técnica que sí comprimió).

Identity no depende de un paso anterior ni deja un estado que otra
técnica deba leer. Encadenar `identity → truncate` es equivalente a
`truncate` solo, con un sello extra en el medio que el último paso
sobrescribe.

---

## 6. Teoría ↔ código (`IdentityEngine.apply`)

| Paso teórico | Código (`engine.py`) |
|--------------|----------------------|
| 1. Ignorar query y params | `_ = (inp.query, inp.params)` — no se leen presupuestos |
| 2. Clonar sin alterar text ni orden | `clones = [clone_chunk(c) for c in inp.chunks]` |
| 3. `tokens_in == tokens_out`, ratio 1.0 | `count_tokens(inp.origin_text)` → extras |
| 4. Sellar `s5_*` control / chunk / extractive | `out.stamped(family=control, …)` |
| 5. Warnings vacíos (edge: lista vacía) | `warnings=[]` o aviso si `not inp.chunks` |

Invocación vía catálogo:

```python
from prototipo.compression.catalog import MethodCatalog

technique = MethodCatalog.from_file().build("identity")
out = technique.compress(chunks, {}, query=None)
```

---

## Diseño del motor (C0)

1. Ignorar query/params; clonar cada chunk; no tocar `inp.chunks`.
2. Medir tokens del concatenado de entrada; copiar a `tokens_out`.
3. Fijar `ratio=1.0`.
4. `stamped(...)` con familia `control`, unidad `chunk`, extractivo,
   backend offline.
5. Sin warnings de stub; aviso solo si la lista de entrada está vacía.

No hay rama `backend=library`. No hay pesos, Docker ni Groq.
