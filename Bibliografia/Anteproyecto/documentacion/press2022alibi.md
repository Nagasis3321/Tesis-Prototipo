# press2022alibi — Train Short, Test Long: Attention with Linear Biases (ALiBi)

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `press2022alibi` |
| **Título** | Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation |
| **Acrónimo** | **ALiBi** (*Attention with Linear Biases*) |
| **Autores** | Ofir Press, Noah A. Smith, Mike Lewis |
| **Venue** | **ICLR 2022** (International Conference on Learning Representations) |
| **OpenReview** | https://openreview.net/forum?id=R8sQPpGCv0 |
| **Año formal** | 2022 |
| **Tipo** | Artículo peer-reviewed en ICLR |

**Cómo verificar que existe:**

1. Abrir https://openreview.net/forum?id=R8sQPpGCv0.  
2. Confirmar título exacto, autores (Press, Smith, Lewis) y aceptación ICLR 2022.  
3. Descargar el PDF desde OpenReview.  
4. Verificar que el paper introduce **ALiBi**: sesgos lineales en atención que permiten **entrenar con secuencias cortas y evaluar/extrapolar a más largas**.  
5. Contrastar con `@inproceedings{press2022alibi}` en `referencias_adicionales.bib`.

### Relación crítica con `press2021train` en `main.tex`

En el AnteProyecto (`main.tex`) ya existe (o se cita) **`press2021train`**, que tipicamente apunta a la versión **arXiv** temprana del mismo trabajo (“Train Short, Test Long…”).

| Key | Qué representa | Recomendación editorial |
|-----|----------------|-------------------------|
| `press2021train` | Preprint / versión arXiv (2021 en el key) | Histórica; puede quedar como alias o eliminarse |
| `press2022alibi` | **Versión formal ICLR 2022** | **Preferir** esta cita en texto y bibliografía |

**Cómo unificar:**

- En el cuerpo: citar **Press et al. (2022)** apuntando a `press2022alibi`.  
- Si `press2021train` ya está muy difundido en el `.tex`, reemplazar las `\cite{press2021train}` por `\cite{press2022alibi}` y documentar en un comentario LaTeX que la key ICLR **reemplaza/unifica** la cita arXiv.  
- No citar ambas como si fueran papers distintos.

**Frase lista para el manuscrito:**

> Para la discusión de extrapolación de longitud y costos asociados a ventanas de contexto extendidas adoptamos la versión publicada en ICLR (Press et al., 2022, ALiBi), que unifica la referencia previamente apuntada al preprint (`press2021train`).

---

## 2. Qué es (definición precisa)

**ALiBi** (*Attention with Linear Biases*) es un método de **codificación posicional** para Transformers que, en lugar de embeddings posicionales absolutos o rotatorios clásicos, añade un **sesgo lineal a las puntuaciones de atención** en función de la distancia entre query y key.

La tesis empírica/teórica del paper (“Train Short, Test Long”) es que este sesgo permite:

1. **Entrenar** el modelo con longitudes de secuencia **cortas** (más barato).  
2. **Evaluar / desplegar** en longitudes **mayores** que las vistas en entrenamiento (**extrapolación de longitud**), con mejor comportamiento que alternativas que fallan al alargar el contexto.

**Definición operativa para el AnteProyecto:** ALiBi es evidencia de que la **longitud de contexto no es un detalle trivial**: tiene costo de entrenamiento/inferencia, límites de extrapolación y consecuencias sobre cómo los LMs usan (o desaprovechan) ventanas largas.

**Qué NO es:** no es un sistema RAG; no es un compresor de prompts; no es FAISS. Es un paper de **arquitectura / context window**.

---

## 3. Conceptos previos necesarios

