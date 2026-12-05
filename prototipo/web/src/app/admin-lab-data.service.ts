import { Injectable, inject, signal } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { Observable, of } from "rxjs";
import { AdminAuthService } from "./admin-auth.service";
import { LabStore } from "./lab.store";
import { deepCamel } from "./lab-map";
import { LabTotals, MethodStat } from "./lab.types";

/** Vistas admin que definen prioridad de red. */
export type AdminViewId =
  | "panel"
  | "usuarios"
  | "banco"
  | "trazas"
  | "analisis"
  | "exportacion"
  | "hipotesis";

export type LoadState = "idle" | "loading" | "ready" | "error";

type Waiter<T> = {
  next: (value: T) => void;
  error: (err: unknown) => void;
};

type Loader<T> = () => {
  /** Dispara el HTTP; debe llamar ok/fail exactamente una vez. */
  start: (ok: (value: T) => void, fail: (err: unknown) => void) => void;
};

const PULSE_MS = 45_000;
const BUNDLE_STALE_MS = 5 * 60_000;
const AGG_STALE_MS = 3 * 60_000;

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

  /** Valor actual (puede ser null si aún no cargó). */
  snapshot(): T | null {
    return this.data();
  }

  /** ¿Cache fresco? */
  isFresh(): boolean {
    return this.state() === "ready" && this.data() != null && Date.now() - this.fetchedAt() < this.staleMs;
  }

  /**
   * Observable suscribible.
   * Carga diferida: el HTTP arranca con el primer subscribe (o si `force`/stale).
   */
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

  /** Dispara la carga sin que la vista tenga que suscribirse (prefetch). */
  prefetch(force = false): void {
    if (!force && (this.isFresh() || this.loading)) {
      return;
    }
    this.watch(force).subscribe({ next: () => undefined, error: () => undefined });
  }

  /** Invalida cache (el próximo watch vuelve a pedir). */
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

/**
 * Service Angular del laboratorio admin.
 *
 * Uso típico en una vista:
 * ```ts
 * this.data.enter('analisis');
 * this.data.decision.watch().subscribe({ next: (d) => this.payload.set(d) });
 * ```
 *
 * - `enter(vista)`: prioriza lo visible y prefetch paralelo del resto.
 * - Cada `DeferredResource.watch()` es suscribible y diferido.
 * - Pulso ~45s con `/stats` (solo revalida agregados si el corte cambió).
 */
