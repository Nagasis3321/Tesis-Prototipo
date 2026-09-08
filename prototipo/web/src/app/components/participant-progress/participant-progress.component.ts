import { Component, Input, computed, inject } from "@angular/core";
import { Router } from "@angular/router";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore } from "../../participant-session.store";

export type ParticipantStep = "consentimiento" | "ficha" | "chat" | "resumen" | "feedback";

const PATHS: Record<ParticipantStep, string> = {
  consentimiento: "/participante/consentimiento",
  ficha: "/participante/ficha",
  chat: "/participante/chat",
  resumen: "/participante/resumen",
  feedback: "/participante/feedback",
};

@Component({
  selector: "app-participant-progress",
  standalone: true,
  template: `
    <ol class="steps" aria-label="Progreso de la sesión">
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
  `,
  styles: `
    .steps {
      display: flex;
      flex-wrap: wrap;
      gap: 0.45rem 1rem;
      list-style: none;
      margin: 0;
      padding: 0.85rem 1.25rem 0;
      color: var(--muted);
      font-size: 0.78rem;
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
  `,
})
export class ParticipantProgressComponent {
  private router = inject(Router);
  private lab = inject(LabStore);
  private session = inject(ParticipantSessionStore);

  @Input({ required: true }) current: ParticipantStep = "consentimiento";

  readonly steps: { id: ParticipantStep; label: string }[] = [
    { id: "consentimiento", label: "Consentimiento" },
    { id: "ficha", label: "Tus datos" },
    { id: "chat", label: "Chat" },
    { id: "resumen", label: "Resumen" },
    { id: "feedback", label: "Cierre" },
  ];

  private readonly unlocked = computed(() => {
    const person = this.lab.current();
    const identified = !!(person?.consentAt || (person?.email && person?.dni));
    const hasProfile = !!person?.profile;
    const goldDone = (() => {
      const block = person?.assigned;
      if (!block?.goldQueryIds?.length) {
        return this.session.turns().length >= 3;
      }
      return (
        block.currentQueryIndex >= block.goldQueryIds.length ||
        this.session.turns().length >= block.goldQueryIds.length
      );
    })();
    return {
      consentimiento: true,
      ficha: identified,
      chat: hasProfile,
      resumen: goldDone,
      feedback: goldDone,
    } satisfies Record<ParticipantStep, boolean>;
  });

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
      case "ficha":
        return "Completá el consentimiento para ir a tus datos";
      case "chat":
        return "Completá tus datos de muestra para ir al chat";
      case "resumen":
        return "Completá las tres consultas asignadas para ver el resumen";
      case "feedback":
        return "Completá las tres consultas asignadas para ir al cierre";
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
