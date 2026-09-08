import { Component, OnDestroy, OnInit, signal } from "@angular/core";

const TYPES = ["circle", "semi-circle", "square", "triangle", "triangle-2", "rectangle"] as const;
const COLORS = ["#6cb6ff", "#4a9eef", "#a8d4ff", "#2d7ad4", "#d4ebff"];

interface Geom {
  id: number;
  type: string;
  up: boolean;
  left: string;
  variance: string;
  scale: string;
  rotation: string;
  color: string;
}

@Component({
  selector: "app-shapes-loader",
  standalone: true,
  template: `
    <div class="arena" aria-hidden="true">
      <div class="floor"></div>
      @for (item of items(); track item.id) {
        <div
          class="geom"
          [class]="item.type"
          [class.bounce-up]="item.up"
          [class.bounce-down]="!item.up"
          [style.left]="item.left"
          [style.--bounce-variance]="item.variance"
          [style.--base_scale]="item.scale"
          [style.--rotation]="item.rotation"
          [style.--color]="item.color"
        ></div>
      }
    </div>
  `,
  styleUrl: "./shapes-loader.component.css",
})
export class ShapesLoaderComponent implements OnInit, OnDestroy {
  protected readonly items = signal<Geom[]>([]);
  private timers: ReturnType<typeof setInterval | typeof setTimeout>[] = [];

  ngOnInit(): void {
    this.items.set([0, 1, 2].map((id) => this.roll(id, false)));
    this.items().forEach((_, i) => {
      const start = window.setTimeout(() => {
        this.bounce(i);
        this.timers.push(window.setInterval(() => this.bounce(i), 740));
      }, i * 90);
      this.timers.push(start);
    });
  }

  ngOnDestroy(): void {
    for (const t of this.timers) {
      clearInterval(t);
      clearTimeout(t);
    }
  }

  private bounce(index: number): void {
    this.items.update((list) => {
      const next = [...list];
      next[index] = this.roll(index, true);
      return next;
    });
    const down = window.setTimeout(() => {
      this.items.update((list) => {
        const next = [...list];
        if (next[index]) {
          next[index] = { ...next[index], up: false };
        }
        return next;
      });
    }, 400);
    this.timers.push(down);
  }

  private roll(id: number, up: boolean): Geom {
    const offset = Math.random() * 4 - 2;
    const sign = offset >= 0 ? "+ " : "- ";
    return {
      id,
      type: TYPES[Math.floor(Math.random() * TYPES.length)],
      up,
      left: `calc(50% ${sign}${Math.abs(offset)}%)`,
      variance: `${Math.random() * 10 - 5}%`,
      scale: `${Math.random() * 4 + 3.2}cqh`,
      rotation: `${Math.random() * 180 - 90}deg`,
      color: COLORS[Math.floor(Math.random() * COLORS.length)],
    };
  }
}
