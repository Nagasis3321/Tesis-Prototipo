# Macros de marca (solo verificación)

Insertar en `Presentacion-verificacion-cambios/main.tex` debajo de `hyperref`. Si `TextoNuevo` no es `{0,170,210}`, reemplazalo. Si las macros viejas (`\nuevo`, `\despuespar`, flecha a mano con `\rightarrow\`) siguen definidas, reemplazá el bloque entero por este.

```latex
\usepackage{xcolor}
\usepackage[normalem]{ulem}
```

```latex
% ============================================================
% MARCA DE CAMBIOS (verificación)
% Caso A (corto):  \cambio{original}{nuevo}
% Caso B (largo):  \antespar{original} + despuesbloque
% ============================================================
\definecolor{TextoNuevo}{RGB}{0,170,210}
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
```

`\antespar` ya imprime renglón vacío de arriba + original + flecha. `despuesbloque` imprime celeste + renglón vacío de abajo. No agregues `\flecha` a mano en Caso B.

No definas `\nuevo` ni `\despuespar` en oleadas nuevas.

## Caja de leyenda

Arriba de la ficha o al inicio del contenido. **Solo** en verificación (borrarla al derivar la limpia).

```latex
\noindent\fcolorbox{TextoNuevo}{cyan!8!white}{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{%
\textbf{\color{TextoNuevo} Leyenda de verificación (no es la versión de entrega)}\\
Se marca solo lo que cambia. Este archivo no es la entrega.\\
Corto (citas, títulos, palabras): \antes{texto original}\flecha\despues{texto a actualizar}.\\
Largo o inclusión: renglón vacío, original en negrita subrayada, flecha, bloque celeste, renglón vacío. El resto queda en negro.
}}
```
