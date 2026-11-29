import { Component, HostBinding, Input } from "@angular/core";

@Component({
  selector: "app-brand-mark",
  standalone: true,
  template: `
    <img
      class="mark"
      src="assets/elmisio-logo.png"
      width="64"
      height="64"
      alt=""
      aria-hidden="true"
      decoding="async"
    />
  `,
  styles: `
    :host {
      display: inline-flex;
      flex-shrink: 0;
      line-height: 0;
      --brand-size: 2rem;
    }
    :host.size-sm {
      --brand-size: 1.65rem;
    }
    :host.size-lg {
      --brand-size: 2.75rem;
    }
    .mark {
      display: block;
      width: var(--brand-size);
      height: var(--brand-size);
      object-fit: contain;
      object-position: center;
      border-radius: 0.45rem;
      background: #fa9412;
      flex-shrink: 0;
    }
  `,
})
export class BrandMarkComponent {
  @Input() size: "sm" | "md" | "lg" = "md";

  @HostBinding("class.size-sm")
  get small(): boolean {
    return this.size === "sm";
  }

  @HostBinding("class.size-lg")
  get large(): boolean {
    return this.size === "lg";
  }
}
