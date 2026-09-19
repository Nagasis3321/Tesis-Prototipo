import { Component, EventEmitter, Input, Output } from "@angular/core";
import { DatePipe } from "@angular/common";
import { methodLabel } from "../../method-label";
import { SessionOffered, SessionTurn } from "../../participant-session.store";
import { AspectWinners, winnersForOptions } from "../../metric-winners";
import { normalizeRagas, ragasMetric } from "../../ragas-normalize";

@Component({
  selector: "app-audit-stats-modal",
  standalone: true,
  imports: [DatePipe],
  templateUrl: "./audit-stats-modal.component.html",
  styleUrl: "./audit-stats-modal.component.css",
})
export class AuditStatsModalComponent {
  @Input() open = false;
  @Input() turn: SessionTurn | null = null;
  @Input() index = 0;
  @Output() closed = new EventEmitter<void>();

  protected readonly methodLabel = methodLabel;

  close(): void {
    this.closed.emit();
  }

  arms(): SessionOffered[] {
    const turn = this.turn;
    if (!turn) {
      return [];
    }
    if (turn.options?.length) {
      return turn.options;
    }
    return [
      {
        label: turn.choice || "A",
        answer: turn.answer,
        methodId: turn.methodId,
      },
    ];
  }

  isChosen(opt: SessionOffered): boolean {
    return !!this.turn?.choice && opt.label === this.turn.choice;
  }

  isBest(opt: SessionOffered, aspect: keyof AspectWinners): boolean {
    return this.winners().get(opt.label)?.[aspect] === true;
  }

  private winners(): Map<string, AspectWinners> {
    return winnersForOptions(this.arms());
  }

  fmtMs(ms: number | null | undefined): string {
    if (ms == null || Number.isNaN(ms)) {
      return "—";
    }
    if (ms >= 1000) {
      return `${(ms / 1000).toFixed(2)} s`;
    }
    return `${Math.round(ms)} ms`;
  }

  fmtNum(value: number | null | undefined, digits = 0): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    return digits > 0 ? value.toFixed(digits) : String(Math.round(value));
  }

  fmtUsd(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    return `$${value.toFixed(4)}`;
  }

  fmtRagas(value: number | null | undefined): string {
    if (value == null || Number.isNaN(value)) {
      return "—";
    }
    return value.toFixed(2);
  }

  compressionPct(opt: SessionOffered): string {
    if (opt.compressionRatio != null && !Number.isNaN(opt.compressionRatio)) {
      const kept = Math.round(opt.compressionRatio * 100);
      const cut = Math.max(0, 100 - kept);
      return `quedó ${kept}% · recorte ${cut}%`;
    }
    if (opt.tokensReceived && opt.tokensCut != null) {
      const cut = Math.round((opt.tokensCut / opt.tokensReceived) * 100);
      return `recorte ${cut}%`;
    }
    return "—";
  }

  ragasStatus(opt: SessionOffered): string {
    const status = normalizeRagas(opt.ragas)?.status || opt.ragas?.status;
    if (!status) {
      return "sin evaluar";
    }
    if (status === "ready") {
      return "listo";
    }
    if (status === "pending") {
      return "pendiente";
    }
    if (status === "skipped") {
      return "omitido";
    }
    if (status === "error") {
      return "error";
    }
    return status;
  }

  ragasOf(
    opt: SessionOffered,
    key: "faithfulness" | "answer_relevancy" | "context_precision",
  ): number | null {
    return ragasMetric(opt.ragas, key);
  }

  humanLine(): string {
    const turn = this.turn;
    if (!turn) {
      return "—";
    }
    const bits: string[] = [];
    if (turn.utilidad) {
      bits.push(`Útil ${turn.utilidad}/5`);
    }
    if (turn.completitud) {
      bits.push(`Completa ${turn.completitud}/5`);
    }
    if (!bits.length) {
      return "Sin valoración Likert";
    }
    return bits.join(" · ");
  }
}