@Injectable({ providedIn: "root" })
export class AdminLabDataService {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AdminAuthService);
  private readonly lab = inject(LabStore);
  private readonly base = "/api/v1/lab";

  private bootStarted = false;
  private pulseTimer: ReturnType<typeof setInterval> | null = null;
  private lastTotalsFp = "";
  private bundleFetchedAt = 0;
  private bundleLoading = false;

  /** Decision board (Análisis de datos). */
  readonly decision = new DeferredResource<unknown>(
    () => ({
      start: (ok, fail) => {
        this.http.get<unknown>(`${this.base}/decision`).subscribe({
          next: (raw) => ok(deepCamel(raw)),
          error: fail,
        });
      },
    }),
    AGG_STALE_MS,
  );

  /** Lista de tablas exportables. */
  readonly exportTables = new DeferredResource<string[]>(
    () => ({
      start: (ok, fail) => {
        this.http.get<{ tables?: string[] }>(`${this.base}/export/tablas`).subscribe({
          next: (body) => ok(body.tables ?? []),
          error: fail,
        });
      },
    }),
    AGG_STALE_MS,
  );

  /** Research/BI: un DeferredResource por clave de filtros. */
  private readonly researchByKey = new Map<string, DeferredResource<unknown>>();

  readonly phase = signal<"idle" | "priority" | "background" | "ready">("idle");
  readonly lastPulseAt = signal(0);
  readonly pulseNote = signal("");
  /** Última clave research usada (para snapshot rápido en la vista). */
  readonly lastResearchKey = signal("");

  /** Resource BI para filtros dados (carga diferida por clave). */
  research(params?: Record<string, string | number>): DeferredResource<unknown> {
    const key = stableParams(params);
    let res = this.researchByKey.get(key);
    if (!res) {
      res = new DeferredResource<unknown>(
        () => ({
          start: (ok, fail) => {
            this.http
              .get<unknown>(`${this.base}/research/dashboard`, { params: params || {} })
              .subscribe({
                next: (raw) => {
                  this.lastResearchKey.set(key);
                  ok(deepCamel(raw));
                },
                error: fail,
              });
          },
        }),
        AGG_STALE_MS,
      );
      this.researchByKey.set(key, res);
    }
    return res;
  }

  /**
   * Entrar a una vista admin.
   * 1) Prioridad: payload de esa vista.
   * 2) Background paralelo: el resto queda listo al navegar.
   */
  enter(view: AdminViewId): void {
    if (!this.auth.hasAccess() && !this.auth.hasRefresh()) {
      return;
    }
    if (!this.bootStarted) {
      this.bootStarted = true;
      this.phase.set("priority");
      this.runPriority(view);
      queueMicrotask(() => this.runBackground(view));
      this.ensurePulse();
      return;
    }
    this.runPriority(view);
    queueMicrotask(() => this.runBackground(view));
  }

  /** Atajos Observable (misma semántica que `resource.watch()`). */
  decision$(force = false): Observable<unknown> {
    return this.decision.watch(force);
  }

  research$(params?: Record<string, string | number>, force = false): Observable<unknown> {
    return this.research(params).watch(force);
  }

  exportTables$(force = false): Observable<string[]> {
    return this.exportTables.watch(force);
  }

  /** Bundle completo (usuarios/trazas). Diferido y con TTL largo. */
  ensureBundle(force = false): void {
    if (!this.auth.hasAccess() && !this.auth.hasRefresh()) {
      return;
    }
    const stale = Date.now() - this.bundleFetchedAt > BUNDLE_STALE_MS;
    if (!force && this.bundleFetchedAt && !stale) {
      return;
    }
    if (this.bundleLoading) {
      return;
    }
    this.bundleLoading = true;
    this.http.get<unknown>(`${this.base}/bundle`).subscribe({
      next: (bundle) => {
        this.lab.applyBundle(bundle);
        this.bundleFetchedAt = Date.now();
        this.bundleLoading = false;
      },
      error: () => {
        this.lab.markOffline();
        this.bundleLoading = false;
      },
    });
  }

  /** Recarga fuerte (botón Recargar de una vista). */
  hardReload(view: AdminViewId): void {
    this.decision.invalidate();
    this.exportTables.invalidate();
    for (const res of this.researchByKey.values()) {
      res.invalidate();
    }
    this.bundleFetchedAt = 0;
    this.bundleLoading = false;
    this.bootStarted = true;
    this.phase.set("priority");
    this.runPriority(view, true);
    queueMicrotask(() => this.runBackground(view, true));
  }

  private runPriority(view: AdminViewId, force = false): void {
    this.fetchStats();
    this.lab.refreshMetrics();

    switch (view) {
      case "analisis":
        this.decision.prefetch(force);
        break;
      case "hipotesis":
        this.research().prefetch(force);
        break;
      case "exportacion":
        this.exportTables.prefetch(force);
        break;
      case "usuarios":
      case "trazas":
        this.ensureBundle(force);
        break;
      default:
        break;
    }
  }

  private runBackground(view: AdminViewId, force = false): void {
    this.phase.set("background");
    if (view !== "analisis") {
      this.decision.prefetch(force);
    }
    if (view !== "hipotesis") {
      this.research().prefetch(force);
    }
    if (view !== "exportacion") {
      this.exportTables.prefetch(force);
    }
    if (view !== "usuarios" && view !== "trazas") {
      this.ensureBundle(force);
    }
    this.lab.refreshAudit();
    this.lab.refreshBlockedIps();
    this.phase.set("ready");
  }

  private fetchStats(): void {
    this.http.get<unknown>(`${this.base}/stats`).subscribe({
      next: (payload) => {
        const raw = payload as { methods?: unknown; totals?: unknown };
        if (Array.isArray(raw.methods)) {
          this.lab.setRemoteMethods(deepCamel(raw.methods) as MethodStat[]);
        }
        if (raw.totals && typeof raw.totals === "object") {
          const totals = deepCamel(raw.totals) as LabTotals;
          this.lab.setRemoteTotals(totals);
          this.lastTotalsFp = totalsFingerprint(totals);
        }
        this.lab.markOnline();
      },
      error: () => undefined,
    });
  }

  private ensurePulse(): void {
    if (this.pulseTimer) {
      return;
    }
    this.pulseTimer = setInterval(() => this.pulse(), PULSE_MS);
  }

  /** Pulso corto: solo /stats. Si hay delta, revalida agregados (no el bundle). */
  private pulse(): void {
    if (!this.auth.hasAccess() && !this.auth.hasRefresh()) {
      return;
    }
    this.http.get<unknown>(`${this.base}/stats`).subscribe({
      next: (payload) => {
        const raw = payload as { methods?: unknown; totals?: unknown };
        let changed = false;
        if (raw.totals && typeof raw.totals === "object") {
          const totals = deepCamel(raw.totals) as LabTotals;
          const fp = totalsFingerprint(totals);
          changed = Boolean(this.lastTotalsFp) && fp !== this.lastTotalsFp;
          this.lastTotalsFp = fp;
          this.lab.setRemoteTotals(totals);
        }
        if (Array.isArray(raw.methods)) {
          this.lab.setRemoteMethods(deepCamel(raw.methods) as MethodStat[]);
        }
        this.lastPulseAt.set(Date.now());
        if (changed) {
          this.pulseNote.set("Hay datos nuevos → actualizando Análisis/BI en background");
          this.decision.invalidate();
          this.decision.prefetch(true);
          const key = this.lastResearchKey();
          const res = this.researchByKey.get(key) || this.research();
          res.invalidate();
          res.prefetch(true);
          this.lab.refreshMetrics();
        } else {
          this.pulseNote.set("Sin cambios en el corte");
        }
        this.lab.markOnline();
      },
      error: () => undefined,
    });
  }
}

function totalsFingerprint(t: LabTotals): string {
  return [
    t.nUsers,
    t.nRegistered,
    t.nComplete,
    t.nResponses,
    t.nSelections,
    t.nLikert,
    t.nCompare,
    t.tokensInTotal,
    t.tokensOutTotal,
  ].join("|");
}

function stableParams(params?: Record<string, string | number>): string {
  if (!params) {
    return "";
  }
  const keys = Object.keys(params).sort();
  return keys.map((k) => `${k}=${params[k]}`).join("&");
}

function errMessage(err: unknown): string {
  if (err && typeof err === "object" && "message" in err) {
    return String((err as { message?: unknown }).message || "error");
  }
  return String(err || "error");
}

/** @deprecated Usá AdminLabDataService. */
export { AdminLabDataService as AdminDataHub };
