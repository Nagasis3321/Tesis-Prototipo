import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { LabStore } from "../../lab.store";
import { deepCamel } from "../../lab-map";
import { formatErrorForUi, parseApiError } from "../../error-report";
import { methodLabel } from "../../method-label";
import {
  DiffResult,
  HighlightSegment,
  diffBySource,
  highlightTerms,
  techniqueDoc,
} from "./context-diff";

interface S4Passage {
  rank: number;
  text: string;
  source: string;
  sectionTitle: string;
  sectionScore: number | null;
  matchedTerms: string[];
  docRank: number | null;
  rrfScore: number | null;
  lexRank: number | null;
  vecRank: number | null;
  truncated: boolean;
}

interface S4Doc {
  docRank: number;
  source: string;
  rrfScore: number | null;
  lexRank: number | null;
  vecRank: number | null;
  chars: number | null;
  nSections: number | null;
  picked: string[];
}

interface S4Meta {
  intent: string;
  domain: string;
  topicTerms: string[];
  topicMiss: boolean;
  sectionsConsidered: number | null;
  docs: S4Doc[];
  warnings: string[];
  charsPre: number | null;
  charsPost: number | null;
}

interface ConsultationRow {
  consultationId: string;
  participantId: string;
  conversationId: string;
  question: string;
  at: string;
  techniqueIds: string[];
  nTechniques: number;
  hasS4: boolean;
  hasS5: boolean;
}

interface TechniqueCtx {
  scoreId: string;
  techniqueId: string;
  answer: string;
  compressedContextRaw: string;
  compressedContext: string;
  focusWarnings: string[];
  tokensPre: number | null;
  tokensPost: number | null;
  crPct: number | null;
  tCompMs: number | null;
  tInfMs: number | null;
  timings: Partial<Record<string, number>>;
  llmProvider: string;
  llmModel: string;
  llmFallback: boolean;
}

interface ConsultationDetail {
  consultationId: string;
  participantId: string;
  conversationId: string;
  question: string;
  at: string;
  queryHash: string;
  s4Retrieved: string;
  s4TokensPre: number | null;
  s4Passages: S4Passage[];
  s4Meta: S4Meta;
  techniques: TechniqueCtx[];
}

