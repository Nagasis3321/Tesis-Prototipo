import { Component, HostBinding, Input } from "@angular/core";

/** Etiqueta o cifra con explicación al posar / enfocar. */
@Component({
  selector: "app-tip",
  standalone: true,
  template: `
    <span
      class="tip"
      [class.tip-block]="block"
      tabindex="0"
      [attr.title]="text"
      [attr.aria-label]="ariaLabel || text"
    >
      <ng-content />
      <span class="tip-pop" role="tooltip">
        @if (label) {
          <strong>{{ label }}</strong>
        }
        {{ text }}
      </span>
    </span>
  `,
  styleUrl: "./tip.component.css",
})
export class TipComponent {
  /** Texto que aparece al posarse. */
  @Input({ required: true }) text = "";
  /** Título opcional dentro del globo. */
  @Input() label = "";
  /** aria-label; por defecto usa `text`. */
  @Input() ariaLabel = "";
  /** Si true, ocupa el ancho del contenedor (útil en KPIs). */
  @Input() block = false;

  @HostBinding("class.host-block")
  get hostBlock(): boolean {
    return this.block;
  }
}
