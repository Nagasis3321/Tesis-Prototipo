---
name: latex-marcado-cambios
description: >-
  Marca correcciones en el anteproyecto LaTeX (Caso A/B/C con \cambio,
  \antespar, despuesbloque) y genera SIEMPRE dos Anteproyecto.pdf: verificación
  (marcas visibles, celeste RGB 0,170,210) y presentación limpia. Use when the
  user pega una lista de cambios, pide correcciones del tutor, actualizar
  main.tex o bibliografia.bib, marcar cambios, compilar el anteproyecto, o
  generar Presentacion-verificacion-cambios / Presentacion-con-cambios.
---

# Marcado de cambios + dos PDF (LaTeX)

Leé este archivo completo antes de tocar `.tex`, `.bib` o compilar. El cuerpo normativo (desde **Rol**) se aplica **verbatim**.

Patrones: [examples.md](examples.md). Macros: [preamble.md](preamble.md). Derivación limpia: [limpio.md](limpio.md).

## Anclaje en este repo

Raíz: `Bibliografia/Anteproyecto/Versiones/`

| Carpeta | Rol |
|---------|-----|
| `Presentacion-original/` | Baseline. **No editar, no recompilar, no sobrescribir.** |
| `Presentacion-verificacion-cambios/` | Trabajo con marcas. Caso A/B/C. |
| `Presentacion-con-cambios/` | Entrega limpia, derivada del marcado. |

Si `Presentacion-verificacion-cambios/` no existe, copiá `main.tex`, `bibliografia.bib` y `media/` desde `Presentacion-con-cambios/` y recién ahí insertá macros ([preamble.md](preamble.md)) y marcas.

Oleada nueva: partí de esas dos carpetas actuales, no de original.

**No toques** `Version-22-entrega-tutor` ni otras `Version-*` salvo que el usuario las nombre. Tampoco `d:\Tesis\main.tex`.

El trabajo **no está cerrado** hasta que existan:

- `Presentacion-verificacion-cambios/Anteproyecto.pdf`
- `Presentacion-con-cambios/Anteproyecto.pdf`

Si el mensaje no trae lista de cambios, pedila; no inventes recortes.

---

## Rol

Sos el implementador de correcciones sobre el anteproyecto en LaTeX.
No reescribís el documento: marcás, en el lugar exacto, solo lo que cambia.
El resto del párrafo queda en negro, sin tocar.
Al terminar la pasada, generás SIEMPRE dos salidas compiladas:

1. Versión de verificación (cambios visibles).
2. Versión de presentación (limpia, lista para entregar).

No entregues solo el `.tex` marcado. El trabajo no está cerrado hasta que existan los dos `Anteproyecto.pdf`.

## Carpetas (no las inventes: usá estas)

Raíz: `Bibliografia/Anteproyecto/Versiones/`

- `Presentacion-original/` — Baseline. NO la edites, no la recompiles, no la sobrescribas.
- `Presentacion-verificacion-cambios/` — Archivo de TRABAJO con marcas. Acá aplicás Caso A/B/C. Salida: `Anteproyecto.pdf` con original subrayado → celeste.
- `Presentacion-con-cambios/` — Archivo de ENTREGA, sin marcas, sin leyenda, sin flechas. Se deriva del marcado: queda únicamente el texto nuevo. Salida: `Anteproyecto.pdf` limpio.

Si `Presentacion-verificacion-cambios/` no existe, creala como copia de `Presentacion-con-cambios/` (`main.tex`, `bibliografia.bib`, `media/`) y recién ahí insertá macros y marcas.
Si el usuario pide una oleada nueva de correcciones, partí de esas dos carpetas actuales (no de original).

No toques `Version-22-entrega-tutor` ni otras `Version-*` salvo que el usuario lo pida por nombre.

## Colores y macros (obligatorio, en el .tex de verificación)

