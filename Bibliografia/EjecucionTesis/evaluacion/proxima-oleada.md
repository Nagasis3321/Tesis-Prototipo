# Próxima oleada — preguntas para C5 (evaluación profunda)

Este inventario no cierra C5. C5 convierte la carpeta en **protocolo**:
N, seeds, gold, ciego vs revelado, umbrales definitivos, y qué motor
llena `AutomatedScores`.

Cinco preguntas que ese agente tiene que resolver. Sin ellas no hay
tabla técnica × métrica defendible.

---

## 1. ¿Hay dataset gold y quién lo escribe?

BERTScore y RAGChecker **exigen** `gt_answer`. Context Precision
canónica de RAGAS también pide `reference`. Faithfulness y Answer
Relevancy no.

Decidir:

- ¿Se construye gold para un subconjunto de queries ElMisio (trámites
  de los 8 PDFs de C4) o se declara evaluación *reference-free* + Likert?
- ¿Quién redacta el gold (autor, validador de dominio, extracto
  literal del PDF)? ¿Cómo se versiona junto al `kb_hash`?
- ¿El gold es respuesta completa o lista de claims / requisitos?

Si no hay gold, ARES/BERTScore/RAGChecker no pueden ser columnas
empíricas. Quedan marco teórico. El JSONL igual reserva
`gold_answer: null`.

---

## 2. ¿Cuántas queries (N) y cómo se estratifican?

El anteproyecto habla de “Test Dataset con escenarios de complejidad”
sobre la KB ElMisio. Falta el número.

Decidir:

- N total y N por estrato (hecho literal / multi-hop / plazo-número /
  “no está en la KB”).
- N de Likert (submuestra humana) vs N solo automático.
- Potencia: ¿alcanza para un Δ de Faithfulness de 0.10 entre técnicas?
- Las queries libres del chat de testers, ¿entran al set congelado o
  son solo piloto?

Sin N fijo y sin el mismo set contra el snapshot C4, los % no son
replicables.

---

## 3. ¿Qué seeds y qué se congela para reproducir?

Groq caja negra no es determinista. El juez RAGAS tampoco, salvo
temperature 0 y modelo fijado.

Decidir:

- `seed` de muestreo de queries, de orden de fichas, de juez.
- ¿Una réplica o k réplicas por (`query_id`, `technique_id`, `params`)?
- Versión exacta de `model` / `provider`, de embeddings del juez, de
  paquete `ragas` / `bert-score`.
- Qué hacer con una réplica `TOKENS_OUT_ZERO`: ¿reintento, flag, ambas?

El `run_id` del JSONL tiene que poder reconstruir esa foto.

---

## 4. ¿Ciego hasta cuándo, y qué se revela?

El prototipo ya oculta `technique_id` y deja `user_rating` en `null`
hasta votar. El anteproyecto pide Blind Test + A/B y también
“selección forzada / ranking”.

Decidir:

- ¿El tester ve solo las 3 respuestas, o también el contexto
  comprimido? (hoy `to_display_dict` manda `compressed_context`.)
  Ver el contexto puede sesgar hacia la ficha más larga.
- ¿Hay ranking forzado además del Likert 1–5?
- ¿Se randomiza `order` por `run_id`?
- ¿Cuándo se revela la técnica: nunca al tester, o en un debrief
  post-voto?
- ¿El laboratorio ve flags en vivo? (no debería, si vota el mismo
  humano.)

Ciego mal implementado invalida la columna Likert aunque RAGAS esté
perfecto.

---

## 5. ¿Qué juez llena `pending`, y ARES entra de verdad?

Hoy **nadie** puntúa. El observer RAGAS es un comentario “C9”. ARES
es un dict vacío. C5 tiene que elegir el motor mínimo y el overhead.

Decidir:

- ¿Juez RAGAS = Groq (documentado en adapters) u otro modelo? ¿Se
  declara el costo del juez en \(\Delta C\)?
- ¿Context Precision con gold o variante *WithoutReference*?
- ¿ARES se implementa (síntesis + DeBERTa + labels PPI) o se deja
  explícitamente como cita y **no** se finge integración?
- Umbrales definitivos de [`alertas-fuera-de-rango.md`](alertas-fuera-de-rango.md):
  calibración en piloto ≠ set de reporte.
- ¿Las 3 técnicas del compare ya están cerradas por C3, o C5 asume
  `identity` + 2 a elegir?

Respuesta honesta mínima viable (propuesta de inventario, no mandato):
persistir JSONL + RAGAS 3 métricas + overhead + Likert ciego. El resto
es extra con gold o con presupuesto.

---

## Fuera de estas cinco (para no mezclar oleadas)

- Cablear S4 único → 3 ramas S5 (eso es C6, no C5).
- Elegir familias S5 (C3).
- Versionar los 8 PDFs (C4).

C5 necesita esos insumos, pero no los resuelve.
