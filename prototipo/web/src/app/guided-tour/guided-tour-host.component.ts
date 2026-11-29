import {
  Component,
  HostListener,
  OnDestroy,
  effect,
  inject,
  signal,
} from "@angular/core";
import { GuidedTourService } from "./guided-tour.service";

type HoleRect = { top: number; left: number; width: number; height: number };
type CardPos = { top: number; left: number; width: number; bottom?: number };

@Component({
  selector: "app-guided-tour-host",
  standalone: true,
  template: `
    @if (tour.active() && tour.step(); as step) {
      <div
        class="tour-root"
        role="dialog"
        aria-modal="true"
        [attr.aria-label]="'Guía visual: ' + step.title"
        [class.tour-mobile]="mobile()"
      >
        @if (hole(); as h) {
          <div
            class="tour-catch"
            (click)="tour.stop()"
            (wheel)="onOverlayWheel($event)"
          ></div>
          <div
            class="tour-hole"
            [style.top.px]="h.top"
            [style.left.px]="h.left"
            [style.width.px]="h.width"
            [style.height.px]="h.height"
          ></div>
        } @else {
          <div
            class="tour-shade"
            (click)="tour.stop()"
            (wheel)="onOverlayWheel($event)"
          ></div>
        }

        <div
          class="tour-card"
          [class.tour-card-dock]="mobile()"
          [style.top]="card().bottom == null ? card().top + 'px' : null"
          [style.bottom]="card().bottom != null ? card().bottom + 'px' : null"
          [style.left.px]="card().left"
          [style.width.px]="card().width"
          (click)="$event.stopPropagation()"
          (wheel)="onOverlayWheel($event)"
        >
          <div class="tour-meta">
            <span class="tour-pill">
              {{ label() }} · {{ tour.stepIndex() + 1 }}/{{ tour.total() }}
            </span>
            <span class="tour-demo">{{ mobile() ? "Móvil" : "Escritorio" }} · ? Guía</span>
          </div>
          <h2 class="tour-title">{{ step.title }}</h2>
          <p class="tour-body">{{ step.body }}</p>
          <div class="tour-do">
            <p class="tour-do-label">Qué hacer</p>
            <p class="tour-do-text">{{ step.action }}</p>
          </div>
          @if (!hole()) {
            <p class="tour-miss">
              El control no está a la vista. Desplazá o tocá Siguiente.
            </p>
          }
          <div class="tour-dots" role="tablist" aria-label="Pasos de la guía">
            @for (s of tour.steps(); track s.target; let i = $index) {
              <button
                type="button"
                class="tour-dot"
                role="tab"
                [class.on]="i === tour.stepIndex()"
                [attr.aria-selected]="i === tour.stepIndex()"
                [attr.aria-label]="'Ir al paso ' + (i + 1) + ': ' + s.title"
                (click)="goTo(i)"
              ></button>
            }
          </div>
          <div class="tour-actions">
            <button type="button" class="tour-ghost" (click)="tour.stop()">Saltar</button>
            <div class="tour-nav">
              <button
                type="button"
                class="tour-btn"
                [disabled]="tour.stepIndex() === 0"
                (click)="tour.prev()"
              >
                Atrás
              </button>
              <button type="button" class="tour-btn tour-accent" (click)="tour.next()">
                {{ tour.stepIndex() >= tour.total() - 1 ? "Listo" : "Siguiente" }}
              </button>
            </div>
          </div>
        </div>

        @if (moreBelow()) {
          <button
            type="button"
            class="tour-scroll-hint"
            [style.bottom.px]="scrollHintBottom()"
            (click)="scrollMore()"
            (wheel)="onOverlayWheel($event)"
          >
            <span class="tour-scroll-label">{{ moreBelowLabel() }}</span>
            <span class="tour-scroll-arrow" aria-hidden="true">↓</span>
          </button>
        }
      </div>
    }
  `,
  styleUrl: "./guided-tour-host.component.css",
})
export class GuidedTourHostComponent implements OnDestroy {
  protected readonly tour = inject(GuidedTourService);

