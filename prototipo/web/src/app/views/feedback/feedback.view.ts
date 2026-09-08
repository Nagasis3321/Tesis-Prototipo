import { Component, OnInit, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore, SessionTurn } from "../../participant-session.store";
import { displayAnswer } from "../../text-display";
import { methodLabel } from "../../method-label";
import { ShareSessionComponent } from "../../components/share-session/share-session.component";

export interface RecapOption {
  label: string;
  answer: string;
  methodId: string | null;
  chosen: boolean;
}

export interface RecapQuery {
  question: string;
  choice: string;
  chosenMethodId: string | null;
  utilidad?: number;
  completitud?: number;
  options: RecapOption[];
}

export interface MethodCompareRow {
  methodId: string;
  yours: number;
  yoursPct: number | null;
  group: number;
  groupPct: number | null;
  likert: number | null;
  youPicked: boolean;
  reduceMsMean: number | null;
  tokensCutMean: number | null;
  costClaudeUsdMean: number | null;
}

@Component({
  selector: "app-feedback-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, FormsModule, ParticipantProgressComponent, ShareSessionComponent],
  templateUrl: "./feedback.view.html",
  styleUrl: "./feedback.view.css",
})
export class FeedbackViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  protected readonly session = inject(ParticipantSessionStore);
  protected readonly methodLabel = methodLabel;
  overall = 0;
  failed = "";
  missing = "";
  comment = "";
  saved = false;

  protected readonly recap = computed((): RecapQuery[] => this.buildRecap());

  protected readonly yourCounts = computed(() => {
    const counts = new Map<string, number>();
    for (const row of this.recap()) {
      const id = row.chosenMethodId;
      if (!id) {
        continue;
      }
      counts.set(id, (counts.get(id) ?? 0) + 1);
    }
    return [...counts.entries()]
      .map(([methodId, n]) => ({ methodId, n }))
      .sort((a, b) => b.n - a.n || a.methodId.localeCompare(b.methodId));
  });

  protected readonly topYours = computed(() => this.yourCounts()[0] ?? null);

  protected readonly utilidadMean = computed(() => {
    const xs = this.recap()
      .map((row) => row.utilidad)
      .filter((n): n is number => n != null);
    return xs.length ? Math.round((xs.reduce((a, b) => a + b, 0) / xs.length) * 10) / 10 : null;
  });

  protected readonly completitudMean = computed(() => {
    const xs = this.recap()
      .map((row) => row.completitud)
      .filter((n): n is number => n != null);
    return xs.length ? Math.round((xs.reduce((a, b) => a + b, 0) / xs.length) * 10) / 10 : null;
  });

  protected readonly compareRows = computed((): MethodCompareRow[] => {
    const yours = this.yourCounts();
    const yourTotal = yours.reduce((a, b) => a + b.n, 0);
    const byYours = new Map(yours.map((row) => [row.methodId, row.n]));
    const group = this.lab.groupMethods();
    const groupTotal = group.reduce((a, b) => a + b.nSelections, 0);
    const ids = new Set([...byYours.keys(), ...group.map((m) => m.methodId)]);
    return [...ids]
      .map((methodId) => {
        const g = group.find((m) => m.methodId === methodId);
        const nYours = byYours.get(methodId) ?? 0;
        const nGroup = g?.nSelections ?? 0;
        return {
          methodId,
          yours: nYours,
          yoursPct: yourTotal ? nYours / yourTotal : null,
          group: nGroup,
          groupPct: g?.winRate ?? (groupTotal ? nGroup / groupTotal : null),
          likert: g?.likertMean ?? null,
          youPicked: nYours > 0,
          reduceMsMean: g?.reduceMsMean ?? null,
          tokensCutMean: g?.tokensCutMean ?? null,
          costClaudeUsdMean: g?.costClaudeUsdMean ?? null,
        };
      })
      .sort((a, b) => b.group - a.group || b.yours - a.yours || a.methodId.localeCompare(b.methodId));
  });

  protected readonly topGroup = computed(() => {
    const rows = this.compareRows().filter((row) => row.group > 0);
    return rows[0] ?? null;
  });

  protected readonly vsLine = computed(() => {
    const yours = this.topYours();
    const group = this.topGroup();
    if (!yours && !group) {
      return "Todavía no hay suficientes selecciones para comparar.";
    }
    if (yours && group && yours.methodId === group.methodId) {
      return `Tu técnica más elegida coincide con la del grupo: ${methodLabel(yours.methodId)}.`;
    }
    if (yours && group) {
      return `Vos te inclinaste más por ${methodLabel(yours.methodId)}; en el grupo gana ${methodLabel(group.methodId)}.`;
    }
    if (yours) {
      return `Tu técnica más elegida fue ${methodLabel(yours.methodId)}.`;
    }
    return `En el grupo, la técnica más elegida es ${methodLabel(group!.methodId)}.`;
  });

  ngOnInit(): void {
    this.lab.refresh();
    this.lab.loadSessionMetrics(this.lab.current()?.id);
  }

  setOverall(n: number): void {
    this.overall = n;
  }

  save(): void {
    if (!this.overall) {
      return;
    }
    this.lab.saveFeedback({
      overall: this.overall,
      failed: this.failed.trim(),
      missing: this.missing.trim(),
      comment: this.comment.trim(),
    });
    this.saved = true;
  }

  protected readonly particularTraces = computed(() => {
    const fromApi = this.lab.sessionMetrics()?.particular?.traces;
    if (fromApi?.length) {
      return fromApi;
    }
    const pid = this.lab.current()?.id;
    return this.lab.state().traces.filter((row) => row.participantId === pid);
  });

  fmt(n: number | null | undefined, digits = 0): string {
    if (n == null || Number.isNaN(n)) {
      return "—";
    }
    return digits ? Number(n).toFixed(digits) : String(Math.round(Number(n)));
  }

  pct(n: number | null): string {
    return n == null ? "—" : `${Math.round(n * 100)} %`;
  }

  bar(n: number | null): string {
    const pct = Math.max(0, Math.min(100, Math.round((n ?? 0) * 100)));
    return `${pct}%`;
  }

  private buildRecap(): RecapQuery[] {
    const live = this.session.turns();
    const assistants = this.session.messages().filter((msg) => msg.role === "assistant");
    if (live.length) {
      return live.map((turn, i) => this.fromTurn(turn, assistants[i]?.options, i));
    }
    const pid = this.lab.current()?.id;
    return this.lab
      .state()
      .traces.filter((row) => row.participantId === pid)
      .map((row) => ({
        question: row.query,
        choice: row.compareChoice || "",
        chosenMethodId: row.methodId || null,
        utilidad: row.likert?.utilidad,
        completitud: row.likert?.completitud,
        options: [
          {
            label: row.compareChoice || "A",
            answer: displayAnswer(row.answer || "—"),
            methodId: row.methodId || null,
            chosen: true,
          },
        ],
      }));
  }

  private fromTurn(
    turn: SessionTurn,
    messageOptions: { label: string; answer: string }[] | undefined,
    index: number,
  ): RecapQuery {
    const inferred = this.inferredMethods(index);
    const raw =
      turn.options?.length
        ? turn.options
        : (messageOptions ?? []).map((opt) => ({
            label: opt.label,
            answer: opt.answer,
            methodId: opt.label === turn.choice ? turn.methodId : null,
          }));
    const options: RecapOption[] = (raw.length ? raw : [{
      label: turn.choice || "A",
      answer: turn.answer,
      methodId: turn.methodId,
    }]).map((opt, i) => {
      const slot = Math.max(0, opt.label.charCodeAt(0) - 65);
      const methodId =
        opt.methodId ||
        (opt.label === turn.choice ? turn.methodId : null) ||
        inferred[Number.isFinite(slot) ? slot : i] ||
        null;
      return {
        label: opt.label,
        answer: displayAnswer(opt.answer),
        methodId,
        chosen: opt.label === turn.choice,
      };
    });
    return {
      question: turn.question,
      choice: turn.choice,
      chosenMethodId: turn.methodId || options.find((opt) => opt.chosen)?.methodId || null,
      utilidad: turn.utilidad,
      completitud: turn.completitud,
      options,
    };
  }

  private inferredMethods(index: number): string[] {
    const cap = 3;
    const canonical = ["identity", "truncate_chars", "rerank_then_truncate"];
    const assigned = (this.lab.current()?.assigned?.methodIds ?? []).filter(Boolean);
    const seed = assigned.length >= 2 ? assigned : canonical;
    const unique: string[] = [];
    for (const id of seed) {
      if (id && !unique.includes(id)) {
        unique.push(id);
      }
      if (unique.length >= cap) {
        break;
      }
    }
    while (unique.length < cap) {
      const extra = canonical[unique.length] || "identity";
      if (!unique.includes(extra)) {
        unique.push(extra);
      } else {
        break;
      }
    }
    const key = `${this.lab.current()?.assigned?.seed || "elm"}-${index}`;
    return this.shuffle(unique.slice(0, cap), key);
  }

  private shuffle(items: string[], seed: string): string[] {
    const copy = [...items];
    let h = 2166136261;
    for (const ch of seed) {
      h ^= ch.charCodeAt(0);
      h = Math.imul(h, 16777619);
    }
    for (let i = copy.length - 1; i > 0; i--) {
      h = Math.imul(h, 1664525) + 1013904223;
      const j = Math.abs(h) % (i + 1);
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  }
}
