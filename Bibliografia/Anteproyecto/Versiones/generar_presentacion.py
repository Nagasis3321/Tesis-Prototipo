# -*- coding: utf-8 -*-
"""Genera dos anteproyectos de presentación (sin marcas) a partir de Version-22."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

SRC = Path(r"d:\Tesis\Bibliografia\Anteproyecto\Versiones\Version-22-entrega-tutor")
BASE = Path(r"d:\Tesis\Bibliografia\Anteproyecto\Versiones")
ORIG_DIR = BASE / "Presentacion-original"
CAMB_DIR = BASE / "Presentacion-con-cambios"

PREAMBLE_MARKUP = r"""\usepackage[normalem]{ulem}

% --- APA 7 (biblatex) ---
\usepackage[style=apa,backend=biber,sortcites=true,language=spanish]{biblatex}
\addbibresource{bibliografia.bib}

\usepackage[hidelinks]{hyperref}

% ============================================================
% MARCA DE CAMBIOS (entrega al tutor)
% - Cita: solo la referencia original (negrita+subrayado) y la nueva (azul)
% - Oración: solo las oraciones que cambian, en su lugar
% ============================================================
\definecolor{TextoNuevo}{RGB}{0,90,180}
\newcommand{\nuevo}[1]{{\color{TextoNuevo}#1}}
% Marca puntual, dentro de la oración (citas o un giro corto)
\newcommand{\antes}[1]{\textbf{\uline{#1}}}
\newcommand{\despues}[1]{{\color{TextoNuevo}#1}}
% Oración o fórmula que debe leerse como bloque
\newcommand{\antespar}[1]{%
	\par\addvspace{0.45em}%
	\begingroup\sloppy\raggedright\bfseries
	\noindent\uline{#1}\par
	\endgroup
	\addvspace{0.25em}%
}
\newcommand{\despuespar}[1]{%
	\noindent{\color{TextoNuevo}#1}%
	\par\addvspace{0.7em}%
}
\newenvironment{despuesbloque}{%
	\par\addvspace{0.25em}%
	\begingroup\color{TextoNuevo}%
}{%
	\endgroup\par\addvspace{0.7em}%
}
"""

PREAMBLE_CLEAN = r"""% --- APA 7 (biblatex) ---
\usepackage[style=apa,backend=biber,sortcites=true,language=spanish]{biblatex}
\addbibresource{bibliografia.bib}

\usepackage[hidelinks]{hyperref}
"""

LEYENDA = r"""	\noindent\fcolorbox{TextoNuevo}{blue!6!white}{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{%
	\textbf{\color{TextoNuevo} Leyenda de esta entrega}\\
	Se marca \textbf{solo} lo que cambia, en su lugar exacto.\\
	Cita: \textbf{\uline{referencia original}} y al lado \textcolor{TextoNuevo}{la cita nueva}.\\
	Oración: \textbf{\uline{oración original}} y debajo \textcolor{TextoNuevo}{la oración (o las oraciones) ya corregida}. El resto del párrafo queda en negro.
	}}
	\vspace{0.8em}
	
"""

COSINE_BLOCK = r"""	\antespar{Relevancia de la respuesta = (1/N) suma de cos s similitud($E_{gi}$, $E_o$). Relevancia de la respuesta = (1/N) suma de ($E_{gi} \cdot E_o$) / ($\lVert E_{gi}\rVert \cdot \lVert E_o\rVert$).}
	\begin{despuesbloque}
	\[
	\text{Relevancia de la respuesta} = \frac{1}{N} \sum_{i=1}^{N} \cos(E_{gi}, E_o) = \frac{1}{N} \sum_{i=1}^{N} \frac{E_{gi} \cdot E_o}{\| E_{gi} \| \cdot \| E_o \|}
	\]
	\end{despuesbloque}"""

COSINE_ORIG = r"""	\[
	\text{Relevancia de la respuesta} = \frac{1}{N} \sum_{i=1}^{N} \cos s \text{ similitud}(E_{gi}, E_o)
	\]
	\[
	\text{Relevancia de la respuesta} = \frac{1}{N} \sum_{i=1}^{N} \frac{E_{gi} \cdot E_o}{\| E_{gi} \| \cdot \| E_o \|}
	\]"""

COSINE_CAMB = r"""	\[
	\text{Relevancia de la respuesta} = \frac{1}{N} \sum_{i=1}^{N} \cos(E_{gi}, E_o) = \frac{1}{N} \sum_{i=1}^{N} \frac{E_{gi} \cdot E_o}{\| E_{gi} \| \cdot \| E_o \|}
	\]"""

DELTA_BLOCK = r"""	\antespar{\mbox{$C = C_0 - C_{comp}$}}
	\begin{despuesbloque}
	\[
	\Delta C = C_0 - C_{comp}
	\]
	\end{despuesbloque}"""

DELTA_ORIG = r"""	\[
	C = C_0 - C_{comp}
	\]"""

DELTA_CAMB = r"""	\[
	\Delta C = C_0 - C_{comp}
	\]"""

SIN_REF = {
    "(sin referencia)",
    "sin referencia",
    "(sin cita)",
    "sin cita",
}


def extract_group(s: str, i: int) -> tuple[str, int]:
    assert s[i] == "{"
    depth = 0
    start = i + 1
    j = i
    while j < len(s):
        ch = s[j]
        if ch == "\\" and j + 1 < len(s):
            j += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[start:j], j + 1
        j += 1
    raise ValueError(f"Llave sin cerrar en índice {i}")


def unwrap_mbox(arg: str) -> str:
    arg = arg.strip()
    m = re.fullmatch(r"\\mbox\{(.*)\}", arg, flags=re.DOTALL)
    if m:
        return m.group(1).strip()
    return arg


def clean_antes(arg: str) -> str:
    arg = unwrap_mbox(arg)
    if arg.strip() in SIN_REF:
        return ""
    return arg


def apply_pairs(text: str, mode: str) -> str:
    if mode == "original":
        text = text.replace(
            r"\antespar{El marco teórico}"
            "\n\t\\section{\\textcolor{TextoNuevo}{Marco teórico}}",
            r"\section{El marco teórico}",
        )
        text = text.replace(
            r"\antespar{XRAG (Cross-encoder re-ranking)}"
            "\n\t\\subsubsection{\\textcolor{TextoNuevo}{Re-ranking con Cross-Encoder}}",
            r"\subsubsection{XRAG (Cross-encoder re-ranking)}",
        )
        text = text.replace(COSINE_BLOCK, COSINE_ORIG)
        text = text.replace(DELTA_BLOCK, DELTA_ORIG)
    else:
        text = text.replace(
            r"\antespar{El marco teórico}"
            "\n\t\\section{\\textcolor{TextoNuevo}{Marco teórico}}",
            r"\section{Marco teórico}",
        )
        text = text.replace(
            r"\antespar{XRAG (Cross-encoder re-ranking)}"
            "\n\t\\subsubsection{\\textcolor{TextoNuevo}{Re-ranking con Cross-Encoder}}",
            r"\subsubsection{Re-ranking con Cross-Encoder}",
        )
        text = text.replace(COSINE_BLOCK, COSINE_CAMB)
        text = text.replace(DELTA_BLOCK, DELTA_CAMB)
    return text


def strip_commands(text: str, mode: str) -> str:
    cmds_antes = ("\\antespar{", "\\antes{")
    cmds_despues = ("\\despuespar{", "\\despues{", "\\nuevo{")
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("\\begin{despuesbloque}", i):
            start = i + len("\\begin{despuesbloque}")
            end = text.find("\\end{despuesbloque}", start)
            if end < 0:
                raise ValueError("despuesbloque sin cierre")
            inner = text[start:end]
            if mode == "changed":
                out.append(inner)
            i = end + len("\\end{despuesbloque}")
            continue
        hit = None
        keep = False
        for cmd in cmds_antes:
            if text.startswith(cmd, i):
                hit = cmd
                keep = mode == "original"
                break
        if hit is None:
            for cmd in cmds_despues:
                if text.startswith(cmd, i):
                    hit = cmd
                    keep = mode == "changed"
                    break
        if hit:
            arg, nxt = extract_group(text, i + len(hit) - 1)
            if keep:
                piece = clean_antes(arg) if "antes" in hit else arg
                out.append(piece)
            i = nxt
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def polish(text: str) -> str:
    text = text.replace(PREAMBLE_MARKUP, PREAMBLE_CLEAN)
    text = text.replace(LEYENDA, "")
    text = text.replace(
        "\t% Negro+subrayado = fragmento original. Azul = fragmento nuevo. El resto no se toca.\n\t\n\t\n",
        "\t\n",
    )
    text = re.sub(r"\\textcolor\{TextoNuevo\}\{([^}]*)\}", r"\1", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r"\(sin referencia\)", "", text)
    text = re.sub(r"sin referencia", "", text)
    text = re.sub(r" +([.,;:])", r"\1", text)
    text = re.sub(r" +\)", r")", text)
    text = re.sub(r"\( ", r"(", text)
    return text


def cite_keys(tex: str) -> set[str]:
    keys: set[str] = set()
    for m in re.finditer(r"\\(?:paren|text)cite(?:\[[^\]]*\])?\{([^}]+)\}", tex):
        for k in m.group(1).split(","):
            keys.add(k.strip())
    return keys


def bib_keys(bib: str) -> set[str]:
    return set(re.findall(r"@\w+\{([^,]+),", bib))


def write_version(dest: Path, tex: str, bib: str) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "main.tex").write_text(tex, encoding="utf-8")
    (dest / "bibliografia.bib").write_text(bib, encoding="utf-8")
    media_src = SRC / "media"
    media_dst = dest / "media"
    if media_dst.exists():
        shutil.rmtree(media_dst)
    shutil.copytree(media_src, media_dst)


def main() -> None:
    raw = (SRC / "main.tex").read_text(encoding="utf-8")
    bib = (SRC / "bibliografia.bib").read_text(encoding="utf-8")

    orig = polish(strip_commands(apply_pairs(raw, "original"), "original"))
    camb = polish(strip_commands(apply_pairs(raw, "changed"), "changed"))

    for name, tex in (("original", orig), ("con-cambios", camb)):
        leftover = []
        for token in (
            "\\antes{",
            "\\despues{",
            "\\antespar",
            "\\despuespar",
            "\\nuevo{",
            "TextoNuevo",
            "sin referencia",
            "\\uline",
            "despuesbloque",
            "Leyenda de esta entrega",
        ):
            if token in tex:
                leftover.append(token)
        if leftover:
            raise SystemExit(f"{name}: quedan marcas {leftover}")

    bibk = bib_keys(bib)
    missing_o = cite_keys(orig) - bibk
    missing_c = cite_keys(camb) - bibk
    if missing_o or missing_c:
        raise SystemExit(f"Citas sin entrada .bib: original={missing_o} cambios={missing_c}")

    write_version(ORIG_DIR, orig, bib)
    write_version(CAMB_DIR, camb, bib)

    (ORIG_DIR / "README.md").write_text(
        "# Presentación — original\n\nEstado previo a las correcciones de lógica y citas. "
        "PDF de presentación (sin marcas, sin color).\n",
        encoding="utf-8",
    )
    (CAMB_DIR / "README.md").write_text(
        "# Presentación — con cambios\n\nMismas correcciones ya aplicadas. "
        "PDF de presentación (sin marcas, sin color).\n",
        encoding="utf-8",
    )
    print("OK original citas:", sorted(cite_keys(orig)))
    print("OK cambios citas:", sorted(cite_keys(camb)))
    print("Citas solo en cambios:", sorted(cite_keys(camb) - cite_keys(orig)))
    print("Citas solo en original:", sorted(cite_keys(orig) - cite_keys(camb)))


if __name__ == "__main__":
    main()
