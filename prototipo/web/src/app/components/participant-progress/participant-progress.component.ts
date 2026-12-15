import { Component, Input, OnChanges, computed, inject } from "@angular/core";
import { Router } from "@angular/router";
import { GuidedTourService } from "../../guided-tour/guided-tour.service";
import { TourViewId } from "../../guided-tour/guided-tour.steps";
import { UiTourBypassService } from "../../guided-tour/ui-tour-bypass.service";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore } from "../../participant-session.store";

export type ParticipantStep = "ficha" | "chat" | "resumen" | "feedback";

const PATHS: Record<ParticipantStep, string> = {
  ficha: "/participante/ficha",
  chat: "/participante/chat",
  resumen: "/participante/resumen",
  feedback: "/participante/feedback",
};

@Component({
  selector: "app-participant-progress",
  standalone: true,
  imports: [],
  template: `
    <div class="chrome" data-tour="progress">
      <div class="chrome-row">
        <ol class="steps" [attr.id]="listId" aria-label="Progreso de la sesión">
          @for (step of steps; track step.id) {
            <li
              [class.on]="step.id === current"
              [class.done]="isDone(step.id)"
              [class.ready]="isReady(step.id)"
              [class.locked]="isLocked(step.id)"
            >
              @if (canGo(step.id)) {
                <button
                  type="button"
                  [attr.aria-current]="step.id === current ? 'step' : null"
                  [attr.title]="hint(step.id)"
                  (click)="go(step.id)"
                >
                  <span class="n">{{ $index + 1 }}</span>
                  {{ step.label }}
                </button>
              } @else {
                <span
                  class="idle"
                  [attr.aria-current]="step.id === current ? 'step' : null"
                  [attr.title]="hint(step.id)"
                >
                  <span class="n">{{ $index + 1 }}</span>
                  {{ step.label }}
                </span>
              }
            </li>
          }
        </ol>

        <div class="chrome-actions">
          <div class="guide-wrap">
            <button
              type="button"
              class="chrome-guide"
              [class.suggest]="tour.suggest()"
              [attr.aria-label]="guideAria()"
              [title]="guideTitle()"
              (click)="startGuide()"
            >
              Guía de uso
            </button>
            @if (tour.suggest()) {
              <div class="guide-tip" role="status">
                <span>Si necesita ayuda, seleccione este botón para guiarse.</span>
                <button
                  type="button"
                  class="tip-close"
                  aria-label="Cerrar aviso de guía"
                  (click)="dismissGuideTip()"
                >
                  ×
                </button>
              </div>
            }
          </div>
          <button type="button" class="chrome-logout" (click)="logout()">
            Volver al inicio
          </button>
        </div>
      </div>
    </div>
  `,
  styles: `
    .chrome {
      flex-shrink: 0;
      border-bottom: 1px solid var(--line);
      background: var(--bg);
    }
    .chrome-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.65rem 1rem;
      flex-wrap: wrap;
      padding: 0.5rem 1.25rem;
      min-height: 2.75rem;
    }
    .chrome-actions {
      display: flex;
      align-items: center;
      gap: 0.45rem;
      flex-shrink: 0;
      margin-left: auto;
    }
    .guide-wrap {
      position: relative;
      display: inline-flex;
    }
    .chrome-logout,
    .chrome-guide {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      height: 1.85rem;
      font: inherit;
      font-size: 0.75rem;
      line-height: 1;
      border-radius: 999px;
      padding: 0 0.75rem;
      cursor: pointer;
      flex-shrink: 0;
      box-sizing: border-box;
    }
    .chrome-logout {
      letter-spacing: 0.01em;
      color: var(--muted);
      background: var(--bg-card);
      border: 1px solid var(--line-strong);
    }
    .chrome-guide {
      font-weight: 600;
      color: var(--accent-text);
      background: var(--accent-wash);
      border: 1px solid var(--accent-line);
    }
    .guide-tip {
      position: absolute;
      top: calc(100% + 0.5rem);
      right: 0;
      z-index: 30;
      display: flex;
      align-items: flex-start;
      gap: 0.45rem;
      width: max-content;
      max-width: min(17.5rem, calc(100vw - 2rem));
      padding: 0.55rem 0.65rem 0.55rem 0.75rem;
      border-radius: 12px;
      background: var(--accent-mid);
      border: 1px solid var(--accent);
      color: var(--text);
      font-size: 0.78rem;
      line-height: 1.38;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.38);
    }
    .guide-tip::before {
      content: "";
      position: absolute;
      top: -5px;
      right: 1.15rem;
      width: 8px;
      height: 8px;
      background: var(--accent-mid);
      border-top: 1px solid var(--accent);
      border-left: 1px solid var(--accent);
      transform: rotate(45deg);
    }
    .tip-close {
      font: inherit;
      border: 0;
      background: transparent;
      color: var(--muted);
      cursor: pointer;
      font-size: 1rem;
      line-height: 1;
      padding: 0 0.15rem;
      flex-shrink: 0;
    }
    .tip-close:hover,
    .tip-close:focus-visible {
      color: var(--text);
      outline: none;
    }
    .chrome-guide.suggest {
      border-color: var(--accent);
      background: color-mix(in srgb, var(--accent) 22%, var(--bg-card));
      animation: guide-nudge 2.2s ease-in-out 2;
    }
    .chrome-guide:hover,
    .chrome-guide:focus-visible {
      border-color: var(--accent);
      outline: none;
    }
    .chrome-guide:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }
    .chrome-logout:hover,
    .chrome-logout:focus-visible {
      border-color: var(--accent);
      color: var(--accent);
      outline: none;
    }
    @keyframes guide-nudge {
      0%,
      100% {
        transform: translateY(0);
      }
      40% {
        transform: translateY(-2px);
      }
      70% {
        transform: translateY(0);
      }
    }
    .steps {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem 1rem;
      list-style: none;
      margin: 0;
      padding: 0;
      color: var(--muted);
      font-size: 0.78rem;
    }
    .steps.compact {
      gap: 0.35rem;
    }
    li button,
    li .idle {
      display: flex;
      align-items: center;
      gap: 0.4rem;
      font: inherit;
      color: inherit;
      background: none;
      border: 0;
      padding: 0.15rem 0.1rem;
      margin: 0;
    }
    li button {
      cursor: pointer;
      border-radius: 999px;
    }
    li button:hover {
      color: var(--text);
    }
    li button:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 3px;
    }
    .n {
      width: 1.25rem;
      height: 1.25rem;
      border-radius: 999px;
      border: 1px solid var(--line-strong);
      display: grid;
      place-items: center;
      font-size: 0.68rem;
      flex-shrink: 0;
    }
    li.on {
      color: var(--text);
      font-weight: 600;
    }
    li.on .n {
      background: var(--accent);
      color: var(--accent-ink);
      border-color: var(--accent);
    }
    li.done {
      color: var(--faint);
    }
    li.done .n {
      background: var(--bg-card);
      color: var(--accent);
      border-color: var(--accent);
    }
    li.ready:not(.on):not(.done) {
      color: var(--faint);
    }
    li.ready:not(.on):not(.done) .n {
      border-color: var(--accent);
      color: var(--accent);
    }
    li.locked {
      opacity: 0.45;
    }
    li.locked .idle {
      cursor: not-allowed;
    }
    @media (max-width: 720px) {
      .chrome-row {
        padding: 0.45rem 0.85rem;
        gap: 0.45rem;
      }
      .chrome-actions {
        width: 100%;
        justify-content: space-between;
        margin-left: 0;
      }
      .chrome-logout,
      .chrome-guide {
        height: 1.85rem;
      }
      .guide-tip {
        right: auto;
        left: 0;
      }
      .guide-tip::before {
        right: auto;
        left: 1.15rem;
      }
    }
  `,
})
export class ParticipantProgressComponent implements OnChanges {
  private router = inject(Router);
  private lab = inject(LabStore);
  private session = inject(ParticipantSessionStore);
  protected readonly tour = inject(GuidedTourService);
  protected readonly bypass = inject(UiTourBypassService);

