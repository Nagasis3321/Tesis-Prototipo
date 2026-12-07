/** Diff por palabras S4 → S5 agrupado por sección de origen (LCS). */

export type DiffKind = "keep" | "del" | "add";

export interface DiffSegment {
  kind: DiffKind;
  text: string;
}

export interface PassageDiff {
  index: number;
  label: string;
  segments: DiffSegment[];
  words: number;
  kept: number;
  removed: number;
  added: number;
}

export interface DiffResult {
  groups: PassageDiff[];
  words: number;
  kept: number;
  removed: number;
  added: number;
}

export interface HighlightSegment {
  text: string;
  hit: boolean;
}

const MAX_CELLS = 6_000_000;

export function foldText(value: string): string {
  return (value || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

function tokens(text: string): string[] {
  return (text || "").match(/\S+\s*/g) || [];
}

function key(token: string): string {
  return foldText(token.trim()).replace(/^[^\p{L}\p{N}$]+|[^\p{L}\p{N}%]+$/gu, "");
}

/** Pares (i, j) alineados por LCS; con textos enormes cae a avance codicioso. */
function align(a: string[], b: string[]): Array<[number, number]> {
  const n = a.length;
  const m = b.length;
  if (!n || !m) {
    return [];
  }
  if (n * m > MAX_CELLS) {
    return greedyAlign(a, b);
  }
  const width = m + 1;
  const dp = new Uint16Array((n + 1) * width);
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      dp[i * width + j] =
        a[i] === b[j]
          ? dp[(i + 1) * width + j + 1] + 1
          : Math.max(dp[(i + 1) * width + j], dp[i * width + j + 1]);
    }
  }
  const pairs: Array<[number, number]> = [];
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) {
      pairs.push([i, j]);
      i++;
      j++;
    } else if (dp[(i + 1) * width + j] >= dp[i * width + j + 1]) {
      i++;
    } else {
      j++;
    }
  }
  return pairs;
}

function greedyAlign(a: string[], b: string[]): Array<[number, number]> {
  const pairs: Array<[number, number]> = [];
  let j = 0;
  for (let i = 0; i < a.length && j < b.length; i++) {
    const hit = b.indexOf(a[i], j);
    if (hit >= 0 && hit - j < 40) {
      pairs.push([i, hit]);
      j = hit + 1;
    }
  }
  return pairs;
}

function push(segments: DiffSegment[], kind: DiffKind, text: string): void {
  const last = segments[segments.length - 1];
  if (last && last.kind === kind) {
    last.text += text;
  } else {
    segments.push({ kind, text });
  }
}

/**
 * `sources`: textos S4 en orden (una entrada por sección/pasaje).
 * `target`: texto S5 de la técnica. Lo agregado se asigna a la sección S4 vecina.
 */
export function diffBySource(
  sources: Array<{ label: string; text: string }>,
  target: string,
): DiffResult {
  const srcTokens: string[] = [];
  const srcGroup: number[] = [];
  sources.forEach((src, gi) => {
    for (const tok of tokens(src.text)) {
      srcTokens.push(tok);
      srcGroup.push(gi);
    }
  });
  const dstTokens = tokens(target);
  const pairs = align(srcTokens.map(key), dstTokens.map(key));

  const groups: PassageDiff[] = sources.map((src, index) => ({
    index,
    label: src.label,
    segments: [],
    words: 0,
    kept: 0,
    removed: 0,
    added: 0,
  }));
  if (!groups.length) {
    return { groups, words: 0, kept: 0, removed: 0, added: 0 };
  }
  let i = 0;
  let j = 0;
  let lastKept = -1;
  for (const [pi, pj] of [...pairs, [srcTokens.length, dstTokens.length] as [number, number]]) {
    const addGroup = lastKept >= 0 ? lastKept : (srcGroup[Math.min(pi, srcTokens.length - 1)] ?? 0);
    while (j < pj) {
      const g = groups[addGroup];
      push(g.segments, "add", dstTokens[j]);
      g.added++;
      j++;
    }
    while (i < pi) {
      const g = groups[srcGroup[i]];
      push(g.segments, "del", srcTokens[i]);
      g.words++;
      g.removed++;
      i++;
    }
    if (pi < srcTokens.length) {
      lastKept = srcGroup[pi];
      const g = groups[lastKept];
      push(g.segments, "keep", dstTokens[pj]);
      g.words++;
      g.kept++;
      i = pi + 1;
      j = pj + 1;
    }
  }
  const sum = (f: (g: PassageDiff) => number) => groups.reduce((acc, g) => acc + f(g), 0);
  return {
    groups,
    words: sum((g) => g.words),
    kept: sum((g) => g.kept),
    removed: sum((g) => g.removed),
    added: sum((g) => g.added),
  };
}

