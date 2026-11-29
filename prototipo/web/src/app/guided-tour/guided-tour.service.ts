import { Injectable, computed, inject, signal } from "@angular/core";
import { ParticipantRememberService } from "../participant-remember.service";
import {
  TOUR_VIEW_LABEL,
  TourStepDef,
  TourViewId,
  buildAdaptiveTourSteps,
  isTourTargetPresent,
} from "./guided-tour.steps";

const NEW_USER_KEY = "elmisio.participant.guideNewUser";
const STATE_KEY = "elmisio.participant.guideState";

type GuideState = {
  /** Solo apaga el resalte “recomendada”; la Guía sigue disponible. */
  dismissed: Partial<Record<TourViewId, boolean>>;
};

/**
 * Tour adaptativo: arma los pasos según lo visible ahora
 * (consulta asignada, helpers, enviar, modal, etc.).
 */
@Injectable({ providedIn: "root" })
export class GuidedTourService {
  private remember = inject(ParticipantRememberService);

  readonly active = signal(false);
  readonly viewId = signal<TourViewId | null>(null);
  readonly stepIndex = signal(0);
  readonly dynamicSteps = signal<TourStepDef[]>([]);
  readonly suggest = signal(false);
  readonly newUser = signal(this.readNewUser());

  readonly steps = computed(() => this.dynamicSteps());

  readonly step = computed<TourStepDef | null>(() => {
    const list = this.steps();
    const i = this.stepIndex();
    return list[i] ?? null;
  });

  readonly total = computed(() => this.steps().length);

  viewLabel(): string {
    const id = this.viewId();
    return id ? TOUR_VIEW_LABEL[id] : "Guía";
  }

  isNewUser(): boolean {
    if (this.newUser()) {
      return true;
    }
    return !this.remember.hasHint();
  }

  markNewUser(): void {
    this.newUser.set(true);
    try {
      sessionStorage.setItem(NEW_USER_KEY, "1");
    } catch {
      /* ignore */
    }
  }

  clearNewUser(): void {
    this.newUser.set(false);
    try {
      sessionStorage.removeItem(NEW_USER_KEY);
    } catch {
      /* ignore */
    }
  }

  considerSuggest(view: TourViewId): void {
    if (this.active()) {
      this.suggest.set(false);
      return;
    }
    // Usuarios nuevos o sin remember: resalte hasta que abran la guía una vez.
    if (!this.isNewUser()) {
      this.suggest.set(false);
      return;
    }
    const state = this.loadState();
    if (state.dismissed[view]) {
      this.suggest.set(false);
      return;
    }
    this.suggest.set(true);
  }

  start(view: TourViewId): void {
    this.quietSuggest(view);
    this.viewId.set(view);
    this.rebuildSteps(view);
    this.stepIndex.set(0);
    this.active.set(true);
    // Si el primer ancla no está, salta a la primera usable.
    this.skipMissingForward();
  }

  /** Relee el DOM (p. ej. abrió el modal o llegó la consulta asignada). */
  rebuildSteps(view: TourViewId | null = this.viewId()): void {
    const hint = view || "chat";
    const built = buildAdaptiveTourSteps(hint);
    this.dynamicSteps.set(built);
    const i = this.stepIndex();
    if (i >= built.length) {
      this.stepIndex.set(Math.max(0, built.length - 1));
    }
  }

  quietSuggest(view: TourViewId): void {
    this.suggest.set(false);
    const state = this.loadState();
    state.dismissed[view] = true;
    this.saveState(state);
  }

  stop(): void {
    this.active.set(false);
    this.viewId.set(null);
    this.stepIndex.set(0);
    this.dynamicSteps.set([]);
  }

  next(): void {
    this.rebuildSteps();
    let i = this.stepIndex() + 1;
    const list = this.steps();
    while (i < list.length && !isTourTargetPresent(list[i].target)) {
      i += 1;
    }
    if (i >= list.length) {
      this.stop();
      return;
    }
    this.stepIndex.set(i);
  }

  prev(): void {
    this.rebuildSteps();
    let i = this.stepIndex() - 1;
    const list = this.steps();
    while (i >= 0 && !isTourTargetPresent(list[i].target)) {
      i -= 1;
    }
    if (i < 0) {
      return;
    }
    this.stepIndex.set(i);
  }

  goToStep(index: number): void {
    this.rebuildSteps();
    const max = this.steps().length - 1;
    if (index < 0 || index > max) {
      return;
    }
    this.stepIndex.set(index);
  }

  private skipMissingForward(): void {
    const list = this.steps();
    let i = this.stepIndex();
    while (i < list.length && !isTourTargetPresent(list[i].target)) {
      i += 1;
    }
    if (i >= list.length) {
      this.stop();
      return;
    }
    if (i !== this.stepIndex()) {
      this.stepIndex.set(i);
    }
  }

  private readNewUser(): boolean {
    try {
      return sessionStorage.getItem(NEW_USER_KEY) === "1";
    } catch {
      return false;
    }
  }

  private loadState(): GuideState {
    try {
      const raw = localStorage.getItem(STATE_KEY);
      if (!raw) {
        return { dismissed: {} };
      }
      const parsed = JSON.parse(raw) as GuideState;
      return { dismissed: parsed.dismissed || {} };
    } catch {
      return { dismissed: {} };
    }
  }

  private saveState(state: GuideState): void {
    try {
      localStorage.setItem(STATE_KEY, JSON.stringify(state));
    } catch {
      /* ignore */
    }
  }
}
