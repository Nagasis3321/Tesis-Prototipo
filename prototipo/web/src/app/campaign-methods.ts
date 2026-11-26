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

/** Tope de desbalance (espejo de seed.py). */
export const USER_EXPOSURE_MAX_SPREAD = 7;
export const GLOBAL_EXPOSURE_MAX_SPREAD = 20;

/** BIBD(6,3,2): cada técnica 5 veces; cada par co-aparece 2 veces. */
const BIBD_6_3_2_BLOCKS: ReadonlyArray<readonly [number, number, number]> = [
  [0, 1, 2],
  [0, 1, 3],
  [0, 2, 4],
  [0, 3, 5],
  [0, 4, 5],
  [1, 2, 5],
  [1, 3, 4],
  [1, 4, 5],
  [2, 3, 4],
  [2, 3, 5],
];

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

function spread(counts: Record<string, number>, keys: string[]): number {
  if (!keys.length) {
    return 0;
  }
  const vals = keys.map((k) => counts[k] ?? 0);
  return Math.max(...vals) - Math.min(...vals);
}

function pairKey(a: string, b: string): string {
  return a <= b ? `${a}||${b}` : `${b}||${a}`;
}

function tripleKey(triple: string[]): string {
  return [...triple].sort().join("|");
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

export function compressionCut(
  tokensReceived?: number | null,
  tokensReducedTo?: number | null,
): number | null {
  if (tokensReceived == null || tokensReducedTo == null || tokensReceived <= 0) {
    return null;
  }
  return Math.max(0, Math.min(1, 1 - tokensReducedTo / tokensReceived));
}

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

/** Plan de 10 ternas BIBD(6,3,2) permutado por seed. */
export function freezeSixComparePlan(seed: string): string[][] {
  const labels = shuffleMethods([...CANONICAL_COMPARE], `${seed}|labels`);
  const blockIds = shuffleMethods(
    BIBD_6_3_2_BLOCKS.map((_, i) => String(i)),
    `${seed}|blocks`,
  );
  return blockIds.map((id) => {
    const idxs = BIBD_6_3_2_BLOCKS[Number(id)];
    return idxs.map((i) => labels[i]);
  });
}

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

export function compareTripleBalanced(
  pool: string[],
  turn: number,
  seed = "",
  userCounts: Record<string, number> | null = null,
  globalCounts: Record<string, number> = {},
  usedTriples: string[][] | null = null,
  userMaxSpread = USER_EXPOSURE_MAX_SPREAD,
  globalMaxSpread = GLOBAL_EXPOSURE_MAX_SPREAD,
): string[] {
  const unique: string[] = [];
  for (const id of pool) {
    if (id && !unique.includes(id)) {
      unique.push(id);
    }
  }
  if (unique.length <= COMPARE_PARALLEL) {
    return unique;
  }

  const isFreezeSix =
    unique.length === CANONICAL_COMPARE.length &&
    CANONICAL_COMPARE.every((id) => unique.includes(id));

  const prior =
    usedTriples == null ? null : usedTriples.map((t) => [...t]);
  if (isFreezeSix) {
    const histN = prior != null ? prior.length : 0;
    const bibdIdx = Math.max(histN, Math.max(0, turn));
    if (bibdIdx < BIBD_6_3_2_BLOCKS.length) {
      return freezeSixComparePlan(seed || "elm")[bibdIdx];
    }
  }

  let history = prior;
  if (history == null) {
    history = isFreezeSix ? freezeSixComparePlan(seed || "elm") : [];
  }

  const baseUser: Record<string, number> = {};
  const baseGlobal: Record<string, number> = {};
  for (const m of unique) {
    baseUser[m] = userCounts?.[m] ?? 0;
    baseGlobal[m] = globalCounts[m] ?? 0;
  }
  if (userCounts == null) {
    for (const triple of history) {
      for (const mid of triple) {
        if (mid in baseUser) {
          baseUser[mid] += 1;
        }
      }
    }
  }

  const pairCounts: Record<string, number> = {};
  const tripleCounts: Record<string, number> = {};
  for (const triple of history) {
    const key = tripleKey(triple);
    tripleCounts[key] = (tripleCounts[key] ?? 0) + 1;
    const sorted = [...triple].sort();
    for (let i = 0; i < sorted.length; i++) {
      for (let j = i + 1; j < sorted.length; j++) {
        const pk = pairKey(sorted[i], sorted[j]);
        pairCounts[pk] = (pairCounts[pk] ?? 0) + 1;
      }
    }
  }

  const allPairs: string[] = [];
  for (let i = 0; i < unique.length; i++) {
    for (let j = i + 1; j < unique.length; j++) {
      allPairs.push(pairKey(unique[i], unique[j]));
    }
  }

  const combos = combinations(unique, COMPARE_PARALLEL);
  type Ranked = { score: number[]; combo: string[] };
  const ranked: Ranked[] = [];
  for (const combo of combos) {
    const u = { ...baseUser };
    const g = { ...baseGlobal };
    for (const mid of combo) {
      u[mid] += 1;
      g[mid] += 1;
    }
    const userSpread = spread(u, unique);
    const globalSpread = spread(g, unique);
    const userSum = combo.reduce((acc, m) => acc + baseUser[m], 0);
    const globalSum = combo.reduce((acc, m) => acc + baseGlobal[m], 0);
    const userPenalty = userSpread <= userMaxSpread ? 0 : userSpread;
    const globalPenalty = globalSpread <= globalMaxSpread ? 0 : globalSpread;
    const frozen = tripleKey(combo);
    const tripleReuse = tripleCounts[frozen] ?? 0;
    const pairAfter: number[] = [];
    const sorted = [...combo].sort();
    const pairProjected = { ...pairCounts };
    for (let i = 0; i < sorted.length; i++) {
      for (let j = i + 1; j < sorted.length; j++) {
        const pk = pairKey(sorted[i], sorted[j]);
        const next = (pairCounts[pk] ?? 0) + 1;
        pairAfter.push(next);
        pairProjected[pk] = next;
      }
    }
    const pairMax = pairAfter.length ? Math.max(...pairAfter) : 0;
    const pairSum = pairAfter.reduce((a, b) => a + b, 0);
    const pairVals = allPairs.map((p) => pairProjected[p] ?? 0);
    const pairSpread = pairVals.length ? Math.max(...pairVals) - Math.min(...pairVals) : 0;
    const step = history.length;
    const tie = hashSeed(`${seed}|${step}|${combo.join("|")}`);
    ranked.push({
      score: [
        tripleReuse,
        pairMax,
        pairSpread,
        pairSum,
        userPenalty,
        userSpread,
        userSum,
        globalPenalty,
        globalSpread,
        globalSum,
        tie,
      ],
      combo,
    });
  }
  ranked.sort((a, b) => {
    for (let i = 0; i < a.score.length; i++) {
      if (a.score[i] !== b.score[i]) {
        return a.score[i] - b.score[i];
      }
    }
    return 0;
  });
  return ranked[0].combo;
}

export function coversFreezeSix(methodIds: string[] | null | undefined): boolean {
  const got = new Set((methodIds ?? []).filter(Boolean));
  return CANONICAL_COMPARE.every((id) => got.has(id));
}

export function methodExposureCounts(
  traces: Array<{ methodId?: string | null; participantId?: string | null }>,
  pool: readonly string[] = CANONICAL_COMPARE,
  participantId?: string | null,
): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const m of pool) {
    counts[m] = 0;
  }
  const pid = (participantId || "").trim() || null;
  for (const row of traces) {
    if (pid && (row.participantId || "") !== pid) {
      continue;
    }
    const mid = (row.methodId || "").trim();
    if (mid in counts) {
      counts[mid] += 1;
    }
  }
  return counts;
}

/**
 * Métodos a enviar a POST /v1/compare.
 * 10 gold → BIBD; después → rotación continua (pares/cantidades).
 */
export function campaignMethodsForTurn(
  assignedMethodIds: string[] | null | undefined,
  turn: number,
  seed: string,
  cap = COMPARE_PARALLEL,
  userCounts?: Record<string, number> | null,
  globalCounts?: Record<string, number>,
  usedTriples?: string[][] | null,
): string[] {
  const assigned = (assignedMethodIds ?? []).filter(Boolean);
  const pool = coversFreezeSix(assigned) ? assigned : [...CANONICAL_COMPARE];
  const triple = compareTripleBalanced(
    pool,
    turn,
    seed,
    userCounts === undefined ? null : userCounts,
    globalCounts ?? {},
    usedTriples === undefined ? null : usedTriples,
  ).slice(0, cap);
  const step = usedTriples != null ? usedTriples.length : turn;
  return shuffleMethods(triple, `${seed || "elm"}-${step}`);
}