  @Input({ required: true }) current: ParticipantStep = "ficha";

  readonly listId = "participant-steps";

  readonly steps: { id: ParticipantStep; label: string }[] = [
    { id: "ficha", label: "Registro" },
    { id: "chat", label: "Chat" },
    { id: "resumen", label: "Resumen" },
    { id: "feedback", label: "Cierre" },
  ];

  private readonly unlocked = computed(() => {
    // TEMPORAL: bypass para probar guías sin backend.
    if (this.bypass.enabled()) {
      return {
        ficha: true,
        chat: true,
        resumen: true,
        feedback: true,
      } satisfies Record<ParticipantStep, boolean>;
    }
    const person = this.lab.current();
    const hasProfile = !!person?.profile;
    const goldDone = (() => {
      const block = person?.assigned;
      if (!block?.goldQueryIds?.length) {
        return this.session.turns().length >= (this.lab.state().protocol.goldPerSession || 10);
      }
      return (
        block.currentQueryIndex >= block.goldQueryIds.length ||
        this.session.turns().length >= block.goldQueryIds.length
      );
    })();
    return {
      ficha: true,
      chat: hasProfile,
      resumen: goldDone,
      feedback: goldDone,
    } satisfies Record<ParticipantStep, boolean>;
  });

  ngOnChanges(): void {
    this.tour.considerSuggest(this.current as TourViewId);
  }