@Component({
  selector: "app-contextos-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule],
  templateUrl: "./contextos.view.html",
  styleUrl: "./contextos.view.css",
})
export class ContextosViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  private readonly data = inject(AdminLabDataService);
  protected readonly chips = computed(() => this.lab.tesistaChips());

  protected readonly loadingList = signal(false);
  protected readonly loadingDetail = signal(false);
  protected readonly listError = signal("");
  protected readonly detailError = signal("");
  protected readonly consultations = signal<ConsultationRow[]>([]);
  protected readonly selectedId = signal("");
  protected readonly detail = signal<ConsultationDetail | null>(null);
  /** "s4" o el technique_id de S5 seleccionado */
  protected readonly view = signal<string>("s4");
  protected readonly search = signal("");
  /** false = todas las consultas recientes; true = solo con participant_id */
  protected readonly usersOnly = signal(false);

  protected readonly filteredConsultations = computed(() => {
    const q = this.search().trim().toLowerCase();
    const rows = this.consultations();
    if (!q) {
      return rows;
    }
    return rows.filter((row) => {
      const blob = `${row.question} ${row.participantId} ${row.conversationId} ${row.consultationId}`.toLowerCase();
      return blob.includes(q);
    });
  });

  protected readonly activeTechnique = computed(() => {
    const card = this.detail();
    const wanted = this.view();
    if (!card?.techniques?.length || wanted === "s4") {
      return null;
    }
    return card.techniques.find((row) => row.techniqueId === wanted) || null;
  });

  /** ¿La consulta trae procedencia por sección (S4 nuevo) o solo textos sueltos? */
  protected readonly hasProvenance = computed(() =>
    (this.detail()?.s4Passages || []).some((p) => !!p.source || !!p.sectionTitle),
  );

  /** Pasajes S4 con los términos de la pregunta marcados. */
  protected readonly s4Highlighted = computed(() => {
    const card = this.detail();
    if (!card) {
      return [] as Array<{ passage: S4Passage; segments: HighlightSegment[] }>;
    }
    const global = card.s4Meta.topicTerms;
    return card.s4Passages.map((passage) => ({
      passage,
      segments: highlightTerms(
        passage.text,
        passage.matchedTerms.length ? passage.matchedTerms : global,
      ),
    }));
  });

  /** S4 → salida de la técnica, palabra por palabra y por sección de origen. */
  protected readonly s5Diff = computed<DiffResult | null>(() => {
    const card = this.detail();
    const tech = this.activeTechnique();
    if (!card || !tech) {
      return null;
    }
    const target = tech.compressedContextRaw || tech.compressedContext;
    if (!target.trim()) {
      return null;
    }
    const sources = card.s4Passages.length
      ? card.s4Passages.map((p, i) => ({ label: this.passageLabel(p, i), text: p.text }))
      : [{ label: "S4", text: card.s4Retrieved }];
    return diffBySource(sources, target);
  });

  /** Post-técnica → enviado al LLM (foco / fallback del empaquetado). */
  protected readonly sentDiff = computed<DiffResult | null>(() => {
    const tech = this.activeTechnique();
    if (!tech || !tech.compressedContextRaw.trim() || !tech.compressedContext.trim()) {
      return null;
    }
    if (tech.compressedContextRaw.trim() === tech.compressedContext.trim()) {
      return null;
    }
    return diffBySource([{ label: "Post-técnica", text: tech.compressedContextRaw }], tech.compressedContext);
  });

  protected readonly activeDoc = computed(() => {
    const tech = this.activeTechnique();
    return tech ? techniqueDoc(tech.techniqueId) : null;
  });

  ngOnInit(): void {
    this.data.enter("contextos");
    this.reloadList();
  }

  onSearch(value: string): void {
    this.search.set(value ?? "");
  }

  toggleUsersOnly(): void {
    this.usersOnly.set(!this.usersOnly());
    this.reloadList();
  }

  reloadList(): void {
    this.loadingList.set(true);
    this.listError.set("");
    this.lab
      .researchConsultations({
        limit: 200,
        offset: 0,
        users_only: this.usersOnly() ? "true" : "false",
      })
      .subscribe({
        next: (payload) => {
          const camel = deepCamel(payload) as { rows?: Array<Record<string, unknown>> };
          const rows = Array.isArray(camel.rows) ? camel.rows : [];
          const list: ConsultationRow[] = rows
            .map((raw) => this.mapConsultation(raw))
            .filter((row) => !!row.consultationId);
          // Defensa: garantizar más nuevo → más viejo en UI
          list.sort((a, b) => String(b.at || "").localeCompare(String(a.at || "")));
          this.consultations.set(list);
          this.loadingList.set(false);
          const selected = this.selectedId();
          if (selected && !list.some((row) => row.consultationId === selected)) {
            this.selectedId.set("");
            this.detail.set(null);
            this.view.set("s4");
          } else if (!selected && list.length) {
            this.selectConsultation(list[0]);
          }
        },
        error: (err: unknown) => {
          this.listError.set(formatErrorForUi(parseApiError(err)));
          this.consultations.set([]);
          this.loadingList.set(false);
        },
      });
  }

  private mapConsultation(raw: Record<string, unknown>): ConsultationRow {
    const techRaw = raw["techniqueIds"];
    const techniqueIds = Array.isArray(techRaw)
      ? techRaw.map((t) => String(t || "").trim()).filter(Boolean)
      : [];
    return {
      consultationId: String(raw["consultationId"] || "").trim(),
      participantId: String(raw["participantId"] || "").trim(),
      conversationId: String(raw["conversationId"] || "").trim(),
      question: String(raw["question"] || "").trim(),
      at: String(raw["at"] || "").trim(),
      techniqueIds,
      nTechniques: Number(raw["nTechniques"] || techniqueIds.length || 0),
      hasS4: Boolean(raw["hasS4"]),
      hasS5: Boolean(raw["hasS5"]),
    };
  }

  private mapTechnique(raw: Record<string, unknown>): TechniqueCtx {
    const warnings = raw["focusWarnings"];
    return {
      scoreId: String(raw["scoreId"] || "").trim(),
      techniqueId: String(raw["techniqueId"] || "").trim() || "—",
      answer: String(raw["answer"] || ""),
      compressedContextRaw: String(raw["compressedContextRaw"] || ""),
      compressedContext: String(raw["compressedContext"] || ""),
      focusWarnings: Array.isArray(warnings) ? warnings.map((w) => String(w)) : [],
      tokensPre: this.asNum(raw["tokensPre"]),
      tokensPost: this.asNum(raw["tokensPost"]),
      crPct: this.asNum(raw["crPct"]),
      tCompMs: this.asNum(raw["tCompMs"]),
      tInfMs: this.asNum(raw["tInfMs"]),
      timings: this.numRecord(raw["timings"]),
      llmProvider: String(raw["llmProvider"] || ""),
      llmModel: String(raw["llmModel"] || ""),
      llmFallback: Boolean(raw["llmFallback"]),
    };
  }

  private numRecord(value: unknown): Partial<Record<string, number>> {
    const out: Record<string, number> = {};
    if (value && typeof value === "object") {
      for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
        const n = this.asNum(v);
        if (n != null) {
          out[k] = n;
        }
      }
    }
    return out;
  }

  private strList(value: unknown): string[] {
    return Array.isArray(value) ? value.map((v) => String(v ?? "")).filter(Boolean) : [];
  }

  private mapPassage(raw: Record<string, unknown>, index: number): S4Passage {
    return {
      rank: this.asNum(raw["rank"]) ?? index + 1,
      text: String(raw["text"] || ""),
      source: String(raw["source"] || ""),
      sectionTitle: String(raw["sectionTitle"] || ""),
      sectionScore: this.asNum(raw["sectionScore"]),
      matchedTerms: this.strList(raw["matchedTerms"]),
      docRank: this.asNum(raw["docRank"]),
      rrfScore: this.asNum(raw["rrfScore"]),
      lexRank: this.asNum(raw["lexRank"]),
      vecRank: this.asNum(raw["vecRank"]),
      truncated: Boolean(raw["truncated"]),
    };
  }

  private mapMeta(raw: Record<string, unknown>): S4Meta {
    const docsRaw = Array.isArray(raw["s4Docs"]) ? (raw["s4Docs"] as Array<Record<string, unknown>>) : [];
    return {
      intent: String(raw["s4Intent"] || ""),
      domain: String(raw["s4Domain"] || ""),
      topicTerms: this.strList(raw["s4TopicTerms"]),
      topicMiss: Boolean(raw["s4TopicMiss"]),
      sectionsConsidered: this.asNum(raw["s4SectionsConsidered"]),
      warnings: this.strList(raw["s4FilterWarnings"]),
      charsPre: this.asNum(raw["charsPreFilter"]),
      charsPost: this.asNum(raw["charsPostFilter"]),
      docs: docsRaw.map((d, i) => ({
        docRank: this.asNum(d["docRank"]) ?? i + 1,
        source: String(d["source"] || ""),
        rrfScore: this.asNum(d["rrfScore"]),
        lexRank: this.asNum(d["lexRank"]),
        vecRank: this.asNum(d["vecRank"]),
        chars: this.asNum(d["chars"]),
        nSections: this.asNum(d["nSections"]),
        picked: this.strList(d["picked"]),
      })),
    };
  }

  private asNum(value: unknown): number | null {
    if (value === null || value === undefined || value === "") {
      return null;
    }
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
  }

  selectConsultation(row: ConsultationRow): void {
    if (!row?.consultationId) {
      return;
    }
    this.selectedId.set(row.consultationId);
    this.loadingDetail.set(true);
    this.detailError.set("");
    this.lab.researchConsultation(row.consultationId).subscribe({
      next: (payload) => {
        const camel = deepCamel(payload) as Record<string, unknown>;
        const s4 = (camel["s4"] || {}) as Record<string, unknown>;
        const techniquesRaw = Array.isArray(camel["techniques"]) ? camel["techniques"] : [];
        const techniques = techniquesRaw.map((item) =>
          this.mapTechnique((item || {}) as Record<string, unknown>),
        );
        const card: ConsultationDetail = {
          consultationId: String(camel["consultationId"] || row.consultationId),
          participantId: String(camel["participantId"] || row.participantId || ""),
          conversationId: String(camel["conversationId"] || row.conversationId || ""),
          question: String(camel["question"] || row.question || ""),
          at: String(camel["at"] || row.at || ""),
          queryHash: String(camel["queryHash"] || ""),
          s4Retrieved: String(s4["retrievedContext"] || ""),
          s4TokensPre: this.asNum(s4["tokensPre"]),
          s4Passages: (Array.isArray(s4["passages"]) ? (s4["passages"] as Array<Record<string, unknown>>) : []).map(
            (p, i) => this.mapPassage(p || {}, i),
          ),
          s4Meta: this.mapMeta((s4["meta"] || {}) as Record<string, unknown>),
          techniques,
        };
        this.detail.set(card);
        this.view.set("s4");
        this.loadingDetail.set(false);
      },
      error: (err: unknown) => {
        this.detail.set(null);
        this.view.set("s4");
        this.detailError.set(formatErrorForUi(parseApiError(err)));
        this.loadingDetail.set(false);
      },
    });
  }

  selectView(id: string): void {
    this.view.set(id || "s4");
  }

  techLabel(id: string): string {
    const raw = (id || "").trim();
    if (!raw) {
      return "—";
    }
    return raw.charAt(0).toUpperCase() + raw.slice(1);
  }

  formatAt(value: string): string {
    const raw = (value || "").trim();
    if (!raw) {
      return "sin fecha";
    }
    const dt = new Date(raw);
    if (Number.isNaN(dt.getTime())) {
      return raw;
    }
    return dt.toLocaleString("es-AR", {
      dateStyle: "short",
      timeStyle: "medium",
    });
  }

  rowMeta(row: ConsultationRow): string {
    const who = row.participantId || "sin usuario";
    const when = this.formatAt(row.at);
    const tech = `${row.nTechniques || row.techniqueIds.length} téc.`;
    return `${who} · ${when} · ${tech}`;
  }

  blockText(value: string, empty: string): string {
    const text = (value || "").trim();
    return text || empty;
  }

  techName(id: string): string {
    return methodLabel(id);
  }

  passageLabel(p: S4Passage, index: number): string {
    const where = [p.source, p.sectionTitle].filter(Boolean).join(" › ");
    return where ? `#${index + 1} · ${where}` : `Pasaje #${index + 1}`;
  }

  pct(part: number, total: number): string {
    if (!total) {
      return "—";
    }
    return `${Math.round((100 * part) / total)} %`;
  }

  num(value: number | null | undefined, digits = 0): string {
    if (value == null || !Number.isFinite(value)) {
      return "—";
    }
    return digits ? value.toFixed(digits) : String(Math.round(value));
  }

  ms(value: number | null | undefined): string {
    if (value == null || !Number.isFinite(value)) {
      return "—";
    }
    return value >= 1000 ? `${(value / 1000).toFixed(2)} s` : `${Math.round(value)} ms`;
  }

  llmLine(tech: TechniqueCtx): string {
    const who = [tech.llmProvider, tech.llmModel].filter(Boolean).join(" · ");
    if (!who) {
      return "";
    }
    return tech.llmFallback ? `${who} (fallback extractivo, no es el LLM)` : who;
  }
}
