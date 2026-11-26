/** Glosario de tooltips para Admin / Auditoría (hover sobre cifras y rótulos). */

export const TIPS = {
  resumen:
    "Hallazgos del corte: velocidad, compresión, fidelidad RAGAS (anclaje al contexto, no Likert) y preferencia humana. El detalle está en la matriz.",
  ejecutivo:
    "Compará políticas en la misma fila: tiempo, % de tokens recortados, USD, fidelidad RAGAS (anclaje al contexto) y selecciones. Verde = mejor en esa columna; rojo = peor.",
  latencia:
    "Solo tiempos. Compara T_comp (comprimir en el VPS) y T_inf (esperar al LLM). No mezcla costos en USD.",
  costo:
    "Solo gasto estimado en USD de tokens de modelo. Compara políticas entre sí y el ahorro ΔC frente a no comprimir (identity).",
  usuarios: "Cantidad de testers listados en la pestaña activa (incluidos, excluidos o eliminados).",
  conConsentimiento: "Testers que ya aceptaron el consentimiento informado.",
  completos: "Participantes que terminaron el protocolo (chat + valoraciones) y entran al análisis final.",
  respuestas: "Respuestas generadas y guardadas (una por técnica × pregunta cuando hay compare).",
  registrados: "Usuarios con ficha y consentimiento; base de la muestra del laboratorio.",
  cobertura: "Progreso del protocolo: completos respecto del N objetivo de la campaña.",
  likertCount: "Cantidad de valoraciones Likert registradas (no el promedio 1–5).",
  comparaciones: "Veces que un tester eligió una opción en un compare A/B/C.",
  tokensInOut:
    "Tokens in = prompt enviado al modelo (acumulado). Tokens out = completion / salida del modelo (acumulado). No confundir con tokens del contexto reducido de campaña.",
  selecciones: "Comparaciones en las que el tester eligió una técnica ganadora.",
  ahorroDeltaC:
    "Suma de ahorros estimados ΔC (USD) de las políticas que comprimen, frente a identity. Positivo = menos gasto de tokens de modelo.",
  compresionPct:
    "% de tokens de contexto recortados antes de armar el prompt. Más alto = más agresiva la reducción. No mide calidad.",
  faithfulness:
    "Faithfulness RAGAS (0–1): proporción de afirmaciones de la respuesta que el juez automático considera respaldadas por el contexto comprimido. Más alto = más anclada al contexto; más bajo = más riesgo de inventar. No es Likert ni 'calidad' subjetiva.",
  winRate: "Porcentaje de veces que esa política fue la elegida por el tester en el compare.",
  tComp:
    "T_comp: tiempo local de comprimir el contexto (etapa S5) en este hardware. No incluye la llamada al LLM.",
  tInf:
    "T_inf: tiempo de inferencia del LLM (etapa S6), desde que se envía el prompt hasta obtener la respuesta.",
  tTotal:
    "T_total = T_comp + T_inf. Espera de esa política una vez listos los chunks recuperados.",
  overhead:
    "Overhead % = (T_comp / T_total) × 100. Qué fracción del tiempo se va en comprimir en el VPS frente a esperar al modelo.",
  deltaT:
    "ΔT vs identity: segundos ganados (+) o perdidos (−) respecto de no comprimir. Negativo = más lento que identity.",
  usdConsulta:
    "Costo estimado del turno (prompt + completion) con la tarifa del compare. Sirve para comparar políticas, no es la factura real.",
  usd1k: "Mismo costo unitario × 1.000 consultas. Facilita leer magnitudes entre técnicas.",
  deltaC:
    "ΔC vs identity: USD ahorrados (+) o de más (−) por consulta al comprimir. Solo precio de tokens de modelo, no CPU de S5.",
  spearman:
    "Correlación de Spearman entre Likert humano y el combo RAGAS. Cerca de 1 = el juez automático alinea con el tester.",
  acuerdo:
    "Casos en que humano y RAGAS coinciden en alto/alto o bajo/bajo (umbrales Likert ≥ 3,5 y RAGAS ≥ 0,70).",
  desacuerdo:
    "Casos en que humano y RAGAS no coinciden. Útiles para auditar falsos positivos/negativos del juez.",
  likertAnalisis:
    "Vista centrada en la valoración humana Likert (1–5). Compara utilidad, completitud y overall entre políticas filtradas.",
  likertOverall:
    "Promedio Likert overall (1–5) de las respuestas asociadas a esa técnica en la muestra filtrada.",
  likertUtilidad:
    "Promedio de utilidad percibida (1–5): ¿la respuesta le sirvió al tester para el trámite?",
  likertCompletitud:
    "Promedio de completitud (1–5): ¿la respuesta cubrió lo que el tester necesitaba?",
  likertN:
    "Cantidad de valoraciones Likert asociadas a esa técnica en el corte filtrado.",
  likertDist:
    "Histograma de puntajes overall redondeados a 1–5 estrellas sobre todas las valoraciones del corte.",
} as const;
