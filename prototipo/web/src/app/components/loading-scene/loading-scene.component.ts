import { Component, Input, OnDestroy, OnInit, computed, signal } from "@angular/core";
import { CubeLoaderComponent } from "./cube-loader.component";
import { PressLoaderComponent } from "./press-loader.component";
import { RingsLoaderComponent } from "./rings-loader.component";
import { TetrominoLoaderComponent } from "./tetromino-loader.component";
import { ShapesLoaderComponent } from "./shapes-loader.component";
import { CatLoaderComponent } from "./cat-loader.component";
import { SkateLoaderComponent } from "./skate-loader.component";
import { LOADING_ANIMS, LOADING_MESSAGES, LoadingAnim, pickLoadingAnim } from "./loading-variants";

@Component({
  selector: "app-loading-scene",
  standalone: true,
  imports: [
    CubeLoaderComponent,
    PressLoaderComponent,
    RingsLoaderComponent,
    TetrominoLoaderComponent,
    ShapesLoaderComponent,
    CatLoaderComponent,
    SkateLoaderComponent,
  ],
  templateUrl: "./loading-scene.component.html",
  styleUrl: "./loading-scene.component.css",
})
export class LoadingSceneComponent implements OnInit, OnDestroy {
  @Input() variant: LoadingAnim | "auto" = "auto";
  @Input() messages: string[] = LOADING_MESSAGES;
  @Input() messageMs = 3200;
  @Input() estimateSec = 20;

  protected readonly shown = signal<LoadingAnim>("cube");
  protected readonly message = signal(LOADING_MESSAGES[0]);
  protected readonly remaining = signal(20);
  protected readonly etaLabel = computed(() => {
    const left = this.remaining();
    if (left <= 0) {
      return "Ya casi termina…";
    }
    return `Quedan unos ${left} s`;
  });

  private msgIdx = 0;
  private msgTimer: ReturnType<typeof setInterval> | null = null;
  private etaTimer: ReturnType<typeof setInterval> | null = null;

  ngOnInit(): void {
    const forced = new URLSearchParams(globalThis.location?.search ?? "").get("loader");
    const valid = LOADING_ANIMS.find((name) => name === forced);
    if (valid) {
      this.shown.set(valid);
    } else {
      this.shown.set(this.variant === "auto" ? pickLoadingAnim() : this.variant);
    }
    this.message.set(this.messages[0] || LOADING_MESSAGES[0]);
    this.remaining.set(Math.max(1, Math.round(this.estimateSec)));
    if (this.messages.length > 1) {
      this.msgTimer = setInterval(() => this.nextMsg(), this.messageMs);
    }
    this.etaTimer = setInterval(() => {
      this.remaining.update((n) => (n > 0 ? n - 1 : 0));
    }, 1000);
  }

  ngOnDestroy(): void {
    if (this.msgTimer) {
      clearInterval(this.msgTimer);
    }
    if (this.etaTimer) {
      clearInterval(this.etaTimer);
    }
  }

  private nextMsg(): void {
    this.msgIdx = (this.msgIdx + 1) % this.messages.length;
    this.message.set(this.messages[this.msgIdx]);
  }
}
