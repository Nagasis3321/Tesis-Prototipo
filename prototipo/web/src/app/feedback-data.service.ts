import { Injectable, computed, inject } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { DeferredResource, LoadState } from "./deferred-resource";
import { deepCamel } from "./lab-map";
import { LabStore } from "./lab.store";
import { SessionMetrics } from "./lab.types";

const STALE_MS = 90_000;

/**
 * Carga diferida de métricas del cierre (público, sin admin).
 * Prefetch desde Resumen; Feedback observa y aplica al LabStore en el callback HTTP (zona Angular).
 */
@Injectable({ providedIn: "root" })
export class FeedbackDataService {
  private readonly http = inject(HttpClient);
  private readonly lab = inject(LabStore);
  private readonly base = "/api/v1/lab";
  private readonly byParticipant = new Map<string, DeferredResource<SessionMetrics>>();

  readonly phase = computed(() => this.active()?.state() ?? ("idle" as LoadState));

  /** Arranca en background (p. ej. mientras el usuario mira Resumen). */
  prefetch(participantId?: string | null, force = false): void {
    const pid = (participantId || this.lab.current()?.id || "").trim();
    if (!pid) {
      return;
    }
    this.resourceFor(pid).prefetch(force);
  }

  /** Carga (o reusa cache) y aplica al LabStore dentro del callback HTTP. */
  ensure(participantId?: string | null, force = false): void {
    const pid = (participantId || this.lab.current()?.id || "").trim();
    if (!pid) {
      return;
    }
    const res = this.resourceFor(pid);
    if (!force && res.isFresh()) {
      const cached = res.snapshot();
      if (cached) {
        this.lab.applySessionMetrics(cached, pid);
      }
      return;
    }
    void res.watch(force).then((metrics) => {
      this.lab.applySessionMetrics(metrics, pid);
    }).catch(() => undefined);
  }

  loadState(participantId?: string | null): LoadState {
    const pid = (participantId || this.lab.current()?.id || "").trim();
    if (!pid) {
      return "idle";
    }
    return this.resourceFor(pid).state();
  }

  private active(): DeferredResource<SessionMetrics> | null {
    const pid = (this.lab.current()?.id || "").trim();
    return pid ? this.resourceFor(pid) : null;
  }

  private resourceFor(pid: string): DeferredResource<SessionMetrics> {
    let res = this.byParticipant.get(pid);
    if (!res) {
      res = new DeferredResource<SessionMetrics>(
        () => ({
          start: (ok, fail) => {
            this.http
              .get<unknown>(`${this.base}/session/metrics`, {
                params: { participant_id: pid },
              })
              .subscribe({
                next: (payload) => {
                  const metrics = deepCamel(payload) as SessionMetrics;
                  // Aplicar ya en el next de HttpClient (zona Angular).
                  this.lab.applySessionMetrics(metrics, pid);
                  ok(metrics);
                },
                error: fail,
              });
          },
        }),
        STALE_MS,
      );
      this.byParticipant.set(pid, res);
    }
    return res;
  }
}
