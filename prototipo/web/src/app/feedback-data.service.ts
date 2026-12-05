import { Injectable, computed, inject } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { DeferredResource, LoadState } from "./deferred-resource";
import { deepCamel } from "./lab-map";
import { LabStore } from "./lab.store";
import { ParticipantSessionStore } from "./participant-session.store";
import { SessionMetrics } from "./lab.types";

const STALE_MS = 90_000;
const GLOBAL_KEY = "__global__";

/**
 * Carga diferida de métricas del cierre (público, sin admin).
 * Prefetch desde Resumen; Feedback observa y aplica al LabStore en el callback HTTP (zona Angular).
 * Resuelve el participante desde LabStore o sessionStorage (hard-refresh).
 */
@Injectable({ providedIn: "root" })
export class FeedbackDataService {
  private readonly http = inject(HttpClient);
  private readonly lab = inject(LabStore);
  private readonly session = inject(ParticipantSessionStore);
  private readonly base = "/api/v1/lab";
  private readonly byParticipant = new Map<string, DeferredResource<SessionMetrics>>();

  readonly phase = computed(() => this.active()?.state() ?? ("idle" as LoadState));

  /** Arranca en background (p. ej. mientras el usuario mira Resumen). */
  prefetch(participantId?: string | null, force = false): void {
    this.resourceFor(this.resolvePid(participantId)).prefetch(force);
  }

  /** Carga (o reusa cache) y aplica al LabStore dentro del callback HTTP. */
  ensure(participantId?: string | null, force = false): void {
    const pid = this.resolvePid(participantId);
    const res = this.resourceFor(pid);
    if (!force && res.isFresh()) {
      const cached = res.snapshot();
      if (cached) {
        this.lab.applySessionMetrics(cached, pid || cached.participantId || null);
      }
      return;
    }
    void res
      .watch(force)
      .then((metrics) => {
        this.lab.applySessionMetrics(metrics, pid || metrics.participantId || null);
      })
      .catch(() => undefined);
  }

  loadState(participantId?: string | null): LoadState {
    return this.resourceFor(this.resolvePid(participantId)).state();
  }

  private resolvePid(explicit?: string | null): string {
    const fromArg = (explicit || "").trim();
    if (fromArg) {
      return fromArg;
    }
    const fromLab = (this.lab.current()?.id || "").trim();
    if (fromLab) {
      return fromLab;
    }
    return this.session.participantId();
  }

  private active(): DeferredResource<SessionMetrics> | null {
    return this.resourceFor(this.resolvePid());
  }

  private resourceFor(pid: string): DeferredResource<SessionMetrics> {
    const key = pid || GLOBAL_KEY;
    let res = this.byParticipant.get(key);
    if (!res) {
      res = new DeferredResource<SessionMetrics>(
        () => ({
          start: (ok, fail) => {
            const params = pid ? { participant_id: pid } : undefined;
            this.http.get<unknown>(`${this.base}/session/metrics`, { params }).subscribe({
              next: (payload) => {
                const metrics = deepCamel(payload) as SessionMetrics;
                // Aplicar ya en el next de HttpClient (zona Angular).
                this.lab.applySessionMetrics(metrics, pid || metrics.participantId || null);
                ok(metrics);
              },
              error: fail,
            });
          },
        }),
        STALE_MS,
      );
      this.byParticipant.set(key, res);
    }
    return res;
  }
}