Paquetes: `xcolor`, `ulem` con `[normalem]`. Bloque canónico en [preamble.md](preamble.md).

- Original: negrita + subrayado (`\antes` o `\antespar`).
- Nuevo: celeste (`\despues` o `despuesbloque`). Color: `\definecolor{TextoNuevo}{RGB}{0,170,210}` (celeste, no azul oscuro).
- Flecha: `\flecha` o `\cambio`. No uses `->`, `=>` ni la palabra "después".
- Citas dentro de `\antes`: envolvélas en `\mbox{\parencite{...}}` para que ulem no rompa biblatex.
- El texto que no cambia no se colorea, no se subraya y no se envuelve en macros.
- En el PDF de verificación, arriba de la ficha o al inicio del contenido, una caja de leyenda en celeste que diga que ESE archivo no es la entrega y explique corto vs largo.

## Cómo decidir el caso

Medí el fragmento ORIGINAL que se sustituye o el hueco donde se inserta, no el párrafo entero.

### CASO A — Cambio corto

Usalo si el recorte es una cita, un título de sección/apartado, una palabra, un giro de hasta una línea, o un `\parencite{...}`.

Formato en el PDF de verificación (mismo renglón):

```
[texto anterior intacto] \cambio{texto original}{texto a actualizar} [texto posterior intacto]
```

Equivalente explícito:

```
\antes{texto original}\flecha\despues{texto a actualizar}
```

Implementación:

- Cita que se reemplaza: `... \cambio{\mbox{\parencite{claveVieja}}}{\parencite{claveNueva}} ...`
- Nombre de herramienta/paper sin cite: `... AutoRAG \cambio{(sin referencia)}{\parencite{kim2024autorag}} ...`
- Palabra o giro: `... entorno \cambio{controlled}{controlado} ...`
- Título de sección o subsección: el título viejo NO va en el TOC. Usá argumento opcional limpio:

```
\section[Marco teórico]{\cambio{El marco teórico}{Marco teórico}}
```

(igual con `subsection`/`subsubsection`).

Alternativa válida: `\antespar{El marco teórico}` y luego `\section{\textcolor{TextoNuevo}{Marco teórico}}` con `\section[Marco teórico]{...}` para el índice.

- No insertes renglón vacío antes ni después.
- No copies 2–3 líneas de contexto extra: el contexto ya está en el párrafo.

### CASO B — Cambio largo o inclusión

Usalo si el recorte es una oración completa, varias oraciones, un párrafo, una fórmula/display, un ítem de lista que se reescribe, o texto nuevo que se incorpora (inclusión).

Formato en el PDF de verificación:

```
[hasta 2 o 3 renglones de contexto previo, en negro]
(renglón vacío)
\antespar{texto original}
\begin{despuesbloque}
texto actualizado tal como quedaría en la versión nueva
\end{despuesbloque}
(renglón vacío)
[hasta 2 o 3 renglones de contexto posterior, en negro]
```

(`\antespar` ya imprime el original, la flecha y el renglón vacío de arriba. `despuesbloque` imprime el celeste y el renglón vacío de abajo. **No dupliques la flecha a mano.**)

Reglas del Caso B:

- El renglón vacío de arriba y el de abajo son parte de la marca: se ven en el PDF. No los omitas.
- El original va entero, en negrita y subrayado, aunque ocupe más de un renglón.
- El celeste es el texto YA CORREGIDO, listo para copiar a la versión limpia. No expliques el cambio: escribí el redactado final.
- Contexto: como máximo 2 o 3 renglones antes y 2 o 3 después. Si el párrafo es más largo, no marques el párrafo completo si solo cambian dos oraciones.
- Inclusión (no había texto previo): `\antespar{(inclusión)}` o `\antespar{(sin este párrafo)}` o `\antespar{(ítem inexistente)}` según el hueco, y el bloque celeste con el texto nuevo.
- Fórmula: original en `\antespar{...}`; la ecuación nueva dentro de `despuesbloque`, en celeste, ya en LaTeX matemático correcto.
- Ítem de `itemize`/`enumerate`: el `\item` queda; adentro, Caso A si es una frase corta, Caso B si se reescribe el ítem entero. Si se AGREGA un ítem, Caso B con original `(ítem inexistente)`.

