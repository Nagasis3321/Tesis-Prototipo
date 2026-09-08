# Combinaciones candidatas (ElMisio)

Ocho recetas concretas (las que ya se pueden cablear o están a un YAML). El mapa completo — **6 solas + 16 cadenas + cascadas**, con tokens/calidad/tiempo — está en [`analisis-opciones-s5.md`](analisis-opciones-s5.md).
Ningún párrafo de hipótesis es un resultado: no hay medición hasta que los
stubs compriman y C6 pase por S4 real.

Recordatorio (detalle en el [README](README.md)):

- **Paralelo** = lista de 1..3 ids en `generate_labeled_contexts`. Cada id ve
  *los mismos* candidatos (copia por hilo). Tope 3.
- **Cadena** = un YAML en `compression/sequences/` cuyo `name` = filename.
  Pasos en serie. En el compare, **toda la cadena es 1 rama**.
- **C6** no aparece como combinación: es “recuperar ElMisio una vez y *después*
  forkar estas ramas”. Hoy los `candidates` se inventan a mano.

Hipótesis de fondo (KB Tabla 1: ~33 481 palabras, ~45 000 tokens; S4 típico
5–7 fragmentos; producto trunca a 1200 caracteres):

> En ElMisio el costo no está en “toda la KB en el prompt”, sino en cuánto de
> esos 5–7 chunks sobrevive a S5. Truncar a 1200 chars es barato y ciego;
> re-rankear y *después* cortar debería tirar menos trámites ajenos; LLMLingua-2
> apunta a ~400 tokens query-aware. Calidad = no perder sede, horario ni
> requisito del PDF correcto.

---

## 1. Control vs baseline vs LLMLingua-2 — **paralelo**

El compare canónico del TFC: \(C_0\), lo que hace el producto, y la lib de C7.

| Rama | Id |
|------|-----|
| A | `identity` |
| B | `truncate_chars` (`max_chars=1200`) |
| C | `llmlingua2` (`target_tokens=400`) |

**Cómo se expresa hoy**

```python
from prototipo.generation import generate_labeled_contexts

bundle = generate_labeled_contexts(
    {"question": "¿cuándo inscribo el DNI?", "history": []},
    ["identity", "truncate_chars", "llmlingua2"],
    candidates=[{"id": "1", "text": "...fragmentos S4..."}],
)
```

Equivalente HTTP: `POST /experiment/compare` con
`"techniques": ["identity", "truncate_chars", "llmlingua2"]`.

**Hipótesis (no resultado).** `identity` mandará más tokens (todos los chunks)
y debería conservar más detalle, a costa de latencia/precio y de ruido si S4
metió un PDF de otro organismo. `truncate_chars` recortará a ~1200 caracteres
del *inicio* del contexto concatenado: si el dato del DNI está al final del
chunk, se pierde. `llmlingua2` apuntaría a ~400 tokens privilegiando la
pregunta; en trámites cortos y léxico repetido debería acercarse a la calidad
de identity con menos prompt. Hoy las tres ramas son stubs: la hipótesis no
se puede falsar.

---

## 2. Control vs truncate vs pruning — **paralelo**

Misma estructura que (1), cambiando la tercera familia (nodo PRU del diagrama).

| Rama | Id |
|------|-----|
| A | `identity` |
| B | `truncate_chars` |
| C | `pruning` (`keep_ratio=0.5`) |

**Cómo se expresa hoy**

```python
generate_labeled_contexts(
    pregunta,
    ["identity", "truncate_chars", "pruning"],
    candidates=candidatos,
)
```

**Hipótesis (no resultado).** El pruning al 50 % debería bajar tokens de forma
más “semántica” que el corte ciego a 1200 chars: en PDFs ElMisio hay
boilerplate (“el interesado deberá presentar…”) que un selector puede tirar
sin tocar la fecha de inscripción. Si el modelo de importancia se equivoca,
puede borrar exactamente el número de mesa o el horario. Frente a identity,
esperable: menos tokens, calidad igual o un poco peor en preguntas factoides.

---

## 3. Control vs summarization vs LLMLingua-2 — **paralelo**

Dos compresores *query-aware* abstractivo vs extractivo-token, más \(C_0\).

| Rama | Id |
|------|-----|
| A | `identity` |
| B | `summarization` (`max_tokens=256`) |
| C | `llmlingua2` (`target_tokens=400`) |

**Cómo se expresa hoy**

