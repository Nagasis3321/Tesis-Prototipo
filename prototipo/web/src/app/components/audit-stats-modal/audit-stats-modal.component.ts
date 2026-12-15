import { Component, EventEmitter, Input, OnChanges, Output } from "@angular/core";
import { methodLabel } from "../../method-label";
import { SessionOffered, SessionTurn } from "../../participant-session.store";
import { AspectWinners, winnersForOptions } from "../../metric-winners";
import { normalizeRagas, ragasMetric } from "../../ragas-normalize";
import { seriesSlot, SeriesSlot } from "../ragas-radar/ragas-radar.component";

@Component({
  selector: "app-audit-stats-modal",
  standalone: true,
  imports: [],
  templateUrl: "./audit-stats-modal.component.html",
  styleUrl: "./audit-stats-modal.component.css",
})
export class AuditStatsModalComponent implements OnChanges {
  @Input() open = false;
  @Input() turn: SessionTurn | null = null;
  @Input() index = 0;
  @Output() closed = new EventEmitter<void>();

  protected readonly methodLabel = methodLabel;
  mobileFocusIndex = 0;

  ngOnChanges(): void {
    const list = this.arms();
    const chosenIdx = list.findIndex((opt) => this.isChosen(opt));
    this.mobileFocusIndex = chosenIdx >= 0 ? chosenIdx : 0;
  }

  selectMobileOption(i: number): void {
    this.mobileFocusIndex = i;
  }

  activeMobileIdx(): number {
    const len = this.arms().length;
    if (len === 0) {
      return 0;
    }
    return Math.min(Math.max(0, this.mobileFocusIndex), len - 1);
  }

  slotOf(opt: SessionOffered, index: number): SeriesSlot {
    return seriesSlot(opt.label, index);
  }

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

  isMaxRagas(
    opt: SessionOffered,
    key: "faithfulness" | "answer_relevancy" | "context_precision",
  ): boolean {
    const val = this.ragasOf(opt, key);
    if (val == null) {
      return false;
    }
    const vals = this.arms()
      .map((item) => this.ragasOf(item, key))
      .filter((v): v is number => v != null);
    if (vals.length < 2) {
      return false;
    }
    const max = Math.max(...vals);
    const min = Math.min(...vals);
    return max > min && Math.abs(val - max) < 1e-9;
  }

  cutSummary(opt: SessionOffered): string {
    if (opt.compressionRatio != null && !Number.isNaN(opt.compressionRatio)) {
      const kept = Math.round(opt.compressionRatio * 100);
      const cut = Math.max(0, 100 - kept);
      return `Recorte ${cut}%`;
    }
    if (opt.tokensReceived && opt.tokensCut != null) {
      const cut = Math.round((opt.tokensCut / opt.tokensReceived) * 100);
      return `Recorte ${cut}%`;
    }
    return "";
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
      bits.push(`Utilidad ${turn.utilidad}/5`);
    }
    if (turn.completitud) {
      bits.push(`Completitud ${turn.completitud}/5`);
    }
    if (!bits.length) {
      return "Sin valoración";
    }
    return bits.join(" · ");
  }
}