  readonly hole = signal<HoleRect | null>(null);
  readonly moreBelow = signal(false);
  readonly mobile = signal(false);
  readonly card = signal<CardPos>({ top: 16, left: 16, width: 320 });

  private raf = 0;
  private scrollTimer: ReturnType<typeof setTimeout> | null = null;
  private lastTarget: string | null = null;
  private ro: ResizeObserver | null = null;
  private targetRo: ResizeObserver | null = null;
  private observedScroll: HTMLElement | null = null;
  private observedTarget: HTMLElement | null = null;

  constructor() {
    this.mobile.set(this.readMobile());
    window.visualViewport?.addEventListener("resize", this.onViewportChange);
    window.visualViewport?.addEventListener("scroll", this.onViewportChange);

    effect(() => {
      if (!this.tour.active() || !this.tour.step()) {
        this.hole.set(null);
        this.moreBelow.set(false);
        this.lastTarget = null;
        this.unbindScrollParent();
        this.unbindTargetObserver();
        return;
      }
      const step = this.tour.step();
      this.tour.viewId();
      this.tour.stepIndex();
      const target = step?.target ?? null;
      const changed = target !== this.lastTarget;
      this.lastTarget = target;
      queueMicrotask(() => {
        if (changed) {
          this.bringTargetIntoView();
        } else {
          this.measure();
        }
      });
    });

    if (typeof ResizeObserver !== "undefined") {
      this.ro = new ResizeObserver(() => this.scheduleMeasure());
      this.ro.observe(document.documentElement);
    }
  }

  ngOnDestroy(): void {
    if (this.raf) {
      cancelAnimationFrame(this.raf);
    }
    if (this.scrollTimer) {
      clearTimeout(this.scrollTimer);
    }
    this.unbindScrollParent();
    this.unbindTargetObserver();
    this.ro?.disconnect();
    window.visualViewport?.removeEventListener("resize", this.onViewportChange);
    window.visualViewport?.removeEventListener("scroll", this.onViewportChange);
  }

  private onViewportChange = (): void => {
    this.mobile.set(this.readMobile());
    this.scheduleMeasure();
  };

  @HostListener("window:resize")
  onResize(): void {
    this.mobile.set(this.readMobile());
    this.scheduleMeasure();
  }

  @HostListener("window:orientationchange")
  onOrient(): void {
    this.mobile.set(this.readMobile());
    setTimeout(() => this.scheduleMeasure(), 200);
  }

  protected label(): string {
    return this.tour.viewLabel();
  }

  protected moreBelowLabel(): string {
    const target = this.tour.step()?.target;
    if (this.tour.viewId() === "ficha" && (target === "form" || target === "cta")) {
      return "El registro continúa abajo";
    }
    return "Hay más contenido abajo";
  }

  protected scrollHintBottom(): number {
    // Encima de la tarjeta dockeada.
    return this.mobile() ? 12 + Math.min(280, window.innerHeight * 0.42) : 16;
  }

  protected goTo(index: number): void {
    this.tour.goToStep(index);
  }

  protected onOverlayWheel(event: WheelEvent): void {
    event.preventDefault();
    const scroller = this.scrollParent();
    if (!scroller) {
      return;
    }
    scroller.scrollTop += event.deltaY;
    scroller.scrollLeft += event.deltaX;
    this.scheduleMeasure();
  }

  protected scrollMore(): void {
    const scroller = this.scrollParent();
    if (!scroller) {
      return;
    }
    scroller.scrollBy({
      top: Math.min(240, scroller.clientHeight * 0.4),
      behavior: "smooth",
    });
  }

  private readMobile(): boolean {
    return window.matchMedia("(max-width: 720px)").matches;
  }

  private viewport() {
    const vv = window.visualViewport;
    return {
      top: vv?.offsetTop ?? 0,
      left: vv?.offsetLeft ?? 0,
      width: vv?.width ?? window.innerWidth,
      height: vv?.height ?? window.innerHeight,
    };
  }

