import { Injectable, computed, inject } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { DeferredResource, LoadState } from "./deferred-resource";
import { deepCamel } from "./lab-map";
import { LabStore } from "./lab.store";
import { SessionMetrics } from "./lab.types";

const STALE_MS = 90_000;

/**
 * Carga diferida de métricas del cierre (público, sin admin).
 * Prefetch desde Resumen; Feedback solo observa y revalida si hace falta.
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

  /** Observa el recurso del participante actual; aplica al LabStore al llegar. */
  ensure(participantId?: string | null, force = false): void {
    const pid = (participantId || this.lab.current()?.id || "").trim();
    if (!pid) {
      return;
    }
    this.resourceFor(pid)
      .watch(force)
      .subscribe({
        next: (metrics) => this.lab.applySessionMetrics(metrics, pid),
        error: () => undefined,
      });
  }

  /** Estado de carga del participante actual. */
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
                next: (payload) => ok(deepCamel(payload) as SessionMetrics),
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
