# xiao2023efficient — Efficient Streaming Language Models with Attention Sinks (StreamingLLM)

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `liu2024lost` (*Lost in the Middle*) | Ambos estudian **fenómenos de atención / uso del contexto** en LLMs cuando la secuencia es larga o se desplaza: el modelo no utiliza la evidencia de forma uniforme ni “ideal”. En §5.2 (Context Window / Lost in the Middle) refuerzan que una ventana grande no implica aprovechamiento perfecto del prompt. | **Lost in the Middle** documenta degradación cuando la evidencia clave está en el **centro** del contexto. **StreamingLLM / Attention Sinks** muestra que los LLMs “se aferran” a **tokens iniciales (sinks)** y propone un esquema de streaming que preserva esos sinks + ventana reciente para conversaciones/contextos infinitos *sin* fine-tuning. |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `xiao2023efficient` |
| **Título** | Efficient Streaming Language Models with Attention Sinks |
| **Acrónimo** | **StreamingLLM** / Attention Sinks |
| **Autores** | Guangxuan Xiao, Yuandong Tian, Beidi Chen, Song Han, Mike Lewis (verificar lista exacta en el PDF) |
| **Año** | 2024 (ICLR); preprint 2023 |
| **Venue** | ICLR 2024 |
| **arXiv** | [https://arxiv.org/abs/2309.17453](https://arxiv.org/abs/2309.17453) (arXiv:2309.17453) |
| **OpenReview** | Buscar el título en OpenReview ICLR 2024 |

### Checklist de verificación

1. Abrir arXiv `2309.17453` y confirmar título *Efficient Streaming Language Models with Attention Sinks*.
2. Verificar aceptación **ICLR 2024** en OpenReview.
3. Confirmar conceptos **attention sink** y **StreamingLLM**.
4. Distinguir de `liu2024lost` (gemelo de fenómenos de contexto, no el mismo hallazgo).
5. Registrar `xiao2023efficient` (key por año de preprint; venue 2024).

### Peer-reviewed vs preprint

**Peer-reviewed.** ICLR 2024 (preprint arXiv 2023).

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

El paper introduce el fenómeno de **attention sinks**: en LLMs, una parte desproporcionada de la atención se concentra en **tokens iniciales** (a menudo poco semánticos), que actúan como “sumideros”. Sobre esa observación, propone **StreamingLLM**: mantener los sinks + una ventana deslizante de tokens recientes para permitir **generación en streaming** / contextos muy largos de forma eficiente, sin reentrenamiento.

Para el AnteProyecto, es evidencia de que la atención sobre el contexto es **estructurada y sesgada**, no uniforme — complemento natural de Lost in the Middle.

### Qué NO es

- **No** es `liu2024lost`: otro fenómeno (posición media vs sinks iniciales).
- **No** es un sistema RAG.
- **No** es FAISS/HNSW.
- **No** es por sí solo un compresor tipo LLMLingua (aunque reduce trabajo al no rehacer todo el KV cache de la historia completa de naïf).
- **No** garantiza groundedness en trámites: puede “recordar” mal si la evidencia cayó fuera de la ventana reciente+sinks.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Ventana de contexto** | Límite de tokens del modelo. |
| **KV cache** | Memoria de keys/values para decodificación eficiente. |
| **Attention sink** | Token (típic. inicial) que acumula mucha atención. |
| **Streaming / rolling context** | Desplazar la ventana a medida que llega texto nuevo. |
| **Lost in the middle** | Evidencia central subutilizada (`liu2024lost`). |
| **Positional encodings** | RoPE/ALiBi afectan extrapolación (`su2021roformer`, `press2022alibi`). |
| **RAG prompt layout** | Dónde se colocan instrucciones, evidencias y pregunta. |
| **Reducción de tokens** | Menos tokens → menos exposición a sesgos de posición. |
| **Chat multi-turno** | Caso natural de streaming; ElMisio puede ser multi-turno. |
| **Faithfulness** | Métrica RAG al alterar qué partes del contexto sobreviven. |

---

## 4. Explicación detallada del trabajo

### Problema

¿Cómo hacer que un LM “streamée” texto más largo que su ventana sin fine-tuning, y por qué fallan los intentos ingenuos de tirar los tokens viejos?

### Hallazgo attention sinks

Al descartar tokens iniciales, la distribución de atención se rompe: el modelo necesitaba esos sinks. StreamingLLM los **preserva** explícitamente junto a la ventana reciente.

### Puente con Lost in the Middle

| Paper | Sesgo espacial típico |
|-------|----------------------|
| `liu2024lost` | Peor uso de evidencia en el **medio** |
| `xiao2023efficient` | Fuerte atención a **inicios** (sinks); diseño streaming |

Juntos: el layout del prompt RAG importa; meter 45k tokens o un top-k desordenado puede ser ineficiente e inestable.

### Implicación para reducción

Comprimir/reordenar no es solo “menos €”: puede **alinear** la evidencia con zonas donde el modelo atiende mejor (junto a LongLLMLingua, etc.).

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

**§5.2 Context Window / Lost in the Middle** — como **trabajo similar / paralelo** a `liu2024lost` (si/cuando se agregue esa cita).

### Qué complementa

Refuerza límites cognitivos/atencionales del LLM. Dialoga con ALiBi/RoPE y LongRAG.

### Texto sugerido (citar como trabajo similar)

```latex
Más allá del tamaño nominal de la ventana de contexto, los LLMs exhiben sesgos sistemáticos en el uso de la evidencia.
El fenómeno \emph{Lost in the Middle} \cite{liu2024lost} muestra degradación cuando la información relevante aparece en posiciones intermedias.
Como trabajo similar, StreamingLLM \cite{xiao2023efficient} identifica \emph{attention sinks} ---concentración de atención en tokens iniciales--- y propone un esquema de contexto en streaming que los preserva.
Estas referencias justifican, en ElMisio, no saturar el prompt con el corpus completo y evaluar estrategias de reducción y reordenamiento que mejoren la densidad de evidencia útil por token.
```

### Refs existentes relacionadas

`liu2024lost`, `press2022alibi`, `su2021roformer`, `jiang2024longllmlingua`.

---

## 6. Función que cumple

1. Gemelo ICLR de fenómenos de atención en contextos largos.
2. Introducir *attention sinks* con cita verificable.
3. Motivar layout cuidadoso del prompt RAG.
4. Cumplir duplicación bibliográfica de trabajos similares.

---

## 7. Relación con ElMisio y reducción de tokens

ChatBot de trámites, prototipo LangChain + FAISS + API:

- Los chunks recuperados + instrucciones ocupan el contexto.
- Si la conversación crece (multi-turno), aparecen problemas tipo streaming/ventana.
- Reducir tokens del contexto documental baja costo y puede mitigar dilución atencional.
- No hace falta implementar StreamingLLM en el MVP para **citarlo** como evidencia del problema.

**~45k tokens:** argumento empírico-teórico contra pegar el corpus entero.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar** a Lost in the Middle en §5.2 (duplicación bibliográfica recomendada por el director).

### Confianza

**Alta.**

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Confundir sinks con “siempre el primer chunk gana” | Es un hallazgo de atención; validar en el dominio. |
| Implementar StreamingLLM sin necesidad | En AnteProyecto basta la cita conceptual. |
| Omitir `liu2024lost` | La ficha asume que se agrega; si no, Xiao aún motiva sesgos de atención. |
| Mezclar con compresión | Son familias distintas; conectar en la discusión. |
| Key 2023 vs ICLR 2024 | Aclarar en el `.bib`. |

### Frase de cierre

> Usar `xiao2023efficient` para decir: “Attention Sinks/StreamingLLM es el gemelo de Lost in the Middle sobre sesgos de atención en contextos largos; lo citamos como trabajo similar en §5.2”.