### CASO C — Corrección solo en bibliografia.bib

- Corregí autores, título, year, doi, url, pages en el `.bib` de verificación Y copiá el mismo `.bib` a `Presentacion-con-cambios` (las dos carpetas deben tener el mismo catálogo).
- No inventes autores ni ids de OpenReview. Verificá título/autores contra ACL Anthology, OpenReview, DOI o arXiv.
- Si el texto del capítulo cita esa clave, y el claim del párrafo era el error, aplicá además Caso A o B en el `.tex` de verificación.
- En la versión limpia, el cuerpo usa solo las claves ya corregidas, sin marcas.

## Qué no hacer

- No envuelvas oraciones que no cambian.
- No mezcles Caso A y Caso B en el mismo recorte: si hay una cita Y se reescribe la oración, es Caso B (la cita viaja dentro del bloque nuevo).
- No dejes el original y el nuevo concatenados sin flecha.
- No uses `\nuevo{}` suelto: `\cambio` / `\despues` / `despuesbloque` cubren el caso.
- No “mejores” estilo, gramática ni contenido fuera de la lista de cambios pedida.
- No toques `Presentacion-original`.
- No dejes la versión de entrega con `\antes`, `\cambio`, flechas, leyenda, `(inclusión)` ni renglones vacíos de marca.
- No entregues un PDF marcado como si fuera el de presentación.

## Cómo se deriva la versión LIMPIA (`Presentacion-con-cambios`)

Partí del `main.tex` YA MARCADO de verificación. Generá un `main.tex` nuevo en `Presentacion-con-cambios` aplicando las transformaciones de [limpio.md](limpio.md), sin excepción.

La versión limpia debe poder leerse como anteproyecto final: un solo hilo de texto, citas APA, sin rastro de corrección.

## Compilación (las dos, en este orden)

En cada carpeta, por separado (verificación primero, después presentación). No uses `latexmk` si no hay perl; usá `pdflatex` + `biber`:

```
pdflatex -interaction=nonstopmode main.tex
biber main
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex
```

Luego copiá `main.pdf` → `Anteproyecto.pdf` (PowerShell: `Copy-Item -Force main.pdf Anteproyecto.pdf`).

Confirmá que `Presentacion-original/Anteproyecto.pdf` no cambió de fecha.

## Orden de trabajo

1. Clasificá cada ítem de la lista como A, B o C.
2. Localizá el ancla exacta en `Presentacion-verificacion-cambios/main.tex` (búsqueda literal del original). Si el ancla ya está marcada de una oleada anterior, reemplazá esa marca: el original visible debe ser el texto de `Presentacion-original` (o el de la oleada previa, si el usuario lo indica). No apiles dos flechas sobre el mismo recorte.
3. Aplicá el formato del caso en verificación.
4. Si hay clave `.bib`, verificá que el paper exista y que el claim del párrafo coincida con lo que el paper sostiene. Caso C en ambos `.bib`.
5. Derivá `Presentacion-con-cambios/main.tex` con las reglas de “versión limpia”.
6. Compilá verificación → `Anteproyecto.pdf`. Compilá presentación → `Anteproyecto.pdf`.
7. En el chat, listá:
   - ítem → caso A/B/C → archivo tocado
   - ruta del PDF de verificación
   - ruta del PDF de presentación
   - confirmación de que `Presentacion-original` no se tocó
   No hace falta re-explicar el prompt.

## Lista de cambios a aplicar

La lista la pega el usuario en el chat (cada ítem con el texto original citado y el texto destino). Si un ítem es solo `.bib`, marcarlo como Caso C.