```python
generate_labeled_contexts(
    pregunta,
    ["identity", "summarization", "llmlingua2"],
    candidates=candidatos,
)
```

**Hipótesis (no resultado).** Summarization (RECOMP/BART) comprimiría más
agresivo (~256 tokens) y reescribiría; en ElMisio eso es riesgoso: un resumen
puede fundir “turno web” con “turno presencial” de dos PDFs distintos
(RENAPER vs municipio). LLMLingua-2, al borrar tokens y no parafrasear,
debería alucinar menos requisitos. Identity sigue siendo el techo de
cobertura. Útil para argumentar *por qué* el TFC privilegia compresión de
prompts sobre abstractive si la calidad Likert/RAGAS de B cae.

---

## 4. Cadena ya cableada: rerank luego truncate — **cadena**

La única secuencia que existe en disco.

| | |
|---|---|
| Ids | `rerank` → `truncate_chars` |
| Archivo | `prototipo/compression/sequences/rerank_then_truncate.yaml` |
| `name` | `rerank_then_truncate` (debe = filename) |
| Params | `top_n: 5`, luego `max_chars: 800` |

**Cómo se expresa hoy**

```python
from prototipo.compression import run_compression_sequence

reduced = run_compression_sequence(
    "rerank_then_truncate",
    user_message=pregunta,
    candidates=candidatos,
)
```

O como **una** rama del compare (las otras dos libres):

```python
generate_labeled_contexts(
    pregunta,
    ["identity", "truncate_chars", "rerank_then_truncate"],
    candidates=candidatos,
)
```

Eso **no** es “5 técnicas”: son 3 ramas; la tercera internamente hace 2 pasos.
Tampoco es C6: si `candidates` son de juguete, el rerank reordena juguetes.

**Hipótesis (no resultado).** Reordenar por relevancia y *después* cortar a
800 chars debería conservar mejor el trámite pedido que el truncate a 1200
sobre el orden BM25+FAISS. Tokens: algo menos que el baseline (800 vs 1200
chars) si el stub realmente truncara. Si el cross-encoder no existe (stub),
el `top_n=5` no cambia nada y la cadena colapsa a “truncate más corto”.

---

## 5. Tres baselines de producto en paralelo, una de ellas es la cadena — **paralelo** (rama-cadena)

Es la (4) vista como experimento comparativo, no como receta suelta. Sirve
para no confundir C6: acá se comparan *políticas S5*, no se discute S4.

| Rama | Id | Tipo interno |
|------|-----|----------------|
| A | `identity` | método |
| B | `truncate_chars` | método (ElMisio hoy) |
| C | `rerank_then_truncate` | **secuencia YAML** |

**Cómo se expresa hoy** — igual que el segundo snippet de (4).

**Hipótesis (no resultado).** B vs C aísla el valor del rerank *manteniendo*
la idea de recorte por caracteres. Si C gana en Likert/RAGAS con menos o
igual tokens, el TFC puede decir: “ElMisio ya trunca; le faltaba ordenar
antes de cortar”. A sigue siendo el techo. Si C ≈ B, el rerank no justifica
latencia extra en este dominio.

---

## 6. Rerank luego LLMLingua-2 — **cadena** (YAML a crear)

Candidata C7. Hay un YAML de *pipeline* de ejemplo
(`experiments/configs/rerank_then_llmlingua2.example.yaml`); **no** es una
secuencia de `compression/sequences/`. Para el módulo de técnicas hay que
crear el archivo de cadena (ver [receta](receta-nueva-combinacion.md)).

| | |
|---|---|
| Ids | `rerank` → `llmlingua2` |
| Archivo propuesto | `compression/sequences/rerank_then_llmlingua2.yaml` |
| `name` | `rerank_then_llmlingua2` |
| Params tentativos | `top_n: 7`, luego `target_tokens: 400` |

**Cómo se expresaría** (hoy el archivo de secuencia **no existe**):

```yaml
# prototipo/compression/sequences/rerank_then_llmlingua2.yaml
name: rerank_then_llmlingua2
description: Re-rank query-aware y después LLMLingua-2.
steps:
  - method: rerank
    params:
      top_n: 7
  - method: llmlingua2
    params:
      target_tokens: 400
```

```python
run_compression_sequence("rerank_then_llmlingua2", pregunta, candidatos)
# o en compare:
generate_labeled_contexts(
    pregunta,
    ["identity", "truncate_chars", "rerank_then_llmlingua2"],
    candidates=candidatos,
)
```