/** Marca palabras cuya forma sin tildes empieza con algún stem buscado. */
export function highlightTerms(text: string, stems: string[]): HighlightSegment[] {
  const clean = stems.map((s) => foldText(s)).filter((s) => s.length >= 3);
  if (!clean.length) {
    return [{ text, hit: false }];
  }
  const out: HighlightSegment[] = [];
  for (const piece of (text || "").split(/([\p{L}\p{N}]+)/u)) {
    if (!piece) {
      continue;
    }
    const folded = foldText(piece);
    const hit = clean.some((s) => folded.startsWith(s));
    const last = out[out.length - 1];
    if (last && last.hit === hit) {
      last.text += piece;
    } else {
      out.push({ text: piece, hit });
    }
  }
  return out;
}

interface TechniqueDoc {
  what: string;
  expect: string;
}

const STEP_DOCS: Record<string, TechniqueDoc> = {
  identity: {
    what: "Control: no modifica el contexto S4.",
    expect: "Todo conservado (0 % eliminado). Si aparece tachado, hay una diferencia de empaquetado, no de la técnica.",
  },
  truncate_chars: {
    what: "Corta el texto al llegar al tope de caracteres.",
    expect: "Final del contexto tachado en bloque; el comienzo intacto.",
  },
  rerank: {
    what: "Reordena los pasajes por similitud con la pregunta (cross-encoder); no borra texto.",
    expect: "Mismo texto en otro orden: un pasaje movido se ve como tachado en su lugar original y agregado (verde) en el nuevo.",
  },
  pruning: {
    what: "Poda de oraciones query-aware: descarta oraciones/viñetas poco relacionadas con la pregunta.",
    expect: "Tachado por oraciones o viñetas completas; las líneas con los términos de la pregunta deberían quedar.",
  },
  llmlingua2: {
    what: "LLMLingua-2: clasificador token a token que elimina palabras poco informativas.",
    expect: "Tachado salpicado palabra por palabra (artículos, conectores, signos). Números, montos, URLs y nombres deberían sobrevivir.",
  },
  summarization: {
    what: "Resumen: selecciona y reescribe contenido relevante.",
    expect: "Mucho verde = texto que no estaba literal en S4 (reescrito o generado). Verificá que no invente datos.",
  },
  recomp: {
    what: "RECOMP extractivo: elige las oraciones más útiles para la pregunta.",
    expect: "Oraciones completas conservadas o tachadas; sin texto nuevo.",
  },
};

const SEQUENCE_STEPS: Record<string, string[]> = {
  rerank_then_llmlingua2: ["rerank", "llmlingua2"],
  rerank_then_truncate: ["rerank", "truncate_chars"],
  rerank_then_pruning: ["rerank", "pruning"],
  rerank_then_summarization: ["rerank", "summarization"],
  pruning_then_truncate: ["pruning", "truncate_chars"],
  llmlingua2_then_truncate: ["llmlingua2", "truncate_chars"],
  summarization_then_truncate: ["summarization", "truncate_chars"],
  pruning_then_llmlingua2: ["pruning", "llmlingua2"],
  pruning_then_summarization: ["pruning", "summarization"],
};

export function techniqueDoc(id: string): TechniqueDoc {
  const key = (id || "").trim();
  if (STEP_DOCS[key]) {
    return STEP_DOCS[key];
  }
  const steps = SEQUENCE_STEPS[key] || key.split(/_then_|_/).filter((s) => STEP_DOCS[s]);
  const docs = steps.map((s) => STEP_DOCS[s]).filter(Boolean);
  if (!docs.length) {
    return { what: "Técnica S5 sin descripción en la vista.", expect: "Compará tachado (eliminado) y verde (agregado)." };
  }
  return {
    what: docs.map((d, i) => `${i + 1}) ${d.what}`).join(" "),
    expect: docs.map((d) => d.expect).join(" Luego: "),
  };
}
