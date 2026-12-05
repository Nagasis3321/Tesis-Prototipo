import {
  Component,
  ElementRef,
  HostBinding,
  HostListener,
  Input,
  OnDestroy,
  ViewChild,
  ViewEncapsulation,
} from "@angular/core";

/** Etiqueta o cifra con explicación al posar / enfocar. */
@Component({
  selector: "app-tip",
  standalone: true,
  encapsulation: ViewEncapsulation.None,
  template: `
    <span
      class="app-tip-trigger"
      [class.app-tip-block]="block"
      [class.app-tip-open]="open"
      tabindex="0"
      [attr.aria-label]="ariaLabel || text"
    >
      <ng-content />
    </span>
    @if (open) {
      <span
        #pop
        class="app-tip-pop"
        [class.app-tip-pop-above]="placeAbove"
        role="tooltip"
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
    }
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

  private static active: TipComponent | null = null;
  private popOnBody: HTMLElement | null = null;

  private readonly onScroll = (): void => {
    if (this.open) {
      this.close();
    }
  };

  private readonly onTouchOutside = (event: Event): void => {
    if (!this.open) {
      return;
    }
    const target = event.target as Node | null;
    if (!target) {
      return;
    }
    if (this.host.nativeElement.contains(target) || this.popOnBody?.contains(target)) {
      return;
    }
    this.close();
  };

  @HostBinding("class.app-tip-host-block")
  get hostBlock(): boolean {
    return this.block;
  }

  constructor(private readonly host: ElementRef<HTMLElement>) {
    document.addEventListener("scroll", this.onScroll, true);
    document.addEventListener("touchstart", this.onTouchOutside, { passive: true, capture: true });
  }

  ngOnDestroy(): void {
    document.removeEventListener("scroll", this.onScroll, true);
    document.removeEventListener("touchstart", this.onTouchOutside, true);
    this.detachPop();
    if (TipComponent.active === this) {
      TipComponent.active = null;
    }
  }

  @HostListener("mouseenter")
  onMouseEnter(): void {
    if (this.canHover()) {
      this.show();
    }
  }

  @HostListener("focusin")
  onFocusIn(): void {
    if (this.canHover()) {
      this.show();
    }
  }

  @HostListener("click", ["$event"])
  onClick(event: MouseEvent): void {
    if (this.canHover()) {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    if (this.open) {
      this.close();
    } else {
      this.show();
    }
  }

  @HostListener("mouseleave")
  onMouseLeave(): void {
    if (this.canHover()) {
      this.close();
    }
  }

  @HostListener("focusout")
  onFocusOut(): void {
    if (this.canHover()) {
      this.close();
    }
  }

  @HostListener("window:resize")
  onResize(): void {
    if (this.open) {
      this.place();
    }
  }

  private canHover(): boolean {
    return window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  }

  private show(): void {
    if (TipComponent.active && TipComponent.active !== this) {
      TipComponent.active.close();
    }
    TipComponent.active = this;
    this.open = true;
    requestAnimationFrame(() => {
      this.attachPop();
      requestAnimationFrame(() => this.place());
    });
  }

  private close(): void {
    this.open = false;
    this.detachPop();
    if (TipComponent.active === this) {
      TipComponent.active = null;
    }
  }

  /** Mueve el globo a body para evitar overflow del panel móvil. */
  private attachPop(): void {
    const pop = this.popRef?.nativeElement;
    if (!pop) {
      return;
    }
    if (pop.parentElement !== document.body) {
      document.body.appendChild(pop);
    }
    this.popOnBody = pop;
  }

  private detachPop(): void {
    if (this.popOnBody?.parentElement === document.body) {
      this.popOnBody.remove();
    }
    this.popOnBody = null;
  }

  private place(): void {
    if (!this.open) {
      return;
    }
    const trigger = this.host.nativeElement.querySelector(".app-tip-trigger") as HTMLElement | null;
    const pop = this.popOnBody ?? this.popRef?.nativeElement;
    if (!trigger || !pop) {
      return;
    }

    const pad = 10;
    const gap = 8;
    const vv = window.visualViewport;
    const vw = vv?.width ?? window.innerWidth;
    const vh = vv?.height ?? window.innerHeight;
    const offsetTop = vv?.offsetTop ?? 0;
    const offsetLeft = vv?.offsetLeft ?? 0;

    const maxW = Math.min(this.block ? 288 : 320, Math.max(160, vw - pad * 2));
    const rect = trigger.getBoundingClientRect();

    const blocker = this.nearestBlocker(trigger);
    const blockerTop = blocker ? blocker.getBoundingClientRect().top : Number.POSITIVE_INFINITY;
    const spaceBelowViewport = Math.max(0, offsetTop + vh - pad - (rect.bottom + gap));
    const spaceUntilBlocker = Math.max(0, blockerTop - (rect.bottom + gap));
    const spaceBelow = Math.min(spaceBelowViewport, spaceUntilBlocker);
    const spaceAbove = Math.max(0, rect.top - offsetTop - gap - pad);

    // Si el asa de respuesta (u otro bloque) está cerca, abrir arriba.
    this.placeAbove = spaceBelow < 88 || spaceAbove >= spaceBelow;
    if (this.placeAbove && spaceAbove < 48 && spaceBelow >= 48) {
      this.placeAbove = false;
    }

    this.popMaxHeight = Math.max(
      64,
      Math.min(240, this.placeAbove ? spaceAbove : Math.max(spaceBelow, 64)),
    );
    this.popWidth = maxW;
    pop.style.width = `${maxW}px`;
    pop.style.maxHeight = `${this.popMaxHeight}px`;

    const popH = Math.min(Math.max(pop.offsetHeight, 56), this.popMaxHeight);

    let left = rect.left;
    if (left + maxW > offsetLeft + vw - pad) {
      left = Math.min(rect.right, offsetLeft + vw - pad) - maxW;
    }
    left = Math.max(offsetLeft + pad, Math.min(left, offsetLeft + vw - pad - maxW));

    let top: number;
    if (this.placeAbove) {
      top = Math.max(offsetTop + pad, rect.top - gap - popH);
    } else {
      top = rect.bottom + gap;
      const limit = Math.min(offsetTop + vh - pad, Number.isFinite(blockerTop) ? blockerTop - gap : offsetTop + vh - pad);
      if (top + popH > limit) {
        if (spaceAbove >= 48) {
          this.placeAbove = true;
          this.popMaxHeight = Math.max(64, Math.min(240, spaceAbove));
          pop.style.maxHeight = `${this.popMaxHeight}px`;
          const flippedH = Math.min(Math.max(pop.offsetHeight, 56), this.popMaxHeight);
          top = Math.max(offsetTop + pad, rect.top - gap - flippedH);
        } else {
          top = Math.max(offsetTop + pad, limit - popH);
        }
      }
    }

    this.popLeft = Math.round(left);
    this.popTop = Math.round(top);
  }

  /** Asa de respuesta u otro bloque justo debajo en el mismo radar/panel. */
  private nearestBlocker(trigger: HTMLElement): HTMLElement | null {
    const root =
      trigger.closest(".radar-card") ||
      trigger.closest(".panel-body") ||
      trigger.closest(".detail") ||
      document.body;
    const candidates = root.querySelectorAll<HTMLElement>(".answer-sheet, .sheet-handle");
    const triggerBottom = trigger.getBoundingClientRect().bottom;
    let best: HTMLElement | null = null;
    let bestTop = Number.POSITIVE_INFINITY;
    Array.from(candidates).forEach((el) => {
      if (el.contains(trigger) || trigger.contains(el)) {
        return;
      }
      const top = el.getBoundingClientRect().top;
      if (top >= triggerBottom - 1 && top < bestTop) {
        best = el;
        bestTop = top;
      }
    });
    return best;
  }
}
