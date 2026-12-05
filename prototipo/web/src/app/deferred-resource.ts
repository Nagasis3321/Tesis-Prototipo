import { signal } from "@angular/core";
import { Observable, of } from "rxjs";

export type LoadState = "idle" | "loading" | "ready" | "error";

type Waiter<T> = {
  next: (value: T) => void;
  error: (err: unknown) => void;
};

type Loader<T> = () => {
  start: (ok: (value: T) => void, fail: (err: unknown) => void) => void;
};

/**
 * Recurso con carga diferida + multicast.
 * - No hay red hasta el 1.er `watch()` / `prefetch()`.
 * - Varios subscribers comparten el mismo in-flight.
 * - Cache en memoria; `force` o stale disparan re-fetch.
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

  watch(force = false): Observable<T> {
    if (!force && this.isFresh()) {
      return of(this.data() as T);
    }
    return new Observable<T>((subscriber) => {
      this.waiters.push({
        next: (value) => {
          subscriber.next(value);
          subscriber.complete();
        },
        error: (err) => subscriber.error(err),
      });
      if (!this.loading) {
        this.startFetch();
      }
    });
  }

  prefetch(force = false): void {
    if (!force && (this.isFresh() || this.loading)) {
      return;
    }
    this.watch(force).subscribe({ next: () => undefined, error: () => undefined });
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