  private bringTargetIntoView(): void {
    const step = this.tour.step();
    if (!step) {
      return;
    }
    const el = this.targetEl(step.target);
    if (!el || !this.isPresent(el)) {
      this.hole.set(null);
      this.moreBelow.set(false);
      this.placeCardFallback();
      return;
    }
    this.bindScrollParent(el);
    this.bindTargetObserver(el);

    // En móvil / contenedores altos: alinear al inicio visible, no al centro
    // (el centro dejaba el spotlight “al medio” del bloque).
    const tall = el.getBoundingClientRect().height > window.innerHeight * 0.55;
    el.scrollIntoView({
      block: tall || this.mobile() ? "start" : "nearest",
      inline: "nearest",
      behavior: "smooth",
    });
    if (this.scrollTimer) {
      clearTimeout(this.scrollTimer);
    }
    this.scrollTimer = setTimeout(() => this.measure(), 340);
    this.measure();
  }

  private scheduleMeasure(): void {
    if (!this.tour.active()) {
      return;
    }
    if (this.raf) {
      cancelAnimationFrame(this.raf);
    }
    this.raf = requestAnimationFrame(() => this.measure());
  }

  private measure(): void {
    const step = this.tour.step();
    if (!step) {
      this.hole.set(null);
      this.moreBelow.set(false);
      return;
    }
    const el = this.targetEl(step.target);
    if (!el || !this.isPresent(el)) {
      this.hole.set(null);
      this.moreBelow.set(false);
      this.placeCardFallback();
      return;
    }

    this.bindScrollParent(el);
    this.bindTargetObserver(el);

    const pad = this.mobile() ? 4 : 8;
    const r = el.getBoundingClientRect();
    const vp = this.viewport();

    // Intersección real con el viewport: el hueco = lo que el usuario ve.
    const left = Math.max(vp.left + 2, r.left - pad);
    const top = Math.max(vp.top + 2, r.top - pad);
    const right = Math.min(vp.left + vp.width - 2, r.right + pad);
    const bottom = Math.min(vp.top + vp.height - 2, r.bottom + pad);
    const width = right - left;
    const height = bottom - top;

    if (width < 4 || height < 4) {
      this.hole.set(null);
      this.moreBelow.set(true);
      this.placeCardFallback();
      return;
    }

    // NO movemos el hueco para “hacerle lugar” a la tarjeta: eso desalinea el spotlight.
    this.hole.set({ top, left, width, height });

    const scroller = this.scrollParent();
    const pageCanScroll = scroller
      ? scroller.scrollTop + scroller.clientHeight < scroller.scrollHeight - 12
      : false;
    const continuesBelow = r.bottom > vp.top + vp.height - 8;
    this.moreBelow.set(continuesBelow || (pageCanScroll && (step.target === "form" || tallEnough(r))));

    this.placeCardAround({ top, left, width, height }, vp);
  }

  private placeCardAround(hole: HoleRect, vp: { top: number; left: number; width: number; height: number }): void {
    const gap = 10;
    const isMobile = this.mobile();
    const cardW = isMobile
      ? Math.min(vp.width - 16, vp.width * 0.96)
      : Math.min(340, vp.width - 24);
    const estH = isMobile ? Math.min(280, vp.height * 0.42) : 260;

    if (isMobile) {
      // Dock inferior a ancho casi completo; el spotlight queda arriba intacto.
      this.card.set({
        top: 0,
        bottom: 8,
        left: vp.left + (vp.width - cardW) / 2,
        width: cardW,
      });
      return;
    }

    const spaceBelow = vp.top + vp.height - (hole.top + hole.height);
    const spaceAbove = hole.top - vp.top;
    let top: number;
    let left = hole.left;

    if (spaceBelow >= estH + gap + 12) {
      top = hole.top + hole.height + gap;
    } else if (spaceAbove >= estH + gap + 12) {
      top = hole.top - estH - gap;
    } else {
      // Al costado o esquina libre sin tocar el rect del target.
      top = Math.min(hole.top, vp.top + vp.height - estH - 12);
      const rightOf = hole.left + hole.width + gap;
      const leftOf = hole.left - cardW - gap;
      if (rightOf + cardW <= vp.left + vp.width - 8) {
        left = rightOf;
      } else if (leftOf >= vp.left + 8) {
        left = leftOf;
      } else {
        left = vp.left + vp.width - cardW - 12;
        top = vp.top + vp.height - estH - 12;
      }
    }

    if (left + cardW > vp.left + vp.width - 8) {
      left = vp.left + vp.width - cardW - 8;
    }
    if (left < vp.left + 8) {
      left = vp.left + 8;
    }
    if (top < vp.top + 8) {
      top = vp.top + 8;
    }
    if (top + estH > vp.top + vp.height - 8) {
      top = Math.max(vp.top + 8, vp.top + vp.height - estH - 8);
    }

    this.card.set({ top, left, width: cardW });
  }

