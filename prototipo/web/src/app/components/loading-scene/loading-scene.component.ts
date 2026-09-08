import { Component, Input, OnDestroy, OnInit, signal } from "@angular/core";
import { CubeLoaderComponent } from "./cube-loader.component";
import { PressLoaderComponent } from "./press-loader.component";
import { RingsLoaderComponent } from "./rings-loader.component";
import { TetrominoLoaderComponent } from "./tetromino-loader.component";
import { ShapesLoaderComponent } from "./shapes-loader.component";
import { CatLoaderComponent } from "./cat-loader.component";
import { SkateLoaderComponent } from "./skate-loader.component";
import { LOADING_MESSAGES, LoadingAnim, pickLoadingAnim } from "./loading-variants";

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

  protected readonly shown = signal<LoadingAnim>("cube");
  protected readonly message = signal(LOADING_MESSAGES[0]);

  private msgIdx = 0;
  private msgTimer: ReturnType<typeof setInterval> | null = null;

  ngOnInit(): void {
    this.shown.set(this.variant === "auto" ? pickLoadingAnim() : this.variant);
    this.message.set(this.messages[0] || LOADING_MESSAGES[0]);
    if (this.messages.length > 1) {
      this.msgTimer = setInterval(() => this.nextMsg(), this.messageMs);
    }
  }

  ngOnDestroy(): void {
    if (this.msgTimer) {
      clearInterval(this.msgTimer);
    }
  }

  private nextMsg(): void {
    this.msgIdx = (this.msgIdx + 1) % this.messages.length;
    this.message.set(this.messages[this.msgIdx]);
  }
}
