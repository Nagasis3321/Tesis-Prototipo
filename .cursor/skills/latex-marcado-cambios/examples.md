# Ejemplos (copiar patrón, no el contenido)

Anclas ilustrativas. En el documento buscá el original literal.

## Caso A — cita

```latex
\textit{AutoRAG} \cambio{(sin referencia)}{\parencite{kim2024autorag}}
```

```latex
\cambio{\mbox{\parencite{chowdhery2022palm}}}{\parencite{liu2024lost}}
```

## Caso A — palabra

```latex
entorno \cambio{controlled}{controlado}
```

## Caso A — título (TOC limpio)

```latex
\section[Marco teórico]{\cambio{El marco teórico}{Marco teórico}}
```

Sin renglón vacío extra. El argumento opcional evita que el título viejo entre al índice.

## Caso B — fórmula

No dupliques `\flecha`: `\antespar` ya la imprime.

```latex
siguiendo la ecuación formal:

\antespar{Relevancia de la respuesta = (1/N) suma de cos s similitud($E_{gi}$, $E_o$).}
\begin{despuesbloque}
\[
\text{Relevancia de la respuesta} = \frac{1}{N} \sum_{i=1}^{N} \cos(E_{gi}, E_o)
\]
\end{despuesbloque}

\subsubsection{Precisión del Contexto (Context Precision)}
```

## Caso B — inclusión

```latex
...tiempos de respuestas en un entorno real de uso publico.

\antespar{(inclusión)}
\begin{despuesbloque}
El escenario se sitúa en un centro de desarrollo tecnológico provincial, y se utiliza como fuente de datos reales para la experimentación, sin constituir un despliegue del TFC en producción.
\end{despuesbloque}
```

## Caso B — ítem nuevo

```latex
\item \antespar{(ítem inexistente)}
\begin{despuesbloque}
El desarrollo de un entorno web experimental, de uso interno, destinado únicamente a las pruebas a ciegas.
\end{despuesbloque}
```

Ítem existente con frase corta: Caso A adentro del `\item` (`\cambio{...}{...}`).

## Caso C — solo `.bib`

Mismo archivo en verificación y en `Presentacion-con-cambios`. No inventar doi/OpenReview. Si el claim del párrafo era el error, además A/B en el `.tex` de verificación.

## Mal / bien

```latex
% MAL: sin flecha
\antes{controlled} \despues{controlado}

% MAL: flecha duplicada en Caso B
\antespar{oración vieja}
\flecha
\begin{despuesbloque}oración nueva\end{despuesbloque}

% MAL: envolviste lo que no cambia
\cambio{en un entorno controlled de prueba}{en un entorno controlado de prueba}

% MAL: \nuevo suelto
\nuevo{texto agregado}

% BIEN Caso A
en un entorno \cambio{controlled}{controlado} de prueba

% BIEN Caso B
\antespar{oración vieja}
\begin{despuesbloque}oración nueva\end{despuesbloque}
```
