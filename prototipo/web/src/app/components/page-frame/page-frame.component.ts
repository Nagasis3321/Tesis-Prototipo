import { Component, ElementRef, Input, afterNextRender, inject } from "@angular/core";
import { PageChip } from "../../lab.types";
import { UiStateService } from "../../ui-state.service";

@Component({
  selector: "app-page-frame",
  standalone: true,
  templateUrl: "./page-frame.component.html",
  styleUrl: "./page-frame.component.css",
  host: {
    "[attr.title]": "null",
  },
})
export class PageFrameComponent {
  private readonly ui = inject(UiStateService);
  private readonly host = inject(ElementRef<HTMLElement>);

  @Input({ required: true }) kicker = "";
  @Input({ required: true }) title = "";
  @Input() lead = "";
  @Input() chips: PageChip[] = [];
  @Input() fill = false;
  @Input() wide = false;
  /** Cabecera comprimible: reacciona al mismo botón de la barra de pasos. */
  @Input() collapsibleHeader = false;
  @Input() inlineKicker = false;
  @Input() hideLeadMobile = false;

  protected readonly chromeCollapsed = this.ui.participantChromeCollapsed;

  constructor() {
    afterNextRender(() => {
      this.host.nativeElement.removeAttribute("title");
    });
  }
}
