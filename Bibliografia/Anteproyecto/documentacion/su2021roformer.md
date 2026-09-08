# su2021roformer — RoFormer: Enhanced Transformer with Rotary Position Embedding (RoPE)

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `press2021train` / `press2022alibi` | Todos abordan **codificación posicional** y el problema de **longitud de contexto** en Transformers: cómo representar el orden de los tokens y qué pasa al alargar secuencias. En §5.2 (Ventana de Contexto) del AnteProyecto, ALiBi y RoPE son dos familias influyentes que explican por qué la ventana no es un detalle menor. | **ALiBi** añade sesgos lineales a los scores de atención (*train short, test long*). **RoPE** (*Rotary Position Embedding*) rota pares de dimensiones de q/k según la posición, codificando **posición relativa** de forma multiplicativa; es la base posicional de muchos LMs modernos (p. ej. líneas LLaMA). |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `su2021roformer` |
| **Título** | RoFormer: Enhanced Transformer with Rotary Position Embedding |
| **Acrónimo** | **RoPE** / RoFormer |
| **Autores** | Jianlin Su, Murtadha Ahmed, Yu Lu, Shengfeng Pan, Wen Bo, Yunfeng Liu (verificar lista en arXiv/PDF) |
| **Año** | Preprint 2021; versión de revista **Neurocomputing 2024** (común en citas recientes) |
| **arXiv** | [https://arxiv.org/abs/2104.09864](https://arxiv.org/abs/2104.09864) (arXiv:2104.09864) |
| **Venue** | Neurocomputing (versión journal); preprint arXiv 2021 |

### Checklist de verificación

1. Abrir arXiv `2104.09864` y confirmar título RoFormer / Rotary Position Embedding.
2. Verificar que introduce **RoPE** como método posicional.
3. Si el reglamento exige journal, preferir la entrada Neurocomputing 2024 + DOI de la revista; si no, arXiv es verificable.
4. Relacionar con ALiBi (`press2022alibi`) como alternativa posicional, no como el mismo paper.
5. Registrar `su2021roformer` (o unificar año journal si el grupo lo decide).

### Peer-reviewed vs preprint

**Ambos existen:** preprint arXiv 2021; **journal Neurocomputing 2024**. Preferir journal si se exige peer-review estricto.

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

**RoFormer** es el paper que presenta **RoPE** (*Rotary Position Embedding*): una codificación posicional que aplica **rotaciones** a los vectores de query y key en función de la posición, de modo que el producto interno capture información de **posición relativa**. Se usa ampliamente en LLMs contemporáneos.

Para §5.2, RoPE explica *cómo* muchos modelos “saben” el orden de tokens y por qué la **ventana de contexto** y la extrapolación de longitud dependen del esquema posicional.

### Qué NO es

- **No** es ALiBi (`press2022alibi`): otro mecanismo posicional (gemelo temático).
- **No** es un paper de RAG ni de FAISS.
- **No** es una técnica de reducción de tokens.
- **No** soluciona por sí solo “lost in the middle”.
- **No** implica que ElMisio implemente RoFormer: se cita el mecanismo detrás de muchos backends.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Self-attention** | Atención entre tokens (`vaswani2017attention`). |
| **Positional encoding** | Inyectar orden en un modelo permutacionalmente equivariante. |
| **Absoluta vs relativa** | Posición fija vs distancia entre pares. |
| **RoPE** | Rotaciones en el espacio de q/k. |
| **ALiBi** | Sesgos lineales en scores de atención. |
| **Context window** | Máximo de tokens atendibles. |
| **Extrapolación de longitud** | Usar L' > L_entrenamiento. |
| **Costo de contexto largo** | Motivo de reducción de tokens. |
| **LLM decoder-only** | Consumidor típico de RoPE. |
| **Lost in the middle** | Fenómeno de uso del contexto (`liu2024lost`). |

---

## 4. Explicación detallada del trabajo

### Problema

Sin posiciones, el Transformer no distingue “requisito A antes que B”. Las codificaciones absolutas clásicas extrapolan mal a longitudes nuevas.

### Idea RoPE

Rotar las representaciones según la posición de forma que el *score* de atención dependa de la **diferencia** posicional, con propiedades matemáticas atractivas para longitud y generalización.

### Por qué importa al AnteProyecto

1. Fundamenta técnicamente la ventana de contexto de LLMs modernos.
2. Dialoga con ALiBi: dos respuestas al mismo problema.
3. Motiva que alargar contexto tiene límites de diseño, no solo de marketing de “100k tokens”.
4. Empuja a **reducir tokens** cuando el prototipo usa APIs: aunque el modelo tenga RoPE, pagar 45k tokens sigue siendo malo.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

**§5.2 Ventana de Contexto** — como **trabajo similar / paralelo** a `press2021train` / `press2022alibi`.

### Qué complementa

Diversifica la evidencia posicional. Encadena con Lost in the Middle y LongRAG.

### Texto sugerido (citar como trabajo similar)

```latex
La ventana de contexto de un LLM depende críticamente del esquema de codificación posicional.
Además de ALiBi \cite{press2022alibi}, se considera como trabajo similar RoPE ---introducido en RoFormer \cite{su2021roformer}---, que codifica posiciones mediante rotaciones en las proyecciones de atención y es ampliamente adoptado en foundation models recientes.
Estas referencias permiten argumentar que extender el contexto no es gratuito ni ilimitado y que, en ElMisio, conviene combinar recuperación selectiva con estrategias de reducción de tokens en lugar de inyectar el corpus completo.
```

### Refs existentes relacionadas

`press2022alibi`, `press2021train`, `vaswani2017attention`, `liu2024lost`.

---

## 6. Función que cumple

1. Gemelo de ALiBi en posiciones/contexto largo.
2. Anclar RoPE como término técnico en §5.2.
3. Evitar que “context window” quede como caja negra de proveedor.
4. Cumplir duplicación bibliográfica de trabajos similares.

---

## 7. Relación con ElMisio y reducción de tokens

ElMisio no entrena un RoFormer; consume un LLM (API) que *probablemente* use RoPE u otro esquema.

- RoPE explica capacidades/límites de longitud del backend.
- La tesis mide **reducción de tokens** del prompt RAG: independiente de si el posicional es RoPE o ALiBi.
- Mensaje: mejor recuperar+comprimir que saturar la ventana.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar** a ALiBi/Press en §5.2 (duplicación bibliográfica recomendada por el director).

### Confianza

**Alta**; elegir preprint vs Neurocomputing según norma del programa.

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Afirmar “todos los LLMs usan RoPE” | Decir “muchos modelos modernos”. |
| Mezclar con ALiBi | Tabla comparativa breve ayuda. |
| Año del key `2021` vs journal 2024 | Documentar en el `.bib`. |
| Exceso matemático | En AnteProyecto basta intuición + cita. |
| No conectar a tokens | Siempre cerrar en costo/límites de contexto. |

### Frase de cierre

> Usar `su2021roformer` para decir: “RoPE es el esquema posicional gemelo de ALiBi; lo citamos como trabajo similar en §5.2 Ventana de Contexto”.
