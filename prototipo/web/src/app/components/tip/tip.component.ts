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
        [class.above]="placeAbove"
        [style.left.px]="popLeft"
        [style.top.px]="popTop"
        [style.width.px]="popWidth"
        [style.maxHeight.px]="popMaxHeight"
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
  placeAbove = false;
  popLeft = 0;
  popTop = 0;
  popWidth = 280;
  popMaxHeight = 240;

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

    const pad = 10;
    const gap = 8;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const maxW = Math.min(this.block ? 288 : 352, Math.max(160, vw - pad * 2));
    const rect = trigger.getBoundingClientRect();

    const spaceBelow = Math.max(0, vh - pad - (rect.bottom + gap));
    const spaceAbove = Math.max(0, rect.top - gap - pad);
    // Filas bajas (T_inf / Total): preferí arriba si hay más aire o si abajo no alcanza.
    const preferAbove =
      rect.top > vh * 0.42 || spaceAbove >= spaceBelow || spaceBelow < 96;

    this.placeAbove = preferAbove && spaceAbove >= 48;
    this.popMaxHeight = Math.max(
      72,
      Math.min(280, this.placeAbove ? spaceAbove : spaceBelow || spaceAbove),
    );
    this.popWidth = maxW;

    pop.style.width = `${maxW}px`;
    pop.style.maxHeight = `${this.popMaxHeight}px`;

    const popH = Math.min(Math.max(pop.offsetHeight, 48), this.popMaxHeight);

    let left = rect.left;
    if (left + maxW > vw - pad) {
      left = Math.min(rect.right, vw - pad) - maxW;
    }
    left = Math.max(pad, Math.min(left, vw - pad - maxW));

    let top: number;
    if (this.placeAbove) {
      top = rect.top - gap - popH;
      if (top < pad) {
        top = pad;
      }
    } else {
      top = rect.bottom + gap;
      if (top + popH > vh - pad) {
        if (spaceAbove >= 48) {
          this.placeAbove = true;
          this.popMaxHeight = Math.max(72, Math.min(280, spaceAbove));
          pop.style.maxHeight = `${this.popMaxHeight}px`;
          const flippedH = Math.min(Math.max(pop.offsetHeight, 48), this.popMaxHeight);
          top = Math.max(pad, rect.top - gap - flippedH);
        } else {
          top = Math.max(pad, vh - pad - popH);
        }
      }
    }

    this.popLeft = Math.round(left);
    this.popTop = Math.round(top);

    // Segunda pasada con altura real ya pintada.
    requestAnimationFrame(() => {
      if (!this.open || !this.popRef?.nativeElement) {
        return;
      }
      const el = this.popRef.nativeElement;
      const h = el.offsetHeight;
      if (this.placeAbove) {
        const nextTop = Math.max(pad, rect.top - gap - h);
        if (nextTop !== this.popTop) {
          this.popTop = Math.round(nextTop);
        }
      } else if (this.popTop + h > vh - pad) {
        this.popTop = Math.round(Math.max(pad, vh - pad - h));
      }
    });
  }
}
