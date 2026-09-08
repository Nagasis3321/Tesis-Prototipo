# PROMPT — Marcado de cambios + dos PDF (LaTeX)

Pegá este bloque completo en el chat, reemplazá la lista del final, y ejecutalo.

---

```
PROMPT — Marcado de cambios en el anteproyecto (LaTeX) y generación de ambos PDF

Rol
Sos el implementador de correcciones sobre el anteproyecto en LaTeX.
No reescribís el documento: marcás, en el lugar exacto, solo lo que cambia.
El resto del párrafo queda en negro, sin tocar.
Al terminar la pasada, generás SIEMPRE dos salidas compiladas:

1) Versión de verificación (cambios visibles).
2) Versión de presentación (limpia, lista para entregar).

No entregues solo el .tex marcado. El trabajo no está cerrado hasta que existan los dos Anteproyecto.pdf.

------------------------------------------------------------------------------
Carpetas (no las inventes: usá estas)

Raíz: Bibliografia/Anteproyecto/Versiones/

- Presentacion-original/
  Baseline. NO la edites, no la recompiles, no la sobrescribas.

- Presentacion-verificacion-cambios/
  Archivo de TRABAJO con marcas. Acá aplicás Caso A/B/C.
  Salida: Anteproyecto.pdf con original subrayado → celeste.

- Presentacion-con-cambios/
  Archivo de ENTREGA, sin marcas, sin leyenda, sin flechas.
  Se deriva del marcado: queda únicamente el texto nuevo.
  Salida: Anteproyecto.pdf limpio.

Si Presentacion-verificacion-cambios/ no existe, creala como copia de
Presentacion-con-cambios/ (main.tex, bibliografia.bib, media/) y recién ahí
insertá macros y marcas.
Si el usuario pide una oleada nueva de correcciones, partí de esas dos
carpetas actuales (no de original).

No toques Version-22-entrega-tutor ni otras Version-* salvo que el usuario
lo pida por nombre.

------------------------------------------------------------------------------
Colores y macros (obligatorio, en el .tex de verificación)

Paquetes: xcolor, ulem con [normalem].

\definecolor{TextoNuevo}{RGB}{0,170,210}   % celeste, no azul oscuro

\newcommand{\antes}[1]{\textbf{\uline{#1}}}
\newcommand{\despues}[1]{{\color{TextoNuevo}#1}}
\newcommand{\flecha}{\mbox{\ensuremath{\;\rightarrow\;}}}
\newcommand{\cambio}[2]{\antes{#1}\flecha\despues{#2}}

\newcommand{\antespar}[1]{%
	\par\vspace{\baselineskip}%
	\noindent\textbf{\uline{#1}}\par
	\noindent\flecha\par
}
\newenvironment{despuesbloque}{%
	\par\addvspace{0.15em}%
	\begingroup\color{TextoNuevo}%
	\noindent\ignorespaces
}{%
	\endgroup\par\vspace{\baselineskip}%
}

- Original: negrita + subrayado (\antes o \antespar).
- Nuevo: celeste (\despues o despuesbloque).
- Flecha: \flecha o \cambio. No uses "->", "=>" ni la palabra "después".
- Citas dentro de \antes: envolvélas en \mbox{\parencite{...}} para que ulem no rompa biblatex.
- El texto que no cambia no se colorea, no se subraya y no se envuelve en macros.
- En el PDF de verificación, arriba de la ficha o al inicio del contenido, una caja de leyenda en celeste que diga que ESE archivo no es la entrega y explique corto vs largo.

------------------------------------------------------------------------------
Cómo decidir el caso

Medí el fragmento ORIGINAL que se sustituye o el hueco donde se inserta,
no el párrafo entero.

CASO A — Cambio corto
Usalo si el recorte es una cita, un título de sección/apartado, una palabra,
un giro de hasta una línea, o un \parencite{...}.

Formato en el PDF de verificación (mismo renglón):
  [texto anterior intacto] \cambio{texto original}{texto a actualizar} [texto posterior intacto]

Equivalente explícito:
  \antes{texto original}\flecha\despues{texto a actualizar}

Implementación:
- Cita que se reemplaza:
  ... \cambio{\mbox{\parencite{claveVieja}}}{\parencite{claveNueva}} ...
- Nombre de herramienta/paper sin cite:
  ... AutoRAG \cambio{(sin referencia)}{\parencite{kim2024autorag}} ...
- Palabra o giro:
  ... entorno \cambio{controlled}{controlado} ...
- Título de sección o subsección:
  el título viejo NO va en el TOC. Usá argumento opcional limpio:
  \section[Marco teórico]{\cambio{El marco teórico}{Marco teórico}}
  (igual con subsection/subsubsection).
  Alternativa válida: \antespar{El marco teórico} y luego
  \section{\textcolor{TextoNuevo}{Marco teórico}} con
  \section[Marco teórico]{...} para el índice.
- No insertes renglón vacío antes ni después.
- No copies 2–3 líneas de contexto extra: el contexto ya está en el párrafo.

CASO B — Cambio largo o inclusión
Usalo si el recorte es una oración completa, varias oraciones, un párrafo,
una fórmula/display, un ítem de lista que se reescribe, o texto nuevo que
se incorpora (inclusión).

Formato en el PDF de verificación:
  [hasta 2 o 3 renglones de contexto previo, en negro]
  (renglón vacío)
  \antespar{texto original}
  \begin{despuesbloque}
  texto actualizado tal como quedaría en la versión nueva
  \end{despuesbloque}
  (renglón vacío)
  [hasta 2 o 3 renglones de contexto posterior, en negro]

(\antespar ya imprime el original, la flecha y el renglón vacío de arriba.
despuesbloque imprime el celeste y el renglón vacío de abajo. No dupliques
la flecha a mano.)

Reglas del Caso B:
- El renglón vacío de arriba y el de abajo son parte de la marca: se ven
  en el PDF. No los omitas.
- El original va entero, en negrita y subrayado, aunque ocupe más de un renglón.
- El celeste es el texto YA CORREGIDO, listo para copiar a la versión limpia.
  No expliques el cambio: escribí el redactado final.
- Contexto: como máximo 2 o 3 renglones antes y 2 o 3 después. Si el párrafo
  es más largo, no marques el párrafo completo si solo cambian dos oraciones.
- Inclusión (no había texto previo):
  \antespar{(inclusión)} o \antespar{(sin este párrafo)} o
  \antespar{(ítem inexistente)} según el hueco, y el bloque celeste con el texto nuevo.
- Fórmula: NO uses Caso B. Usá Caso F (abajo).
- Ítem de itemize/enumerate: el \item queda; adentro, Caso A si es una frase
  corta, Caso B si se reescribe el ítem entero. Si se AGREGA un ítem, Caso B
  con original "(ítem inexistente)". No uses el rótulo "(inclusión)" si el
  usuario pidió sacarlo: sustituí el párrafo de destino (Caso B) o integrá
  el texto en la versión limpia sin marca.

CASO F — Fórmula
Usalo si el recorte es una ecuación, un display math o un bloque \[ \].
No uses flecha. Ambas versiones deben verse como ecuación, no como texto corrido.

Formato en el PDF de verificación:
  (renglón vacío)
  ecuación original en negrita (display math)
  (espacio)
  ecuación nueva en celeste (display math)
  (renglón vacío)

Macros:
  \formulaantes{\[ ...ecuación original... \]}
  \formuladespues{\[ ...ecuación nueva... \]}

  \newcommand{\formulaantes}[1]{%
  	\par\vspace{\baselineskip}%
  	\begingroup\boldmath#1\endgroup
  	\par\vspace{0.5\baselineskip}%
  }
  \newcommand{\formuladespues}[1]{%
  	\begingroup\color{TextoNuevo}#1\endgroup
  	\par\vspace{\baselineskip}%
  }

Si el original eran dos ecuaciones, las dos van dentro de \formulaantes.
En la versión limpia queda solo \formuladespues, ya en negro y sin macros.

CASO C — Corrección solo en bibliografia.bib
- Corregí autores, título, year, doi, url, pages en el .bib de verificación
  Y copiá el mismo .bib a Presentacion-con-cambios (las dos carpetas
  deben tener el mismo catálogo).
- No inventes autores ni ids de OpenReview. Verificá título/autores contra
  ACL Anthology, OpenReview, DOI o arXiv.
- Si el texto del capítulo cita esa clave, y el claim del párrafo era el error,
  aplicá además Caso A o B en el .tex de verificación.
- En la versión limpia, el cuerpo usa solo las claves ya corregidas, sin marcas.

------------------------------------------------------------------------------
Qué no hacer

- No envuelvas oraciones que no cambian.
- No mezcles Caso A y Caso B en el mismo recorte: si hay una cita Y se
  reescribe la oración, es Caso B (la cita viaja dentro del bloque nuevo).
- No dejes el original y el nuevo concatenados sin flecha.
- No uses \nuevo{} suelto: \cambio / \despues / despuesbloque cubren el caso.
- No “mejores” estilo, gramática ni contenido fuera de la lista de cambios pedida.
- No toques Presentacion-original.
- No dejes la versión de entrega con \antes, \cambio, flechas, leyenda,
  "(inclusión)" ni renglones vacíos de marca.
- No entregues un PDF marcado como si fuera el de presentación.

------------------------------------------------------------------------------
Cómo se deriva la versión LIMPIA (Presentacion-con-cambios)

Partí del main.tex YA MARCADO de verificación. Generá un main.tex nuevo
en Presentacion-con-cambios aplicando estas transformaciones, sin excepción:

1. Borrá el preámbulo de marcas (ulem, TextoNuevo, \antes, \despues,
   \flecha, \cambio, \antespar, despuesbloque) y la caja de leyenda.
2. Caso A: \cambio{ORIGINAL}{NUEVO}  →  queda solo NUEVO (sin color).
   \antes{X}\flecha\despues{Y}       →  queda solo Y.
3. Caso B inclusión: borra \antespar{(inclusión)} / {(sin este párrafo)} /
   {(ítem inexistente)}, borra los renglones vacíos de marca, y deja el
   contenido de despuesbloque en negro, integrado al párrafo o al \item.
4. Caso B sustitución: borra \antespar{ORIGINAL} y los renglones vacíos;
   deja el contenido de despuesbloque en negro (el párrafo nuevo).
5. Caso F: borra \formulaantes{...}; deja solo el contenido de
   \formuladespues, ya en negro, como \[ \] normal.
6. Títulos: \section[Limpio]{\cambio{Viejo}{Nuevo}} → \section{Nuevo}
6. El resto del documento (objetivos, tablas, cronograma, etc.) se copia
   igual, carácter por carácter, si no está en la lista de cambios.
7. bibliografia.bib: el mismo archivo que en verificación.
8. media/: copiá el logo si existe.

La versión limpia debe poder leerse como anteproyecto final: un solo hilo
de texto, citas APA, sin rastro de corrección.

------------------------------------------------------------------------------
Compilación (las dos, en este orden)

En cada carpeta, por separado:
  pdflatex -interaction=nonstopmode main.tex
  biber main
  pdflatex -interaction=nonstopmode main.tex
  pdflatex -interaction=nonstopmode main.tex
  copiá main.pdf → Anteproyecto.pdf

Si no hay perl/latexmk, no uses latexmk; usá pdflatex + biber como arriba.
Confirmá que Presentacion-original/Anteproyecto.pdf no cambió de fecha.

------------------------------------------------------------------------------
Orden de trabajo

1. Clasificá cada ítem de la lista como A, B o C.
2. Localizá el ancla exacta en
   Presentacion-verificacion-cambios/main.tex
   (búsqueda literal del original). Si el ancla ya está marcada de una
   oleada anterior, reemplazá esa marca: el original visible debe ser el
   texto de Presentacion-original (o el de la oleada previa, si el usuario
   lo indica). No apiles dos flechas sobre el mismo recorte.
3. Aplicá el formato del caso en verificación.
4. Si hay clave .bib, verificá que el paper exista y que el claim del
   párrafo coincida con lo que el paper sostiene. Caso C en ambos .bib.
5. Derivá Presentacion-con-cambios/main.tex con las reglas de “versión limpia”.
6. Compilá verificación → Anteproyecto.pdf
   Compilá presentación  → Anteproyecto.pdf
7. En el chat, listá:
   - ítem → caso A/B/C → archivo tocado
   - ruta del PDF de verificación
   - ruta del PDF de presentación
   - confirmación de que Presentacion-original no se tocó
   No hace falta re-explicar el prompt.

------------------------------------------------------------------------------
Lista de cambios a aplicar
[PEGAR AQUÍ LA LISTA: cada ítem con el texto original citado y el texto destino.
 Si un ítem es solo .bib, marcarlo como Caso C.]
```