1. **Self-attention** (`vaswani2017attention`): costo que crece con la longitud (típicamente cuadrático en atención densa).  
2. **Positional encodings:** absolute, relative, RoPE, ALiBi — sin posición, el Transformer es permutacionalmente equivariante.  
3. **Context window:** máximo de tokens que el modelo puede atender en una pasada.  
4. **Extrapolación vs. interpolación de longitud:** generalizar más allá del *L* de entrenamiento.  
5. **Lost in the Middle** (`liu2024lost`): aunque la ventana sea larga, el uso efectivo de la evidencia puede degradarse.  
6. **LongRAG** (`jiang2024longrag`): línea que explora RAG con contextos largos; ALiBi ayuda a motivar por qué “simplemente alargar la ventana” tiene matices.  
7. **Costo de tokens en APIs:** cada token de contexto cuesta latencia y dinero — puente hacia el problema de reducción.

---

## 4. Explicación detallada del trabajo

### 4.1 Problema

Los Transformers se entrenan con una longitud máxima. Si en inferencia llega un input más largo:

- Algunas codificaciones posicionales **se rompen** o degradan.  
- Entrenar siempre con *L* grande es **prohibitivo**.

### 4.2 Idea ALiBi

Penalizar (o sesgar) la atención de forma **lineal** según la distancia entre tokens, de modo que el modelo aprenda un sesgo de localidad/extrapolable sin depender de embeddings posicionales que no generalizan.

Intuición pedagógica: “cuanto más lejos está un token, menos atracción atencional recibe por defecto”, con una forma que **sigue teniendo sentido** cuando la secuencia se alarga.

### 4.3 Mensaje “Train Short, Test Long”

- Entrenar corto → ahorro cómputo.  
- Testear largo → utilidad práctica en documentos extensos.  
- ALiBi habilita ese régimen mejor que baselines posicionales evaluadas en el paper.

### 4.4 Por qué entra a un AnteProyecto de ChatBots + RAG

Aunque ElMisio use APIs (Groq/OpenAI) y **no implemente ALiBi**, el paper sirve para:

1. Explicar científicamente qué es una **ventana de contexto** y por qué importa.  
2. Argumentar que **aumentar contexto no es gratis** ni siempre efectivo.  
3. Motivar **estrategias de reducción de tokens** y de selección de evidencia frente a la alternativa ingenua “meter todo el PDF en el prompt”.  
4. Conectar con LongRAG / Lost in the Middle como literatura de contextos largos.

### 4.5 Lectura cuidadosa (no overclaim)

No afirmar que el prototipo “usa ALiBi”. Afirmar que ALiBi **ilumina** el problema de longitud que justifica el objeto de estudio.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

| Sección | Uso |
|---------|-----|
| **§5.2 Context Window** | **Ubicación principal.** Cita central para definir ventana de contexto, costos y extrapolación. |
| Menciones cruzadas | §5.3/§5.4 al justificar por qué no basta “contexto infinito”; puente a LongRAG. |
| Unificación bibliográfica | Reemplazar `press2021train` → `press2022alibi`. |

**Párrafo modelo (§5.2):**

> La ventana de contexto de un Transformer limita cuántos tokens pueden atenderse simultáneamente y condiciona tanto el costo computacional como la calidad de la generación. Press et al. (2022) muestran, mediante ALiBi, que es posible entrenar con secuencias cortas y extrapolar a entradas más largas mediante sesgos lineales en la atención, lo que subraya el carácter no trivial de la longitud de contexto. En el presente trabajo, ese marco motiva el estudio de estrategias de reducción de tokens en pipelines RAG, como alternativa a saturar ventanas largas con evidencia no seleccionada (cf. Liu et al., 2024; Jiang et al., 2024).

---

## 6. Función que cumple

1. **Ancla teórica de §5.2** (context window).  
2. **Cita formal ICLR** que limpia la bibliografía respecto al preprint `press2021train`.  
3. **Puente** atención clásica (Vaswani) → límites de longitud → necesidad de RAG selectivo / compresión.  
4. **Antídoto** contra la narrativa “los LLM ya tienen contexto de 128k, el problema desapareció”: ALiBi + Lost in the Middle muestran que longitud ≠ uso efectivo.  
5. **Soporte** para discutir costos de inferencia aunque el entrenamiento ALiBi no se reproduzca.

