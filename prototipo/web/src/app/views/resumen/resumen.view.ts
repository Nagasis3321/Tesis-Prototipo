import { Component, computed, inject } from "@angular/core";
import { RouterLink } from "@angular/router";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { ShareSessionComponent } from "../../components/share-session/share-session.component";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore, SessionTurn } from "../../participant-session.store";
import { displayAnswer } from "../../text-display";

@Component({
  selector: "app-resumen-view",
  standalone: true,
  imports: [PageFrameComponent, RouterLink, ParticipantProgressComponent, ShareSessionComponent],
  templateUrl: "./resumen.view.html",
  styles: `
    :host {
      display: block;
      height: 100%;
    }
    .wrap {
      display: flex;
      flex-direction: column;
      height: 100%;
    }
    .wrap app-page-frame {
      flex: 1;
      min-height: 0;
    }
  `,
})
export class ResumenViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly session = inject(ParticipantSessionStore);
  protected readonly displayAnswer = displayAnswer;
  protected readonly items = computed((): SessionTurn[] => {
    const live = this.session.turns();
    if (live.length) {
      return live;
    }
    const pid = this.lab.current()?.id;
    return this.lab
      .state()
      .traces.filter((row) => row.participantId === pid)
      .map((row) => ({
        question: row.query,
        answer: row.answer || "—",
        choice: row.compareChoice || "",
        methodId: row.methodId,
        conversationId: null,
        at: row.at,
        utilidad: row.likert?.utilidad,
        completitud: row.likert?.completitud,
      }));
  });
}
