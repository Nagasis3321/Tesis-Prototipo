import {
  Component,
  ElementRef,
  HostBinding,
  HostListener,
  Input,
  OnDestroy,
  ViewChild,
} from "@angular/core";

/** Etiqueta o cifra con explicación al posar / enfocar. */
@Component({
  selector: "app-tip",
  standalone: true,
  template: `
    <span
      class="tip"
      [class.tip-block]="block"
      [class.open]="open"
      tabindex="0"
      [attr.aria-label]="ariaLabel || text"
    >
      <ng-content />
      <span
        #pop
        class="tip-pop"
        role="tooltip"
        [class.open]="open"
        [style.left.px]="popLeft"
        [style.top.px]="popTop"
        [style.width.px]="popWidth"
      >
        @if (label) {
          <strong>{{ label }}</strong>
        }
        {{ text }}
      </span>
    </span>
  `,
  styleUrl: "./tip.component.css",
})
export class TipComponent implements OnDestroy {
  /** Texto que aparece al posarse. */
  @Input({ required: true }) text = "";
  /** Título opcional dentro del globo. */
  @Input() label = "";
  /** aria-label; por defecto usa `text`. */
  @Input() ariaLabel = "";
  /** Si true, ocupa el ancho del contenedor (útil en KPIs). */
  @Input() block = false;

  @ViewChild("pop") private popRef?: ElementRef<HTMLElement>;

  open = false;
  popLeft = 0;
  popTop = 0;
  popWidth = 280;

  private readonly onScroll = (): void => {
    if (this.open) {
      this.open = false;
    }
  };

  @HostBinding("class.host-block")
  get hostBlock(): boolean {
    return this.block;
  }

  constructor(private readonly host: ElementRef<HTMLElement>) {
    document.addEventListener("scroll", this.onScroll, true);
  }

  ngOnDestroy(): void {
    document.removeEventListener("scroll", this.onScroll, true);
  }

  @HostListener("mouseenter")
  @HostListener("focusin")
  onEnter(): void {
    this.open = true;
    requestAnimationFrame(() => {
      requestAnimationFrame(() => this.place());
    });
  }

  @HostListener("mouseleave")
  @HostListener("focusout")
  onLeave(): void {
    this.open = false;
  }

  @HostListener("window:resize")
  onResize(): void {
    if (!this.open) {
      return;
    }
    this.place();
  }

  private place(): void {
    if (!this.open) {
      return;
    }
    const trigger = this.host.nativeElement.querySelector(".tip") as HTMLElement | null;
    const pop = this.popRef?.nativeElement;
    if (!trigger || !pop) {
      return;
    }

    const pad = 8;
    const gap = 6;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const maxW = Math.min(this.block ? 288 : 352, Math.max(160, vw - pad * 2));
    this.popWidth = maxW;
    pop.style.width = `${maxW}px`;

    const rect = trigger.getBoundingClientRect();
    const popH = Math.max(pop.offsetHeight, 48);

    let left = rect.left;
    if (left + maxW > vw - pad) {
      left = vw - pad - maxW;
    }
    left = Math.max(pad, left);

    const below = rect.bottom + gap;
    const above = rect.top - gap - popH;
    let top = below;
    if (below + popH > vh - pad && above >= pad) {
      top = above;
    } else if (below + popH > vh - pad) {
      top = Math.max(pad, vh - pad - popH);
    }

    this.popLeft = Math.round(left);
    this.popTop = Math.round(top);
  }
}