---

## 7. Relación con ElMisio y reducción de tokens

**ElMisio** acumula PDFs institucionales: si se concatenan sin criterio, explotan la ventana o degradan la atención a lo relevante.

| Enfoque ingenuo | Enfoque del AnteProyecto |
|-----------------|---------------------------|
| “Subo el context window y mando todo” | Retrieval + estrategias de reducción |
| Confiar en extrapolación del modelo | Medir calidad vs. tokens (RAGAS, etc.) |

**ALiBi aporta el “por qué teórico”** de que la longitud es un eje de diseño.  
**Las estrategias §5.4 aportan el “cómo práctico”** de no abusar de esa longitud.

**Con APIs:** el usuario paga por tokens de entrada; aunque el modelo interno use RoPE/ALiBi/otro, el **presupuesto de tokens del prompt** sigue siendo el KPI del AnteProyecto.

---

## 8. Matices, riesgos y decisión

### Matices

- El paper es de **arquitectura de atención**, no de chatbot. Hay que **traducir** su aporte al lenguaje del AnteProyecto.  
- Modelos de API actuales pueden usar RoPE u otras esquemas; ALiBi no tiene que ser el mecanismo interno del proveedor.  
- Extrapolación ≠ garantía de buen uso del contexto medio (`liu2024lost`).  
- Unificar con `press2021train` evita doble conteo y confusión del lector.

### Riesgos

- Citar ALiBi como si redujera tokens por sí mismo (no lo hace).  
- Dejar conviviendo `press2021train` y `press2022alibi` como referencias distintas.  
- Entrar en demasiados detalles de implementación de sesgos y perder el hilo del AnteProyecto.

### Decisión recomendada

| Criterio | Recomendación |
|----------|----------------|
| ¿Incluir? | **Sí**, prioritaria en §5.2. |
| ¿Reemplaza a `press2021train`? | **Sí** — unificar a la versión ICLR. |
| Confianza | **Alta**. |
| Extensión | 1–2 párrafos en §5.2 + nota bibliográfica de unificación. |
| Relación con reducción de tokens | Motivacional / de límites, no algorítmica. |

**Veredicto:** incluir y **preferir** frente al preprint. Es la cita correcta y formal para el apartado de *context window*, y el punto de partida para argumentar por qué ElMisio necesita **menos tokens mejores**, no solo ventanas más largas.

---

## Anexo A — Pasos editoriales para unificar con `press2021train`

1. Buscar en `main.tex` (y capítulos incluidos) todas las ocurrencias de `press2021train`.  
2. Sustituir por `press2022alibi`.  
3. Asegurar que el `.bib` del proyecto carga `referencias_adicionales.bib` (o copiar el entry).  
4. Compilar y verificar que la bibliografía muestre **ICLR 2022** y el título con “Attention with Linear Biases”.  
5. Si se conserva el entry arXiv por trazabilidad, marcarle `note = {Superseded for citation purposes by press2022alibi (ICLR 2022)}` y **dejar de citarlo** en el cuerpo.

---

## Anexo B — Mini-argumento “ventana larga ≠ problema resuelto”

Encadenar tres citas en §5.2 / transición a §5.4:

1. **ALiBi / Press et al. (2022):** la longitud es un eje arquitectónico y de costo; se puede entrenar corto y testear largo, pero no es trivial.  
2. **Lost in the Middle (Liu et al., 2024):** aunque quepa más texto, la evidencia del medio puede usarse mal.  
3. **Estrategias de reducción (LLMLingua, pruning, Adaptive-RAG, etc.):** por tanto, el AnteProyecto compara *cómo* reducir/seleccionar tokens del contexto RAG en ElMisio.

Ese puente de tres pasos es la justificación más limpia del tema de tesis a partir de `press2022alibi`.

