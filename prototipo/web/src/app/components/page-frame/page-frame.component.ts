import { Component, Input, inject } from "@angular/core";
import { PageChip } from "../../lab.types";
import { UiStateService } from "../../ui-state.service";

@Component({
  selector: "app-page-frame",
  standalone: true,
  templateUrl: "./page-frame.component.html",
  styleUrl: "./page-frame.component.css",
})
export class PageFrameComponent {
  private readonly ui = inject(UiStateService);

  @Input({ required: true }) kicker = "";
  @Input({ required: true }) title = "";
  @Input() lead = "";
  @Input() chips: PageChip[] = [];
  @Input() fill = false;
  @Input() wide = false;
  /** Cabecera comprimible: reacciona al mismo botón de la barra de pasos. */
  @Input() collapsibleHeader = false;

  protected readonly chromeCollapsed = this.ui.participantChromeCollapsed;
}