  currentLabel(): string {
    return this.steps.find((step) => step.id === this.current)?.label ?? this.current;
  }

  guideTitle(): string {
    if (this.tour.suggest()) {
      return "Guía recomendada para el primer uso. Siempre disponible acá arriba.";
    }
    return "Abrir la guía de esta pantalla. Si necesitás ayuda, siempre podés consultarla.";
  }

  guideAria(): string {
    return this.tour.suggest()
      ? "Guía recomendada para usuarios nuevos"
      : "Abrir guía de ayuda";
  }

  dismissGuideTip(): void {
    this.tour.quietSuggest(this.current as TourViewId);
  }

  startGuide(): void {
    // Chat + modal abierto → prioriza guía del comparador; si no, tour adaptativo de la vista.
    if (
      this.current === "chat" &&
      document.querySelector('[data-tour="options"]')
    ) {
      this.tour.start("modal");
      return;
    }
    this.tour.start(this.current as TourViewId);
  }

  logout(): void {
    // Conserva remember (email/DNI) para matchmaking en el inicio o "Ya estoy registrado".
    this.session.clearPersisted();
    this.lab.resetLocal();
    void this.router.navigateByUrl("/participante/inicio");
  }

  indexOf(id: ParticipantStep): number {
    return this.steps.findIndex((step) => step.id === id);
  }

  isDone(id: ParticipantStep): boolean {
    return this.indexOf(id) < this.indexOf(this.current);
  }

  isReady(id: ParticipantStep): boolean {
    return this.unlocked()[id];
  }

  isLocked(id: ParticipantStep): boolean {
    return !this.isDone(id) && id !== this.current && !this.unlocked()[id];
  }

  canGo(id: ParticipantStep): boolean {
    if (id === this.current) {
      return false;
    }
    if (this.isDone(id)) {
      return true;
    }
    return this.unlocked()[id];
  }

  hint(id: ParticipantStep): string {
    const label = this.steps.find((step) => step.id === id)?.label ?? id;
    if (id === this.current) {
      return `Estás en ${label}`;
    }
    if (this.canGo(id)) {
      return `Ir a ${label}`;
    }
    switch (id) {
      case "chat":
        return "Completá el registro para ir al chat";
      case "resumen":
        return "Completá las diez consultas asignadas para ver el resumen";
      case "feedback":
        return "Completá las diez consultas asignadas para ir al cierre";
      default:
        return label;
    }
  }

  go(id: ParticipantStep): void {
    if (!this.canGo(id)) {
      return;
    }
    void this.router.navigateByUrl(PATHS[id]);
  }
}
