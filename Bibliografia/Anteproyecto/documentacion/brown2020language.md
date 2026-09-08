# brown2020language — Language Models are Few-Shot Learners (GPT-3)

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `vaswani2017attention` / `chowdhery2022palm` | Como Vaswani et al. (arquitectura Transformer) y Chowdhery et al. (PaLM, escala de cientos de miles de millones de parámetros), Brown et al. sitúan el **LLM a gran escala** como objeto central: preentrenamiento masivo, capacidades emergentes y uso vía prompting. En §5.1 del AnteProyecto refuerza el relato de fundamentos de LLMs y por qué el costo por token importa. | Vaswani introduce el **Transformer**; PaLM enfatiza **scaling laws / pathways** en un modelo aún mayor; **GPT-3** es el hito canónico de **few-shot in-context learning** (175B) que popularizó “el modelo aprende de ejemplos en el prompt sin fine-tuning”. |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `brown2020language` |
| **Título** | Language Models are Few-Shot Learners |
| **Acrónimo / modelo** | **GPT-3** |
| **Autores** | Tom B. Brown, Benjamin Mann, Nick Ryder, Melanie Subbiah, Jared Kaplan, Prafulla Dhariwal, Arvind Neelakantan, Pranav Shyam, Girish Sastry, Amanda Askell, Sandhini Agarwal, Ariel Herbert-Voss, Gretchen Krueger, Tom Henighan, Rewon Child, Aditya Ramesh, Daniel M. Ziegler, Jeffrey Wu, Clemens Winter, Christopher Hesse, Mark Chen, Eric Sigler, Mateusz Litwin, Scott Gray, Benjamin Chess, Jack Clark, Christopher Berner, Sam McCandlish, Alec Radford, Ilya Sutskever, Dario Amodei |
| **Año** | 2020 |
| **Venue** | NeurIPS 2020 |
| **arXiv** | [https://arxiv.org/abs/2005.14165](https://arxiv.org/abs/2005.14165) (arXiv:2005.14165) |

### Checklist de verificación

1. Abrir arXiv `2005.14165` y confirmar título exacto *Language Models are Few-Shot Learners*.
2. Verificar que el trabajo presenta **GPT-3** y el régimen **zero/one/few-shot**.
3. Confirmar venue NeurIPS 2020 en metadatos / proceedings.
4. No confundir con GPT-2 (Radford et al.) ni con papers posteriores de InstructGPT/ChatGPT.
5. Registrar key `brown2020language` en la bibliografía del AnteProyecto.

### Peer-reviewed vs preprint

**Peer-reviewed** (NeurIPS 2020); preprint histórico en arXiv 2005.14165.

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

El paper de Brown et al. (2020) introduce **GPT-3**, un modelo de lenguaje autorregresivo a escala (~175 mil millones de parámetros) y demuestra que, con suficiente escala, un LLM puede realizar tareas nuevas mediante **few-shot learning in-context**: se le dan instrucciones y unos pocos ejemplos *dentro del prompt*, sin actualizar pesos. También caracteriza zero-shot y one-shot.

Para el AnteProyecto, es la referencia canónica de:

1. qué es un **LLM de escala**,
2. por qué el **prompt/contexto** es el interfaz principal,
3. por qué cada token del contexto tiene **costo computacional y económico**.

### Qué NO es

- **No** es el paper del Transformer (`vaswani2017attention`).
- **No** es PaLM (`chowdhery2022palm`): es un hito anterior/paralelo en la narrativa de escala.
- **No** es un paper de RAG: GPT-3 no introduce retrieval-augmented generation (eso es Lewis et al. 2020 y líneas posteriores).
- **No** es una técnica de reducción de tokens: al contrario, motiva el problema (prompts largos = caro).
- **No** es ChatGPT/InstructGPT: no centrarse en RLHF; el aporte citables aquí es few-shot + escala.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **LM autorregresivo** | Predice el siguiente token condicionando en el prefijo. |
| **Preentrenamiento** | Entrenar en corpus masivo de texto antes de la tarea destino. |
| **Fine-tuning** | Adaptar pesos a una tarea; GPT-3 muestra alternativa vía prompting. |
| **Zero / one / few-shot** | 0, 1 o k ejemplos en el contexto de inferencia. |
| **In-context learning** | Aprender el patrón de la tarea desde el prompt, sin gradientes. |
| **Escala (parámetros / datos / cómputo)** | Hipótesis: más escala → mejores capacidades emergentes. |
| **Ventana de contexto** | Límite de tokens del prompt+generación. |
| **Costo por token** | Inferencia (y APIs) cobra/consume en función de la longitud. |
| **Hallucination** | Generar texto plausible no grounded; motiva RAG en ElMisio. |
| **Prompt engineering** | Diseño del contexto; puente a reducción y a RAG. |

---

## 4. Explicación detallada del trabajo

### Problema

Hasta ~2019, el paradigma dominante era preentrenar + **fine-tunear** por tarea. Eso exige datos etiquetados y ciclos de entrenamiento por dominio.

### Idea central

Con un modelo suficientemente grande (GPT-3), muchas tareas se resuelven **leyendo ejemplos en el prompt**. El paper mide rendimiento en NLP benchmarks bajo zero/one/few-shot y discute límites (sesgos, costos, memorization).

### Por qué importa a un ChatBot con RAG

ElMisio no “reentrena” un GPT-3: **usa una API** cuyo comportamiento desciende de esta línea (LLM + prompt). RAG añade documentos al contexto few-shot/zero-shot; la reducción de tokens intenta conservar la utilidad del prompt sin pagar el costo de meter ~45k tokens de corpus entero.

### Posición frente a Vaswani y PaLM

| Paper | Rol en §5.1 |
|-------|-------------|
| `vaswani2017attention` | Arquitectura base (self-attention). |
| `brown2020language` | Escala + few-shot como interfaz. |
| `chowdhery2022palm` | Otro foundation model de ultra-escala (trabajo similar/paralelo). |

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

**§5.1 Fundamentos LLMs** — como **trabajo similar / paralelo** a la línea Transformer → foundation models (`vaswani2017attention`, `chowdhery2022palm`).

### Qué complementa

Ancla históricamente el salto a LLMs few-shot. Dialoga con RAG (`lewis2020retrieval`): el LLM genera; RAG grounded el conocimiento externo (trámites).

### Texto sugerido (citar como trabajo similar)

```latex
Tras la arquitectura Transformer \cite{vaswani2017attention}, los modelos de lenguaje a gran escala demostraron capacidades de aprendizaje in-context.
En particular, GPT-3 \cite{brown2020language} ---citado aquí como trabajo similar/paralelo a la línea de foundation models de escala, junto con PaLM \cite{chowdhery2022palm}--- muestra que un LLM puede abordar tareas nuevas en regímenes zero/one/few-shot sin actualizar parámetros, usando únicamente el prompt.
Esta interfaz basada en contexto explica tanto el potencial de un ChatBot de trámites como la necesidad de gestionar el presupuesto de tokens cuando se inyecta evidencia documental vía RAG.
```

### Refs existentes relacionadas

`vaswani2017attention`, `chowdhery2022palm`, y en cadena `lewis2020retrieval`.

---

## 6. Función que cumple

1. Citar el **hito GPT-3** como gemelo de escala respecto a PaLM/Transformer en §5.1.
2. Justificar pedagógicamente el **prompt como interfaz**.
3. Motivar el problema económico/computacional de contextos largos.
4. Preparar el terreno para RAG: el LLM solo no basta en dominio administrativo actualizado.
5. Cumplir duplicación bibliográfica de trabajos similares.

---

## 7. Relación con ElMisio y reducción de tokens

En ElMisio:

- El usuario pregunta por un trámite (Misiones).
- El sistema recupera chunks (FAISS) y arma un prompt para el LLM.
- Ese prompt es, en espíritu, el mismo mecanismo few-shot/zero-shot que popularizó GPT-3.

**Reducción de tokens:** GPT-3 no la resuelve; la **hace necesaria**. Si el contexto few-shot + documentos crece, el costo y la latencia crecen, y fenómenos de atención (p. ej. lost-in-the-middle) pueden degradar la respuesta.

**Protocolo:** al describir el prototipo, citar Brown et al. para el “LLM generativo vía API/prompt”, y luego pasar a RAG + estrategias de reducción como contribuciones del trabajo.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar** en §5.1 (duplicación bibliográfica recomendada por el director).

### Confianza

**Alta.**

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Inflar “usamos GPT-3” | El prototipo puede usar otro modelo; se cita el *paradigma*, no necesariamente el checkpoint 175B. |
| Confundir con ChatGPT | Separar few-shot 2020 de productos posteriores con RLHF. |
| Omitir límites | Mencionar alucinaciones → puente a RAG. |
| Solo escala sin tokens | Conectar explícitamente few-shot con costo de contexto. |
| Solapamiento con PaLM | Redactar como *paralelos de escala*, no como el mismo paper. |

### Frase de cierre

> Usar `brown2020language` para decir: “GPT-3 es el hito few-shot que, junto a PaLM/Transformer, fundamenta §5.1; lo citamos como trabajo similar de escala LLM”.
