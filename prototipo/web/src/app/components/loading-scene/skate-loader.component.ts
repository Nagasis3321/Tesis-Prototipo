import { Component, HostListener, OnDestroy, signal } from "@angular/core";

export type SkatePose = "idle" | "jump" | "fast" | "slow" | "crouch";

@Component({
  selector: "app-skate-loader",
  standalone: true,
  template: `
    <div class="pad">
      <div class="loading" [attr.data-pose]="pose()" aria-hidden="true">
        <div class="skate">
          <div class="body">
            <div class="arm back"></div>
            <div class="arm front"></div>
            <div class="leg back"></div>
            <div class="leg front"></div>
          </div>
          <div class="board">
            <svg viewBox="0 0 34 8">
              <path
                d="M0.897306 0.911767C1.22218 0.30263 1.97934 0.072188 2.58848 0.397061L2.91936 0.573532C3.75214 1.01768 4.68144 1.25 5.62525 1.25H28.3752C29.3191 1.25 30.2484 1.01768 31.0811 0.573532L31.412 0.397061C32.0212 0.072188 32.7783 0.30263 33.1032 0.911767C33.4281 1.5209 33.1976 2.27807 32.5885 2.60294L32.2576 2.77941C31.0627 3.41667 29.7294 3.75 28.3752 3.75H27.9692C28.5841 4.09118 29.0002 4.747 29.0002 5.5C29.0002 6.60457 28.1048 7.5 27.0002 7.5C25.8957 7.5 25.0002 6.60457 25.0002 5.5C25.0002 4.747 25.4164 4.09118 26.0312 3.75H7.96925C8.5841 4.09118 9.00025 4.747 9.00025 5.5C9.00025 6.60457 8.10482 7.5 7.00025 7.5C5.89568 7.5 5.00025 6.60457 5.00025 5.5C5.00025 4.747 5.41639 4.09118 6.03124 3.75H5.62525C4.27109 3.75 2.93774 3.41667 1.74289 2.77941L1.41201 2.60294C0.802874 2.27807 0.572432 1.5209 0.897306 0.911767Z"
              />
            </svg>
          </div>
          <div class="line top"></div>
          <div class="line bottom"></div>
        </div>
      </div>
      <div class="keys" aria-hidden="true">
        <button type="button" class="key up" [class.on]="held('jump')" (pointerdown)="press('jump', $event)" (pointerup)="release('jump')" (pointercancel)="release('jump')" (pointerleave)="release('jump')">W</button>
        <button type="button" class="key left" [class.on]="held('slow')" (pointerdown)="press('slow', $event)" (pointerup)="release('slow')" (pointercancel)="release('slow')" (pointerleave)="release('slow')">A</button>
        <button type="button" class="key down" [class.on]="held('crouch')" (pointerdown)="press('crouch', $event)" (pointerup)="release('crouch')" (pointercancel)="release('crouch')" (pointerleave)="release('crouch')">S</button>
        <button type="button" class="key right" [class.on]="held('fast')" (pointerdown)="press('fast', $event)" (pointerup)="release('fast')" (pointercancel)="release('fast')" (pointerleave)="release('fast')">D</button>
      </div>
      <p class="hint">WASD para mover</p>
    </div>
  `,
  styleUrl: "./skate-loader.component.css",
})
export class SkateLoaderComponent implements OnDestroy {
  protected readonly pose = signal<SkatePose>("idle");
  private keys = new Set<SkatePose>();
  private jumpTimer: ReturnType<typeof setTimeout> | null = null;

  ngOnDestroy(): void {
    this.clearJump();
  }

  @HostListener("window:keydown", ["$event"])
  onKeyDown(event: KeyboardEvent): void {
    const action = this.mapKey(event);
    if (!action) {
      return;
    }
    event.preventDefault();
    if (event.repeat) {
      return;
    }
    this.press(action);
  }

  @HostListener("window:keyup", ["$event"])
  onKeyUp(event: KeyboardEvent): void {
    const action = this.mapKey(event);
    if (!action) {
      return;
    }
    event.preventDefault();
    this.release(action);
  }

  protected held(action: SkatePose): boolean {
    return this.keys.has(action) || this.pose() === action;
  }

  protected press(action: SkatePose, event?: Event): void {
    event?.preventDefault();
    if (action === "jump") {
      this.startJump();
      return;
    }
    this.keys.add(action);
    this.syncPose();
  }

  protected release(action: SkatePose): void {
    if (action === "jump") {
      return;
    }
    this.keys.delete(action);
    this.syncPose();
  }

  @HostListener("window:blur")
  onBlur(): void {
    this.keys.clear();
    if (this.pose() !== "jump") {
      this.pose.set("idle");
    }
  }

  private mapKey(event: KeyboardEvent): SkatePose | null {
    const key = event.key.toLowerCase();
    if (key === "w" || key === "arrowup" || key === " ") {
      return "jump";
    }
    if (key === "a" || key === "arrowleft") {
      return "slow";
    }
    if (key === "s" || key === "arrowdown") {
      return "crouch";
    }
    if (key === "d" || key === "arrowright") {
      return "fast";
    }
    return null;
  }

  private startJump(): void {
    if (this.pose() === "jump") {
      return;
    }
    this.pose.set("jump");
    this.clearJump();
    this.jumpTimer = setTimeout(() => {
      this.jumpTimer = null;
      this.syncPose();
    }, 1150);
  }

  private syncPose(): void {
    if (this.jumpTimer) {
      return;
    }
    if (this.keys.has("crouch")) {
      this.pose.set("crouch");
      return;
    }
    if (this.keys.has("fast")) {
      this.pose.set("fast");
      return;
    }
    if (this.keys.has("slow")) {
      this.pose.set("slow");
      return;
    }
    this.pose.set("idle");
  }

  private clearJump(): void {
    if (this.jumpTimer) {
      clearTimeout(this.jumpTimer);
      this.jumpTimer = null;
    }
  }
}