  private placeCardFallback(): void {
    const vp = this.viewport();
    const isMobile = this.mobile();
    const cardW = isMobile ? Math.min(vp.width - 16, vp.width * 0.96) : 320;
    if (isMobile) {
      this.card.set({
        top: 0,
        bottom: 8,
        left: vp.left + (vp.width - cardW) / 2,
        width: cardW,
      });
      return;
    }
    this.card.set({
      top: vp.top + vp.height / 2 - 130,
      left: vp.left + (vp.width - cardW) / 2,
      width: cardW,
    });
  }

  private targetEl(target: string): HTMLElement | null {
    return document.querySelector(`[data-tour="${target}"]`) as HTMLElement | null;
  }

  private isPresent(el: HTMLElement): boolean {
    const style = getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden") {
      return false;
    }
    // offsetParent null puede pasar en fixed; usamos rect.
    const r = el.getBoundingClientRect();
    return r.width >= 2 && r.height >= 2;
  }

  private scrollParent(): HTMLElement | null {
    const step = this.tour.step();
    const el = step ? this.targetEl(step.target) : null;
    let node: HTMLElement | null = el;
    while (node && node !== document.documentElement) {
      const style = getComputedStyle(node);
      const oy = style.overflowY;
      if (
        (oy === "auto" || oy === "scroll" || oy === "overlay") &&
        node.scrollHeight > node.clientHeight + 1
      ) {
        return node;
      }
      node = node.parentElement;
    }
    return (
      (document.querySelector("app-ficha-view") as HTMLElement | null) ||
      (document.querySelector("app-chat-view") as HTMLElement | null) ||
      (document.querySelector("app-resumen-view") as HTMLElement | null) ||
      (document.querySelector("app-feedback-view") as HTMLElement | null) ||
      (document.querySelector(".stage > *:not(router-outlet)") as HTMLElement | null)
    );
  }

  private bindScrollParent(el: HTMLElement): void {
    let scroller: HTMLElement | null = null;
    let node: HTMLElement | null = el;
    while (node && node !== document.documentElement) {
      const style = getComputedStyle(node);
      const oy = style.overflowY;
      if (
        (oy === "auto" || oy === "scroll" || oy === "overlay") &&
        node.scrollHeight > node.clientHeight + 1
      ) {
        scroller = node;
        break;
      }
      node = node.parentElement;
    }
    if (scroller === this.observedScroll) {
      return;
    }
    this.unbindScrollParent();
    if (!scroller) {
      return;
    }
    this.observedScroll = scroller;
    scroller.addEventListener("scroll", this.onScrollParent, { passive: true });
  }

  private unbindScrollParent(): void {
    if (this.observedScroll) {
      this.observedScroll.removeEventListener("scroll", this.onScrollParent);
      this.observedScroll = null;
    }
  }

  private bindTargetObserver(el: HTMLElement): void {
    if (el === this.observedTarget) {
      return;
    }
    this.unbindTargetObserver();
    this.observedTarget = el;
    if (typeof ResizeObserver === "undefined") {
      return;
    }
    this.targetRo = new ResizeObserver(() => this.scheduleMeasure());
    this.targetRo.observe(el);
  }

  private unbindTargetObserver(): void {
    this.targetRo?.disconnect();
    this.targetRo = null;
    this.observedTarget = null;
  }

  private onScrollParent = (): void => {
    this.scheduleMeasure();
  };
}

function tallEnough(r: DOMRect): boolean {
  return r.height > window.innerHeight * 0.7;
}
