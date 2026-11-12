import { Component, Input } from "@angular/core";

@Component({
  selector: "app-cube-loader",
  standalone: true,
  template: `
    <div class="viewport" aria-hidden="true">
      <div class="world">
        <div class="container">
          @for (h of layers; track h) {
            <div>
              @for (w of layers; track w) {
                @for (l of layers; track l) {
                  <div class="cube" [class]="'cube h' + h + ' w' + w + ' l' + l">
                    <div class="face top"></div>
                    <div class="face left"></div>
                    <div class="face right"></div>
                  </div>
                }
              }
            </div>
          }
        </div>
      </div>
    </div>
  `,
  styleUrl: "./cube-loader.component.css",
  host: {
    "[class.compact]": "compact",
  },
})
export class CubeLoaderComponent {
  /** Cubo chico para el header del modal compare (mientras streamea). */
  @Input() compact = false;
  protected readonly layers = [1, 2, 3];
}
