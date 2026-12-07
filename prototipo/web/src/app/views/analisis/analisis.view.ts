import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { TipComponent } from "../../components/tip/tip.component";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { LabStore } from "../../lab.store";
import { methodLabel } from "../../method-label";
import { formatApiError } from "../../error-report";

type TabId = "fidelity" | "human" | "efficiency" | "operability" | "synthesis";

interface DecisionRow {
  policyId: string;
  rol?: string;
  [key: string]: unknown;
}

interface ScenarioCard {
  id: string;
  title: string;
  confidence: string;
  evidence: string;
  whyPlain?: string;
  rulePlain?: string;
  implication?: string;
}

interface DecisionWindow {
  id: string;
  order: number;
  title: string;
  surface: string;
  description: string;
  rows?: DecisionRow[];
  activeScenarios?: ScenarioCard[];
  gateSurvivors?: string[];
  lexicographicRanking?: Array<{
    rank: number;
    policyId: string;
    winRate?: number | null;
    likertMean?: number | null;
    reduction?: number | null;
    operabilityScore?: number | null;
  }>;
  recommendation?: {
    primaryPolicyId?: string | null;
    alternatePolicyIds?: string[];
    lines?: string[];
    scenarioIds?: string[];
  };
  criteriaApplied?: Array<{
    order: number;
    id: string;
    label: string;
    rule: string;
  }>;
}

interface DecisionPayload {
  schema: string;
  thresholds?: {
    factRecallMin?: number;
    digitRecallMin?: number;
  };
  sources?: {
    campaign?: { source?: string; nQuestions?: number; generatedAt?: string; path?: string };
    lab?: { nTechniquesWithData?: number };
    freezePolicies?: string[];
  };
  windows?: Record<string, DecisionWindow>;
}

interface ColTip {
  key: string;
  label: string;
  tip: string;
}

