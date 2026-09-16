/** Pool freeze_six: mismas ids que `prototipo.lab.seed.CANONICAL_COMPARE`. */
export const CANONICAL_COMPARE = [
  "identity",
  "truncate_chars",
  "llmlingua2",
  "pruning",
  "rerank_then_llmlingua2",
  "rerank_then_summarization",
] as const;

export const COMPARE_PARALLEL = 3;

/** Combinaciones C(n,k) en orden estable (misma lógica que `compare_triple` en Python). */
function combinations(items: string[], k: number): string[][] {
  const out: string[][] = [];
  const walk = (start: number, acc: string[]) => {
    if (acc.length === k) {
      out.push([...acc]);
      return;
    }
    for (let i = start; i < items.length; i++) {
      acc.push(items[i]);
      walk(i + 1, acc);
      acc.pop();
    }
  };
  walk(0, []);
  return out;
}

function hashSeed(seed: string): number {
  let h = 2166136261 >>> 0;
  for (const ch of seed) {
    h ^= ch.charCodeAt(0);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return h >>> 0;
}

/** Baraja etiquetas A/B/C. Misma aritmética uint32 que `shuffle_methods` en Python. */
export function shuffleMethods(items: string[], seed: string): string[] {
  const copy = [...items];
  let h = hashSeed(seed);
  for (let i = copy.length - 1; i > 0; i--) {
    h = (Math.imul(h, 1664525) + 1013904223) >>> 0;
    const j = h % (i + 1);
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

/** Recorte 0–1 del contexto (1 = se tiró todo). */
export function compressionCut(
  tokensReceived?: number | null,
  tokensReducedTo?: number | null,
): number | null {
  if (tokensReceived == null || tokensReducedTo == null || tokensReceived <= 0) {
    return null;
  }
  return Math.max(0, Math.min(1, 1 - tokensReducedTo / tokensReceived));
}

/**
 * Evita pegar "Sin reducción" a un brazo recortado o "Truncado" a uno intacto.
 * identity deja el contexto; truncate_chars sobre un retrieve largo recorta fuerte.
 */
export function methodFitsCompression(
  methodId: string,
  tokensReceived?: number | null,
  tokensReducedTo?: number | null,
): boolean {
  const cut = compressionCut(tokensReceived, tokensReducedTo);
  if (cut == null) {
    return true;
  }
  const id = (methodId || "").trim();
  if (id === "identity") {
    return cut < 0.2;
  }
  if (id === "truncate_chars") {
    return cut > 0.4;
  }
  return true;
}

/**
 * Terna del turno: rota sobre C(pool, 3) para cubrir las 6 políticas.
 * Si el pool tiene ≤3, las usa todas.
 */
export function compareTriple(pool: string[], turn: number, seed = ""): string[] {
  const unique: string[] = [];
  for (const id of pool) {
    if (id && !unique.includes(id)) {
      unique.push(id);
    }
  }
  if (unique.length <= COMPARE_PARALLEL) {
    return unique;
  }
  const combos = combinations(unique, COMPARE_PARALLEL);
  const idx = (hashSeed(seed) + Math.max(0, turn)) % combos.length;
  return combos[idx];
}

/** True si el bloque asignado ya cubre las 6 políticas congeladas. */
export function coversFreezeSix(methodIds: string[] | null | undefined): boolean {
  const got = new Set((methodIds ?? []).filter(Boolean));
  return CANONICAL_COMPARE.every((id) => got.has(id));
}

/**
 * Métodos a enviar a POST /v1/compare en el turno gold actual.
 * Si el participante aún tiene el bloque viejo de 3, usa freeze_six completo
 * para que la rotación C(6,3) cubra las 6 políticas.
 */
export function campaignMethodsForTurn(
  assignedMethodIds: string[] | null | undefined,
  turn: number,
  seed: string,
  cap = COMPARE_PARALLEL,
): string[] {
  const assigned = (assignedMethodIds ?? []).filter(Boolean);
  const pool = coversFreezeSix(assigned) ? assigned : [...CANONICAL_COMPARE];
  const triple = compareTriple(pool, turn, seed).slice(0, cap);
  return shuffleMethods(triple, `${seed || "elm"}-${turn}`);
}
