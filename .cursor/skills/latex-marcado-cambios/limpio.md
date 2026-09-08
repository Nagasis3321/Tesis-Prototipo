# Derivación de Presentacion-con-cambios

Partí del `main.tex` YA MARCADO de `Presentacion-verificacion-cambios`. Escribí un `main.tex` nuevo en `Presentacion-con-cambios`. No edites original.

## Transformaciones (sin excepción)

1. Borrá el preámbulo de marcas (`ulem`, `TextoNuevo`, `\antes`, `\despues`, `\flecha`, `\cambio`, `\antespar`, `despuesbloque`) y la caja de leyenda.
2. Caso A: `\cambio{ORIGINAL}{NUEVO}` → queda solo `NUEVO` (sin color). `\antes{X}\flecha\despues{Y}` → queda solo `Y`.
3. Caso B inclusión: borra `\antespar{(inclusión)}` / `{(sin este párrafo)}` / `{(ítem inexistente)}`, borra los renglones vacíos de marca, y deja el contenido de `despuesbloque` en negro, integrado al párrafo o al `\item`.
4. Caso B sustitución: borra `\antespar{ORIGINAL}` y los renglones vacíos; deja el contenido de `despuesbloque` en negro (la fórmula o el párrafo nuevo).
5. Títulos: `\section[Limpio]{\cambio{Viejo}{Nuevo}}` → `\section{Nuevo}`
6. El resto del documento (objetivos, tablas, cronograma, etc.) se copia igual, carácter por carácter, si no está en la lista de cambios.
7. `bibliografia.bib`: el mismo archivo que en verificación.
8. `media/`: copiá el logo si existe.

La limpia no debe contener `\antes`, `\cambio`, `\flecha`, `despuesbloque`, leyenda, `(inclusión)` ni renglones vacíos de marca.

## Antes → después

### Caso A

```latex
% verificación
entorno \cambio{controlled}{controlado} para la evaluación

% limpia
entorno controlado para la evaluación
```

```latex
% verificación
\cambio{\mbox{\parencite{claveVieja}}}{\parencite{claveNueva}}

% limpia
\parencite{claveNueva}
```

### Título

```latex
% verificación
\section[Marco teórico]{\cambio{El marco teórico}{Marco teórico}}

% limpia
\section{Marco teórico}
```

### Caso B sustitución

```latex
% verificación
\antespar{oración original completa.}
\begin{despuesbloque}
oración nueva ya corregida.
\end{despuesbloque}

% limpia
oración nueva ya corregida.
```

### Caso B inclusión

```latex
% verificación
...uso publico.

\antespar{(inclusión)}
\begin{despuesbloque}
El escenario se sitúa en un centro de desarrollo tecnológico provincial.
\end{despuesbloque}

% limpia
...uso publico. El escenario se sitúa en un centro de desarrollo tecnológico provincial.
```

(Integrá al párrafo si es continuación; no dejes el hueco de la marca.)

### Fórmula

```latex
% verificación
\antespar{\mbox{$C = C_0 - C_{comp}$}}
\begin{despuesbloque}
\[
\Delta C = C_0 - C_{comp}
\]
\end{despuesbloque}

% limpia
\[
\Delta C = C_0 - C_{comp}
\]
```
