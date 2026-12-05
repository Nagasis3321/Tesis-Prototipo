/** Glosario de tooltips para Admin / Auditoría (hover sobre cifras y rótulos). */

export const TIPS = {
  resumen:
    "Hallazgos del corte: velocidad, compresión, fidelidad RAGAS (anclaje al contexto, no Likert) y preferencia humana. El detalle está en la matriz.",
  ejecutivo:
    "Compará políticas en la misma fila: tiempo, % de tokens recortados, USD, fidelidad RAGAS (anclaje al contexto) y selecciones. Verde = mejor en esa columna; rojo = peor.",
  fichaTecnica:
    "Ficha por técnica del corte filtrado: selecciones (usos / elegidas / %), promedios RAGAS (fidelidad, relevancia, precisión), tiempos (T_comp / T_inf / total) y tokens (compresión y pre→post).",
  latencia:
    "Solo tiempos. Compara T_comp (comprimir en el VPS) y T_inf (esperar al LLM). No mezcla costos en USD.",
  costo:
    "Compará técnicas por tokens de entrada/salida y por costo estimado (promedio por consulta y total acumulado). El total depende de cuántas preguntas tuvo cada técnica.",
  tokensInAvg:
    "Promedio de tokens de entrada al modelo por consulta: incluye la plantilla/sistema, la pregunta y el contexto recuperado (ya reducido por la técnica). Más alto = prompt más largo.",
  tokensOutAvg:
    "Promedio de tokens de salida (completion) por consulta: lo que el modelo genera como respuesta. No es el tamaño del contexto comprimido.",
  costAvgQuery:
    "Costo estimado medio por consulta en USD. Se calcula con la tarifa del proveedor sobre tokens de entrada + tokens de salida del turno. Sirve para comparar políticas; no es la factura real.",
  costTotalTech:
    "Costo total estimado de la técnica en el corte = costo medio por consulta × cantidad de preguntas (n) de esa técnica. Ojo: una técnica puede gastar más en total solo porque salió más veces en el compare, no porque sea más cara por consulta.",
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
  answerRelevancy:
    "Answer relevancy RAGAS (0–1): qué tan alineada está la respuesta con la pregunta del usuario según el juez automático. Más alto = responde más al punto; más bajo = se desvía o rellena con lo irrelevante.",
  contextPrecision:
    "Context precision RAGAS (0–1): qué tan útiles fueron los fragmentos del contexto comprimido para armar la respuesta. Más alto = el contexto retenido era pertinente; más bajo = quedó mucho ruido o poco material útil.",
  velocidadRadar:
    "Velocidad relativa (0–100 %): compara el tiempo total de esta opción con la más rápida de A/B/C en esta pregunta. 100 % = la más rápida; un valor más bajo = tardó más.",
  contextoTokens:
    "Tokens de contexto antes → después de comprimir (pre → post). Muestra cuánto texto recuperado entró a la técnica y cuánto quedó para el prompt.",
  tecnicaRadar:
    "Nombre de la política de compresión usada en esta opción (p. ej. identity, LLMLingua-2, rerank + LLMLingua-2).",
  radarSection:
    "Radar de esta pregunta: compara las opciones A/B/C en fidelidad, relevancia, precisión (RAGAS), % de compresión y velocidad relativa. El detalle y la ficha corresponden a la opción activa.",
  radarVista:
    "Elegí qué respuesta (A, B o C) se muestra en el detalle, la ficha y el texto expandible. También podés tocar el polígono del radar.",
  radarCount:
    "Cuántas técnicas se dibujan a la vez en el radar (1, 2 o 3). La opción activa siempre queda incluida.",
  respuestaSheet:
    "Texto completo de la respuesta generada para la opción activa. Tocá el asa para expandir o comprimir.",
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
  cualiAnalisis:
    "Compará la opinión de los testers (Likert 1–5) con el juez automático RAGAS (0–1). Si coinciden, podés confiar más en el juez para escalar sin tanto humano.",
  spearman:
    "Qué tan alineados van el ranking humano y el automático entre técnicas (−1 a 1). Cerca de 1 = mismo orden; cerca de 0 = poco acuerdo.",
  acuerdo:
    "Cantidad de respuestas donde tester y RAGAS van en el mismo sentido (ambos altos o ambos bajos).",
  desacuerdo:
    "Cantidad de respuestas donde tester y RAGAS no coinciden. Son los casos a auditar a mano.",
  cualiPorTecnica:
    "Promedio Likert (humano) y promedio RAGAS (automático) por técnica en el corte filtrado. Ordenadas por Likert de mayor a menor.",
  cualiCoincidencias:
    "Conteo de respuestas según si tester y RAGAS quedaron altos o bajos. Umbrales: Likert ≥ 3,5 y RAGAS ≥ 0,70.",
  cualiDivergencias:
    "Respuestas concretas donde humano y RAGAS se alejan (|Δ| ≥ 0,35). Usá Inspeccionar para ver el texto.",
  likertAnalisis:
    "Valoraciones humanas Likert (1–5) de los testers. Hay una tabla por criterio: overall, utilidad y completitud. Cada fila es el promedio que obtuvo esa técnica.",
  likertPromedioTabla:
    "Promedio 1–5 de esa dimensión sobre las valoraciones asociadas a la técnica en el corte filtrado. Filas ordenadas de mayor a menor promedio.",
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
  hostCpu:
    "CPU del host (%) al armar esa traza. Sirve para ver si esa pregunta coincidió con contención.",
  ttft:
    "Tiempo hasta respuesta usable del LLM. Con el camino complete()+SSE ≈ llm_ms.",
  s4Score:
    "Calidad del retrieve S4 (score RRF): max/media/gap 1–2 del top-k antes de comprimir.",
  humanRagas:
    "Likert 1–5 alineado 1:1 a RAGAS (fidelidad/relevancia/precisión) para Spearman campo a campo.",
  dwell:
    "Milisegundos mirando A/B/C antes de confirmar. Calidad de la encuesta humana, no del modelo.",
  clientRtt:
    "RTT medido en el navegador (envío → primera señal útil). Lo que siente el tester en su red.",
} as const;
