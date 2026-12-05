import { signal } from "@angular/core";

export type LoadState = "idle" | "loading" | "ready" | "error";

type Waiter<T> = {
  next: (value: T) => void;
  error: (err: unknown) => void;
};

type Loader<T> = () => {
  start: (ok: (value: T) => void, fail: (err: unknown) => void) => void;
};

/**
 * Recurso con carga diferida + multicast (sin depender del shim de rxjs).
 * - No hay red hasta el 1.er `watch()` / `prefetch()`.
 * - Varios waiters comparten el mismo in-flight.
 */
export class DeferredResource<T> {
  readonly state = signal<LoadState>("idle");
  readonly data = signal<T | null>(null);
  readonly error = signal<string | null>(null);
  readonly fetchedAt = signal(0);

  private loading = false;
  private waiters: Waiter<T>[] = [];

  constructor(
    private readonly loader: Loader<T>,
    private readonly staleMs: number,
  ) {}

  snapshot(): T | null {
    return this.data();
  }

  isFresh(): boolean {
    return this.state() === "ready" && this.data() != null && Date.now() - this.fetchedAt() < this.staleMs;
  }

  /** Promesa: reusa cache fresco o espera el fetch en curso. */
  watch(force = false): Promise<T> {
    if (!force && this.isFresh()) {
      return Promise.resolve(this.data() as T);
    }
    return new Promise<T>((resolve, reject) => {
      this.waiters.push({ next: resolve, error: reject });
      if (!this.loading) {
        this.startFetch();
      }
    });
  }

  prefetch(force = false): void {
    if (!force && (this.isFresh() || this.loading)) {
      return;
    }
    void this.watch(force).catch(() => undefined);
  }

  invalidate(): void {
    this.fetchedAt.set(0);
    if (this.state() === "ready") {
      this.state.set("idle");
    }
  }

  private startFetch(): void {
    this.loading = true;
    this.state.set("loading");
    this.error.set(null);
    this.loader().start(
      (value) => {
        this.data.set(value);
        this.state.set("ready");
        this.error.set(null);
        this.fetchedAt.set(Date.now());
        this.loading = false;
        this.flush(value, null);
      },
      (err) => {
        this.state.set("error");
        this.error.set(errMessage(err));
        this.loading = false;
        this.flush(null, err);
      },
    );
  }

  private flush(value: T | null, err: unknown | null): void {
    const batch = this.waiters.splice(0, this.waiters.length);
    for (const w of batch) {
      if (err != null) {
        w.error(err);
      } else {
        w.next(value as T);
      }
    }
  }
}

function errMessage(err: unknown): string {
  if (err && typeof err === "object" && "message" in err) {
    return String((err as { message: unknown }).message || "error");
  }
  return "error";
}