@Component({
  selector: "app-analisis-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, TipComponent],
  templateUrl: "./analisis.view.html",
  styleUrl: "./analisis.view.css",
})
export class AnalisisViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  private readonly data = inject(AdminLabDataService);
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly payload = signal<DecisionPayload | null>(null);
  protected readonly tab = signal<TabId>("fidelity");

  protected readonly tabs: Array<{ id: TabId; label: string; hint: string }> = [
    {
      id: "fidelity",
      label: "1 · Fidelidad",
      hint: "¿Conserva hechos y números del trámite? Filtro obligatorio.",
    },
    {
      id: "human",
      label: "2 · Humanos",
      hint: "¿Qué respuesta eligen las personas a ciegas?",
    },
    {
      id: "efficiency",
      label: "3 · Eficiencia",
      hint: "¿Cuánto ahorra tokens, dinero y tiempo?",
    },
    {
      id: "operability",
      label: "4 · Operación",
      hint: "¿Qué tan fácil es desplegar y mantener la técnica?",
    },
    {
      id: "synthesis",
      label: "5 · Síntesis",
      hint: "Qué escenario estamos viviendo y qué conviene recomendar.",
    },
  ];

  protected readonly fidelityCols: ColTip[] = [
    {
      key: "rank",
      label: "#",
      tip: "Orden de mejor a peor según el hard gate (pasa primero; luego hechos+dígitos).",
    },
    {
      key: "policy",
      label: "Técnica",
      tip: "Política S5 del freeze (nombre legible + id técnico).",
    },
    {
      key: "fact",
      label: "Hechos",
      tip: "fact_recall: fracción de datos must_keep que siguen en el contexto comprimido. Fórmula: |must_keep ∩ texto| / |must_keep|. Piso ≥ 0,85.",
    },
    {
      key: "digit",
      label: "Números",
      tip: "digit_recall: fracción de secuencias numéricas del original que quedan tras comprimir. Piso ≥ 0,50 (horarios, montos, mesas).",
    },
    {
      key: "validity",
      label: "Validez",
      tip: "validity: mezcla de cobertura de la pregunta y conservación de hechos. No es Likert ni RAGAS.",
    },
    {
      key: "keepsFacts",
      label: "¿Hechos OK?",
      tip: "Sí = fact_recall ≥ 0,85. Sin esto no se recomienda la técnica para trámites.",
    },
    {
      key: "keepsDigits",
      label: "¿Números OK?",
      tip: "Sí = digit_recall ≥ 0,50. Si pierde números, el ciudadano puede recibir un plazo o monto erróneo.",
    },
    {
      key: "saves",
      label: "¿Ahorra?",
      tip: "Sí = el prompt sale más barato que identity (misma salida estimada) o reduce tokens.",
    },
    {
      key: "worth",
      label: "¿Vale comprimir?",
      tip: "worth_it: hechos OK ∧ números OK ∧ ahorra. Heurística de discusión, no es voto humano.",
    },
    {
      key: "gate",
      label: "¿Pasa el filtro?",
      tip: "Hard gate de producción: hechos OK ∧ números OK. Identity es ancla (techo), no candidata.",
    },
  ];

  protected readonly humanCols: ColTip[] = [
    { key: "rank", label: "#", tip: "Orden por preferencia humana (win_rate, luego Likert)." },
    { key: "policy", label: "Técnica", tip: "Política mostrada a ciegas en compare A/B/C." },
    {
      key: "gate",
      label: "Gate",
      tip: "Si ya pasó el hard gate de fidelidad. Solo entre estas se elige recomendación final.",
    },
    {
      key: "n",
      label: "Respuestas",
      tip: "Cantidad de trazas lab con esta técnica (volumen de muestra).",
    },
    {
      key: "wins",
      label: "Veces elegida",
      tip: "Cuántas veces fue la ganadora del compare ciego.",
    },
    {
      key: "wr",
      label: "% elegida",
      tip: "win_rate = veces elegida / total de compares del corte. Más alto = más preferida.",
    },
    {
      key: "likert",
      label: "Nota media",
      tip: "Likert overall 1–5 sobre la respuesta (no sobre el contexto comprimido).",
    },
    {
      key: "util",
      label: "Utilidad",
      tip: "Likert de utilidad percibida (1–5).",
    },
    {
      key: "comp",
      label: "Completitud",
      tip: "Likert de completitud percibida (1–5).",
    },
    {
      key: "data",
      label: "¿Hay datos?",
      tip: "Sí = esta técnica aparece en el laboratorio vivo. Sin datos no se puede ranquear humanos.",
    },
  ];

  protected readonly efficiencyCols: ColTip[] = [
    { key: "rank", label: "#", tip: "Orden: más reducción y ahorro, luego menor latencia." },
    { key: "policy", label: "Técnica", tip: "Política S5 evaluada." },
    {
      key: "gate",
      label: "Gate",
      tip: "Referencia al hard gate: útil para no celebrar ahorro si ya falló fidelidad.",
    },
    {
      key: "red",
      label: "% recortado",
      tip: "reduction = 1 − (tokens_después / tokens_antes). Más alto = prompt más corto.",
    },
    {
      key: "out",
      label: "Tokens finales",
      tip: "Tamaño del contexto ya comprimido (campaña S5). Homónimo distinto al tokens_out del lab.",
    },
    {
      key: "cut",
      label: "Tokens sacados",
      tip: "tokens_cut medio en lab: cuántos tokens se quitaron del contexto.",
    },
    {
      key: "usd",
      label: "USD ahorrado",
      tip: "cost_saved_vs_identity ≈ costo(identity) − costo(técnica). Positivo = ahorra dinero de API.",
    },
    {
      key: "s5",
      label: "ms comprimir",
      tip: "reduce_ms: tiempo solo de S5. Si es muy alto, puede cancelar el beneficio.",
    },
    {
      key: "llm",
      label: "ms modelo",
      tip: "llm_ms: tiempo de generación S6 (medido en lab o estimado en campaña).",
    },
    {
      key: "t0",
      label: "ms total",
      tip: "answer_from_t0_ms: desde que el usuario envió la pregunta hasta la respuesta.",
    },
  ];

  protected readonly operabilityCols: ColTip[] = [
    { key: "rank", label: "#", tip: "Orden: más simple primero (menos score/complejidad)." },
    { key: "policy", label: "Técnica", tip: "Política y rol en el freeze_six." },
    {
      key: "gate",
      label: "Gate",
      tip: "Si pasó fidelidad: entre buenas, preferimos la más simple de operar.",
    },
    {
      key: "steps",
      label: "Pasos",
      tip: "Cantidad de etapas en la cadena YAML (1 = técnica sola).",
    },
    {
      key: "chain",
      label: "Cadena",
      tip: "Orden real de métodos: filtrar docs → comprimir → tope opcional.",
    },
    {
      key: "deps",
      label: "Dependencias",
      tip: "Modelos auxiliares (cross-encoder, Lingua, resumen). Más deps = más frágil en despliegue.",
    },
    {
      key: "cx",
      label: "Complejidad",
      tip: "Escala 1–5 de esfuerzo de despliegue (1 = corte/passthrough; 5 = cascada pesada).",
    },
    {
      key: "score",
      label: "Score op.",
      tip: "Complejidad + penalización si reduce_ms > 200. Más bajo = mejor operabilidad.",
    },
    {
      key: "ms",
      label: "ms S5",
      tip: "Tiempo medio de compresión medido en lab.",
    },
    {
      key: "notes",
      label: "Nota",
      tip: "Resumen operativo en una frase.",
    },
  ];

  protected readonly rankingCols: ColTip[] = [
    { key: "rank", label: "#", tip: "Ranking lexicográfico: humanos → eficiencia → operación." },
    { key: "policy", label: "Técnica", tip: "Solo políticas que pasaron el hard gate." },
    { key: "wr", label: "% elegida", tip: "Preferencia humana ciega." },
    { key: "likert", label: "Nota", tip: "Likert overall medio." },
    { key: "red", label: "% recortado", tip: "Reducción de tokens." },
    { key: "op", label: "Op.", tip: "Score de operabilidad (más bajo mejor)." },
  ];

  protected readonly chips = computed(() => {
    const p = this.payload();
    const camp = p?.sources?.campaign;
    const lab = p?.sources?.lab;
    const out: Array<{ label: string; value: string }> = [];
    if (camp?.source) {
      out.push({ label: "Campaña", value: String(camp.source) });
    }
    if (camp?.nQuestions != null) {
      out.push({ label: "Preguntas gold", value: String(camp.nQuestions) });
    }
    if (lab?.nTechniquesWithData != null) {
      out.push({ label: "Lab", value: `${lab.nTechniquesWithData} técnicas` });
    }
    return out;
  });

  protected readonly synthesis = computed(() => this.payload()?.windows?.["synthesis"] ?? null);

  protected readonly fidelityRows = computed((): DecisionRow[] => {
    const rows = [...(this.payload()?.windows?.["fidelity"]?.rows || [])];
    return rows
      .sort((a, b) => this.cmpFidelity(a, b))
      .map((r, i) => ({ ...r, _rank: i + 1 }) as DecisionRow);
  });

  protected readonly humanRows = computed((): DecisionRow[] => {
    const rows = [...(this.payload()?.windows?.["human"]?.rows || [])];
    const gate = this.gateMap();
    return rows
      .sort((a, b) => this.cmpHuman(a, b, gate))
      .map((r, i) => ({ ...r, _rank: i + 1, _passesGate: !!gate[r.policyId] }) as DecisionRow);
  });

  protected readonly efficiencyRows = computed((): DecisionRow[] => {
    const rows = [...(this.payload()?.windows?.["efficiency"]?.rows || [])];
    const gate = this.gateMap();
    return rows
      .sort((a, b) => this.cmpEfficiency(a, b, gate))
      .map((r, i) => ({ ...r, _rank: i + 1, _passesGate: !!gate[r.policyId] }) as DecisionRow);
  });

  protected readonly operabilityRows = computed((): DecisionRow[] => {
    const rows = [...(this.payload()?.windows?.["operability"]?.rows || [])];
    const gate = this.gateMap();
    return rows
      .sort((a, b) => this.cmpOperability(a, b, gate))
      .map((r, i) => ({ ...r, _rank: i + 1, _passesGate: !!gate[r.policyId] }) as DecisionRow);
  });

  protected readonly formulaCard = computed(() => {
    const t = this.tab();
    const th = this.payload()?.thresholds;
    const fMin = th?.factRecallMin ?? 0.85;
    const dMin = th?.digitRecallMin ?? 0.5;
    if (t === "fidelity") {
      return {
        title: "Cómo se decide el filtro",
        lines: [
          `Hechos OK  ⇔  fact_recall ≥ ${fMin}`,
          `Números OK ⇔  digit_recall ≥ ${dMin}`,
          "Pasa filtro ⇔  Hechos OK ∧ Números OK  (identity = ancla, no candidata)",
          "Vale comprimir ⇔  Pasa filtro ∧ ahorra vs identity",
        ],
      };
    }
    if (t === "human") {
      return {
        title: "Cómo se lee la preferencia humana",
        lines: [
          "% elegida = veces ganadora / compares del corte",
          "Nota = Likert 1–5 sobre la respuesta (ciega a la técnica)",
          "Solo se recomienda entre las que ya pasaron el filtro de fidelidad",
        ],
      };
    }
    if (t === "efficiency") {
      return {
        title: "Cómo se mide el ahorro",
        lines: [
          "% recortado = 1 − (tokens_después / tokens_antes)",
          "USD ahorrado ≈ costo(identity) − costo(técnica)",
          "ms total = desde el envío del usuario hasta la respuesta",
        ],
      };
    }
    if (t === "operability") {
      return {
        title: "Cómo se puntúa la operación",
        lines: [
          "Complejidad 1–5 según pasos y modelos auxiliares",
          "Score op. = complejidad (+1 si comprimir > 200 ms)",
          "Más bajo = más fácil de poner en producción",
        ],
      };
    }
    return {
      title: "Orden de decisión (lexicográfico)",
      lines: [
        "1) Filtro de fidelidad → 2) preferencia humana → 3) eficiencia → 4) operación",
        "La síntesis marca escenarios activos y explica por qué aplican",
      ],
    };
  });

  ngOnInit(): void {
    this.data.enter("analisis");
    const cached = this.data.decision.snapshot() as DecisionPayload | null;
    if (cached) {
      this.payload.set(cached);
    }
    this.reload();
  }

  setTab(id: TabId): void {
    this.tab.set(id);
  }

  reload(force = false): void {
    this.loading.set(true);
    this.error.set(null);
    // Suscripción diferida: si ya está en cache fresco, emite al toque.
    this.data.decision$(force).subscribe({
      next: (raw) => {
        this.payload.set(raw as DecisionPayload);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(formatApiError(err));
        this.loading.set(false);
      },
    });
  }

  label(id: string | null | undefined): string {
    return methodLabel(id);
  }

  fmt(v: unknown, digits = 3): string {
    if (v == null || v === "") {
      return "—";
    }
    const n = Number(v);
    if (Number.isNaN(n)) {
      return String(v);
    }
    if (Math.abs(n) >= 100) {
      return String(Math.round(n));
    }
    return n.toFixed(digits);
  }

  pct(v: unknown): string {
    if (v == null) {
      return "—";
    }
    const n = Number(v);
    if (Number.isNaN(n)) {
      return "—";
    }
    return `${(n * 100).toFixed(1)} %`;
  }

  joinList(v: unknown, sep = " → "): string {
    if (!Array.isArray(v) || !v.length) {
      return "—";
    }
    return v.map((x) => String(x)).join(sep);
  }

  labelsList(ids: string[] | null | undefined, sep = " · "): string {
    if (!ids?.length) {
      return "—";
    }
    return ids.map((id) => this.label(id)).join(sep);
  }

  confLabel(c: string | undefined): string {
    if (c === "high") {
      return "alta confianza";
    }
    if (c === "medium") {
      return "confianza media";
    }
    if (c === "low") {
      return "baja confianza";
    }
    return c || "";
  }

  rowTone(row: DecisionRow): string {
    if (row["gateAnchor"] === true) {
      return "tone-anchor";
    }
    if (row["passesGate"] === true || row["_passesGate"] === true) {
      return "tone-pass";
    }
    if (row["passesGate"] === false || row["_passesGate"] === false) {
      return "tone-fail";
    }
    return "";
  }

  badge(
    ok: unknown,
    yes: string,
    no: string,
    tipYes: string,
    tipNo: string,
    neutral?: { when: unknown; text: string; tip: string },
  ): { text: string; cls: string; tip: string } {
    if (neutral && neutral.when) {
      return { text: neutral.text, cls: "badge badge-anchor", tip: neutral.tip };
    }
    if (ok === true) {
      return { text: yes, cls: "badge badge-ok", tip: tipYes };
    }
    if (ok === false) {
      return { text: no, cls: "badge badge-bad", tip: tipNo };
    }
    return { text: "sin dato", cls: "badge badge-muted", tip: "Falta medición en esta superficie." };
  }

  factBadge(row: DecisionRow) {
    return this.badge(
      row["keepsFacts"],
      "conserva hechos",
      "pierde hechos",
      "fact_recall alcanza el piso ≥ 0,85.",
      "fact_recall bajo el piso: el contexto pierde datos del trámite.",
    );
  }

  digitBadge(row: DecisionRow) {
    return this.badge(
      row["keepsDigits"],
      "conserva números",
      "pierde números",
      "digit_recall ≥ 0,50: horarios/montos siguen ahí.",
      "digit_recall < 0,50: riesgo de plazos o montos rotos.",
    );
  }

  savesBadge(row: DecisionRow) {
    return this.badge(
      row["savesVsIdentity"],
      "ahorra vs control",
      "no ahorra",
      "El prompt sale más barato o más corto que identity.",
      "No hay ahorro claro frente a no comprimir.",
      {
        when: row["gateAnchor"] === true,
        text: "control (sin recorte)",
        tip: "Identity no comprime: es la referencia de cobertura.",
      },
    );
  }

  worthBadge(row: DecisionRow) {
    return this.badge(
      row["worthCompressing"],
      "vale comprimir",
      "no conviene",
      "Hechos + números + ahorro: la heurística worth_it da verde.",
      "Falla hechos, números o ahorro: no celebrar esta compresión.",
      {
        when: row["gateAnchor"] === true,
        text: "ancla",
        tip: "No se evalúa worth_it sobre identity.",
      },
    );
  }

  gateBadge(row: DecisionRow) {
    return this.badge(
      row["passesGate"] ?? row["_passesGate"],
      "pasa el filtro",
      "queda fuera",
      "Cumple hechos y números: puede seguir a humanos/eficiencia.",
      "No cumple el piso de fidelidad: no se recomienda para producción.",
      {
        when: row["gateAnchor"] === true,
        text: "ancla de cobertura",
        tip: "Techo de calidad sin comprimir; no es candidata a adoptar.",
      },
    );
  }

  dataBadge(row: DecisionRow) {
    return this.badge(
      row["dataAvailable"],
      "con datos lab",
      "sin datos lab",
      "Hay trazas/Likert/compare para esta técnica.",
      "Todavía no hay evidencia humana en el laboratorio.",
    );
  }

  private gateMap(): Record<string, boolean> {
    const out: Record<string, boolean> = {};
    for (const r of this.payload()?.windows?.["fidelity"]?.rows || []) {
      out[r.policyId] = r["passesGate"] === true;
    }
    return out;
  }

  private num(v: unknown): number {
    const n = Number(v);
    return Number.isFinite(n) ? n : Number.NEGATIVE_INFINITY;
  }

  private cmpFidelity(a: DecisionRow, b: DecisionRow): number {
    if (!!a["gateAnchor"] !== !!b["gateAnchor"]) {
      return a["gateAnchor"] ? 1 : -1; // ancla al final
    }
    const pa = a["passesGate"] === true ? 1 : 0;
    const pb = b["passesGate"] === true ? 1 : 0;
    if (pa !== pb) {
      return pb - pa;
    }
    const score = (r: DecisionRow) =>
      this.num(r["factRecall"]) + this.num(r["digitRecall"]) + 0.25 * this.num(r["validity"]);
    return score(b) - score(a);
  }

  private cmpHuman(a: DecisionRow, b: DecisionRow, gate: Record<string, boolean>): number {
    const ga = gate[a.policyId] ? 1 : 0;
    const gb = gate[b.policyId] ? 1 : 0;
    if (ga !== gb) {
      return gb - ga;
    }
    const wr = this.num(b["winRate"]) - this.num(a["winRate"]);
    if (wr !== 0) {
      return wr;
    }
    return this.num(b["likertMean"]) - this.num(a["likertMean"]);
  }

  private cmpEfficiency(a: DecisionRow, b: DecisionRow, gate: Record<string, boolean>): number {
    const ga = gate[a.policyId] ? 1 : 0;
    const gb = gate[b.policyId] ? 1 : 0;
    if (ga !== gb) {
      return gb - ga;
    }
    const red = this.num(b["reduction"]) - this.num(a["reduction"]);
    if (Math.abs(red) > 1e-9) {
      return red;
    }
    const saved = this.num(b["costSavedVsIdentityUsd"]) - this.num(a["costSavedVsIdentityUsd"]);
    if (Math.abs(saved) > 1e-12) {
      return saved;
    }
    const ta = this.num(a["answerFromT0MsMean"]);
    const tb = this.num(b["answerFromT0MsMean"]);
    const aa = ta === Number.NEGATIVE_INFINITY ? Number.POSITIVE_INFINITY : ta;
    const bb = tb === Number.NEGATIVE_INFINITY ? Number.POSITIVE_INFINITY : tb;
    return aa - bb;
  }

  private cmpOperability(a: DecisionRow, b: DecisionRow, gate: Record<string, boolean>): number {
    const ga = gate[a.policyId] ? 1 : 0;
    const gb = gate[b.policyId] ? 1 : 0;
    if (ga !== gb) {
      return gb - ga;
    }
    const sa = this.num(a["operabilityScore"]);
    const sb = this.num(b["operabilityScore"]);
    const aa = sa === Number.NEGATIVE_INFINITY ? 99 : sa;
    const bb = sb === Number.NEGATIVE_INFINITY ? 99 : sb;
    if (aa !== bb) {
      return aa - bb;
    }
    return this.num(a["nSteps"]) - this.num(b["nSteps"]);
  }
}