El config `experiments/configs/rerank_then_llmlingua2.example.yaml` es otra
capa (retriever + decorators de pipeline + Groq). No lo uses como
`technique_id` del compare.

**Hipótesis (no resultado).** Filtrar a 7 chunks relevantes y comprimir a ~400
tokens debería ser el mejor compromiso tokens/calidad del set: menos basura
para el compressor, menos chance de que LLMLingua borre el único párrafo
útil porque un PDF ajeno “ganó” el presupuesto. Latencia S5 peor (rerank +
compress). Calidad: cerca de identity en preguntas de un solo organismo;
peor si hacen falta dos PDFs a la vez (el `top_n` o el compressor tiran uno).

---

## 7. Rerank luego pruning — **cadena** (YAML a crear)

Misma idea que (6) con la familia pruning en vez de LLMLingua-2.

| | |
|---|---|
| Ids | `rerank` → `pruning` |
| Archivo propuesto | `compression/sequences/rerank_then_pruning.yaml` |
| `name` | `rerank_then_pruning` |
| Params tentativos | `top_n: 5`, luego `keep_ratio: 0.5` |

**Cómo se expresaría**

```yaml
name: rerank_then_pruning
steps:
  - method: rerank
    params: { top_n: 5 }
  - method: pruning
    params: { keep_ratio: 0.5 }
```

```python
generate_labeled_contexts(
    pregunta,
    ["identity", "rerank_then_truncate", "rerank_then_pruning"],
    candidates=candidatos,
)
```

Tres ramas, dos de ellas cadenas. Sigue siendo paralelo de políticas, no C6.

**Hipótesis (no resultado).** Frente a `rerank_then_truncate`, el pruning
conservaría fragmentos *distribuidos* (no solo el prefijo de 800/1200 chars)
después de haber elegido los chunks buenos. En un PDF donde el horario está
al final de la página, esto debería ganar a truncate. Tokens: ~50 % de los
5 chunks rerankeados, no necesariamente menos que 1200 chars. Si el stub de
pruning sigue siendo identidad, esta combinación no informa nada.

---

## 8. Truncate vs pruning vs summarization (sin identity) — **paralelo**

Tres compresores distintos, **sin** \(C_0\). Solo tiene sentido *después* de
tener (1) o (2) con identity; si no, no hay ancla de calidad.

| Rama | Id |
|------|-----|
| A | `truncate_chars` |
| B | `pruning` |
| C | `summarization` |

**Cómo se expresa hoy**

```python
generate_labeled_contexts(
    pregunta,
    ["truncate_chars", "pruning", "summarization"],
    candidates=candidatos,
)
```

No cabe una cuarta rama `identity` en el mismo llamado (tope 3). Si hace
falta \(C_0\), sacá una de estas o corré dos compares con el **mismo**
`CandidateSet` (eso ya es espíritu C6: un S4, varios forks; acá el “S4”
sigue siendo la lista manual).

**Hipótesis (no resultado).** Orden esperado de tokens (de más a menos):
truncate 1200 chars ≥ pruning 50 % ≥ summarization 256 tokens — *si* los
stubs se implementan con esos params. Orden esperado de fidelidad a la KB
(de más a menos): truncate/pruning extractivos > summarization abstractiva,
porque ElMisio vive de datos literales (fechas, sedes). Esta corrida sirve
para elegir *un* compressor para C7, no para publicar “ganó X” sin identity.

---

## Qué no va (aún) como combinación

| Idea | Por qué no está en la lista |
|------|-----------------------------|
| Incluir `xrag` / ICAE en el compare | Groq no acepta `EMBEDDINGS`; el test de puerto falla a propósito |
| Rama `longrag` | No hay id; sería S4 distinto + `identity`, no un paso S5 |
| Cuatro técnicas en paralelo | `TooManyTechniquesError`; anidá pasos en un YAML |
| Encadenar 3 stubs “para C6” | C6 es retrieval único, no la longitud de la cadena |

## Plantilla mental antes de sumar otra

1. ¿Es **la misma** política S5 con pasos en serie? → YAML, un `name`.
2. ¿Son **políticas distintas** a comparar en la ficha ciega? → lista ≤3.
3. ¿Los candidatos tienen que ser los de ElMisio? → eso es C6, no un YAML
   nuevo (ver [ideas-implementacion.md](ideas-implementacion.md) punto 2).
