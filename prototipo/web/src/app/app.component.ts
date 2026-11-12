import { Component, inject } from "@angular/core";
import { RouterOutlet } from "@angular/router";
import { UiStateService } from "./ui-state.service";

@Component({
  selector: "app-root",
  standalone: true,
  imports: [RouterOutlet],
  template: "<router-outlet />",
  styles: `
    :host {
      display: block;
      height: 100%;
    }
  `,
  host: {
    "[attr.data-theme]": "ui.theme()",
  },
})
export class AppComponent {
  protected readonly ui = inject(UiStateService);
}
