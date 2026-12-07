import { Injectable, Injector, computed, inject, signal } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import { AdminAuthService } from "./admin-auth.service";
import { INITIAL_LAB } from "./data/lab-seed";
import { deepCamel } from "./lab-map";
import { ParticipantRememberService } from "./participant-remember.service";
import { ParticipantSessionStore } from "./participant-session.store";
import {
  AuditRow,
  BlockedIp,
  GoldQuery,
  LabState,
  LabTotals,
  LikertScores,
  MethodStat,
  OpsLogRow,
  OpsLogSummary,
  OpsSparkline,
  OpsTimeline,
  PageChip,
  Participant,
  ParticipantProfile,
  ProtocolConfig,
  SessionMetrics,
  TraceRow,
  UserStat,
} from "./lab.types";

const STATUS_LABEL: Record<Participant["status"], string> = {
  invited: "Invitado",
  in_progress: "En curso",
  complete: "Completo",
  excluded: "Excluido",
  deleted: "Eliminado",
};

@Injectable({ providedIn: "root" })
export class LabStore {
  private http = inject(HttpClient);
  private auth = inject(AdminAuthService);
  private remember = inject(ParticipantRememberService);
  private injector = inject(Injector);
  private readonly base = "/api/v1/lab";
  readonly state = signal<LabState>(structuredClone(INITIAL_LAB));
  readonly online = signal(false);

  readonly current = computed(() => {
    const s = this.state();
    return s.participants.find((p) => p.id === s.currentId);
  });

  readonly validTraces = computed(() => {
    const s = this.state();
    const excluded = new Set(
      s.participants.filter((p) => p.status === "excluded" || p.status === "deleted").map((p) => p.id),
    );
    return s.traces.filter((t) => !excluded.has(t.participantId));
  });

  readonly methodStats = computed((): MethodStat[] => {
    const traces = this.validTraces();
    const byMethod = new Map<string, TraceRow[]>();
    for (const row of traces) {
      const list = byMethod.get(row.methodId) ?? [];
      list.push(row);
      byMethod.set(row.methodId, list);
    }
    const compareWins = traces.filter((t) => t.compareWinnerId);
    const stats: MethodStat[] = [];
    for (const [methodId, rows] of byMethod) {
        const likert = rows.filter((r) => r.likert && typeof r.likert === "object");
        const compare = rows.filter((r) => r.evalKind === "compare" || r.compareChoice);
        const selections = compareWins.filter((t) => t.compareWinnerId === methodId).length;
        const selected = rows.filter((r) => r.compareWinnerId === methodId);
        const tokensIn = rows.map((r) => r.tokensIn).filter((n): n is number => n != null);
        const tokensOut = rows.map((r) => r.tokensOut).filter((n): n is number => n != null);
        stats.push({
          methodId: methodId || "unknown",
          nResponses: rows.length,
          nLikert: likert.length,
          nCompare: compare.length,
          nSelections: selections,
          likertMean: likert.length
            ? round(mean(likert.map((r) => Number(r.likert?.overall ?? 0))))
            : null,
          likertUtilidadMean: likert.length
            ? round(mean(likert.map((r) => Number(r.likert?.utilidad ?? 0))))
            : null,
          likertCompletitudMean: likert.length
            ? round(mean(likert.map((r) => Number(r.likert?.completitud ?? 0))))
            : null,
        winRate: compareWins.length ? round(selections / compareWins.length) : null,
        latencyMean: Math.round(mean(rows.map((r) => r.latencyMs))),
        tokensInTotal: sum(tokensIn),
        tokensOutTotal: sum(tokensOut),
        tokensInMean: tokensIn.length ? Math.round(mean(tokensIn)) : null,
        tokensOutMean: tokensOut.length ? Math.round(mean(tokensOut)) : null,
        reduceMsMean: meanOrNull(rows.map((r) => r.reduceMs)),
        tokensCutMean: meanOrNull(rows.map((r) => r.tokensCut)),
        tokensCutTotal: sum(rows.map((r) => r.tokensCut).filter((n): n is number => n != null)),
        tokensReceivedMean: meanOrNull(rows.map((r) => r.tokensReceived)),
        costClaudeUsdMean: meanOrNull(rows.map((r) => r.costClaudeUsd)),
        costClaudeUsdTotal: roundMoney(rows.map((r) => r.costClaudeUsd)),
        costFullUsdMean: meanOrNull(rows.map((r) => estimateFullUsd(r))),
        costFullUsdTotal: roundMoney(rows.map((r) => estimateFullUsd(r))),
        tokensReceivedSelectedTotal: sum(
          selected.map((r) => r.tokensReceived).filter((n): n is number => n != null),
        ),
        tokensReducedToSelectedTotal: sum(
          selected.map((r) => r.tokensReducedTo).filter((n): n is number => n != null),
        ),
        tokensCutSelectedTotal: sum(
          selected.map((r) => r.tokensCut).filter((n): n is number => n != null),
        ),
        costClaudeUsdSelectedTotal: roundMoney(selected.map((r) => r.costClaudeUsd)),
        costFullUsdSelectedTotal: roundMoney(selected.map((r) => estimateFullUsd(r))),
        latencySelectedMean: selected.length
          ? Math.round(mean(selected.map((r) => r.latencyMs)))
          : null,
      });
    }
    return stats.sort((a, b) => a.methodId.localeCompare(b.methodId));
  });

  readonly userStats = computed((): UserStat[] => {
    const s = this.state();
    return s.participants.map((p) => {
      const rows = s.traces.filter((t) => t.participantId === p.id);
      const tokensIn = rows.map((r) => r.tokensIn).filter((n): n is number => n != null);
      const tokensOut = rows.map((r) => r.tokensOut).filter((n): n is number => n != null);
      const last = rows.at(-1);
      return {
        id: p.id,
        code: p.code,
        status: p.status,
        firstName: p.firstName ?? "",
        lastName: p.lastName ?? "",
        email: p.email ?? "",
        dni: p.dni ?? "",
        role: p.profile?.role ?? "—",
        nResponses: rows.length,
        nSelections: rows.filter((r) => r.compareChoice).length,
        tokensInTotal: sum(tokensIn),
        tokensOutTotal: sum(tokensOut),
        lastAt: last?.at ?? p.consentAt,
      };
    });
  });

  readonly remoteMethods = signal<MethodStat[]>([]);
  readonly remoteTotals = signal<LabTotals | null>(null);
  readonly sessionMetrics = signal<SessionMetrics | null>(null);
  readonly auditRows = signal<AuditRow[]>([]);
  readonly blockedIps = signal<BlockedIp[]>([]);
  readonly remoteTechniques = signal<MethodStat[]>([]);
  readonly groupMethods = computed(() => {
    const pick = (rows: MethodStat[]) =>
      rows.filter((row) => typeof row.methodId === "string" && row.methodId.trim().length > 0);
    const remote = pick(this.remoteTechniques()).length
      ? pick(this.remoteTechniques())
      : pick(this.remoteMethods());
    if (remote.length) {
      return remote;
    }
    return pick(this.methodStats());
  });

  readonly totals = computed((): LabTotals => {
    const remote = this.remoteTotals();
    if (remote && typeof remote.nResponses === "number") {
      return remote;
    }
    const s = this.state();
    const traces = this.validTraces();
    const tokensIn = traces.map((r) => r.tokensIn).filter((n): n is number => n != null);
    const tokensOut = traces.map((r) => r.tokensOut).filter((n): n is number => n != null);
    const selected = traces.filter((t) => t.compareWinnerId);
    const nComplete = s.participants.filter((p) => p.status === "complete").length;
    const nTarget = s.protocol.nTarget || 0;
    const cut = selected.map((t) => t.tokensCut).filter((n): n is number => n != null);
    const received = selected
      .map((t) => t.tokensReceived)
      .filter((n): n is number => n != null);
    const reduced = selected
      .map((t) => t.tokensReducedTo)
      .filter((n): n is number => n != null);
    const cost = selected
      .map((t) => t.costClaudeUsd)
      .filter((n): n is number => n != null);
    const full = selected
      .map((t) => estimateFullUsd(t))
      .filter((n): n is number => n != null);
    return {
      nUsers: s.participants.length,
      nRegistered: s.participants.filter((p) => p.consentAt).length,
      nComplete,
      nResponses: traces.length,
      nSelections: traces.filter((t) => t.compareChoice).length,
      nLikert: traces.filter((t) => t.likert).length,
      nCompare: traces.filter((t) => t.compareChoice).length,
      nTarget,
      coveragePct: nTarget ? Math.round((1000 * nComplete) / nTarget) / 10 : null,
      tokensInTotal: sum(tokensIn),
      tokensOutTotal: sum(tokensOut),
      tokensReceivedSelectedTotal: sum(received),
      tokensReducedToSelectedTotal: sum(reduced),
      tokensCutSelectedTotal: sum(cut),
      costClaudeUsdSelectedTotal: cost.length ? roundMoney(cost) : null,
      costFullUsdSelectedTotal: full.length ? roundMoney(full) : null,
    };
  });

  /** @deprecated Preferí AdminLabDataService.enter(view): stats primero + prefetch paralelo. */
  refresh(): void {
    if (!this.auth.hasAccess() && !this.auth.hasRefresh()) {
      return;
    }
    this.http.get<unknown>(`${this.base}/stats`).subscribe({
      next: (payload) => {
        const raw = payload as { methods?: unknown; totals?: unknown };
        if (Array.isArray(raw.methods)) {
          this.setRemoteMethods(deepCamel(raw.methods) as MethodStat[]);
        }
        if (raw.totals && typeof raw.totals === "object") {
          this.setRemoteTotals(deepCamel(raw.totals) as LabTotals);
        }
        this.markOnline();
      },
      error: () => undefined,
    });
    this.http.get<unknown>(`${this.base}/bundle`).subscribe({
      next: (bundle) => this.applyBundle(bundle),
      error: () => this.markOffline(),
    });
    this.refreshMetrics();
    this.refreshAudit();
    this.refreshBlockedIps();
  }

  setRemoteMethods(methods: MethodStat[]): void {
    this.remoteMethods.set(methods);
    this.remoteTechniques.set(methods);
  }

  setRemoteTotals(totals: LabTotals): void {
    this.remoteTotals.set(totals);
  }

  markOnline(): void {
    this.online.set(true);
  }

  markOffline(): void {
    this.online.set(false);
  }

  /** Aplica un bundle ya bajado (AdminDataHub / refresh). */
  applyBundle(bundle: unknown): void {
    this.apply(bundle);
  }

  /**
   * Aplica un slice materializado `/admin/views/{id}` sin bajar el bundle completo.
   * Parchea solo las piezas que esa vista necesita en el signal local.
   */
  applyAdminView(viewId: string, payload: unknown): void {
    const raw = deepCamel(payload) as Record<string, unknown>;
    if (raw["totals"] && typeof raw["totals"] === "object") {
      this.setRemoteTotals(raw["totals"] as LabTotals);
    }
    const methods = raw["methods"] ?? raw["techniques"];
    if (Array.isArray(methods)) {
      this.setRemoteMethods(methods as MethodStat[]);
    }
    this.state.update((prev) => {
      let next = prev;
      if (viewId === "usuarios" || viewId === "panel") {
        const people = raw["participants"];
        const stats = raw["userStats"] ?? raw["users"];
        if (Array.isArray(people) && people.length) {
          next = {
            ...next,
            participants: people as Participant[],
          };
        } else if (Array.isArray(stats) && stats.length) {
          // Stats sin ficha completa: proyectar participantes mínimos.
          const projected = (stats as UserStat[]).map((u) => {
            const existing = prev.participants.find((p) => p.id === u.id);
            if (existing) {
              return existing;
            }
            const stub: Participant = {
              id: u.id,
              code: u.code,
              status: u.status,
              excludeReason: null,
              consentAt: u.lastAt ?? null,
              protocolVersion: null,
              firstName: u.firstName ?? "",
              lastName: u.lastName ?? "",
              email: u.email ?? "",
              dni: u.dni ?? "",
              profile: {
                ageRange: "",
                role: u.role || "—",
                scope: "",
                studyLink: "",
                tramiteExperience: "",
                chatbotExperience: "",
                device: "",
              },
              assigned: null,
              createdAt: u.lastAt ?? "",
            };
            return stub;
          });
          next = { ...next, participants: projected };
        }
      }
      if (viewId === "banco" && Array.isArray(raw["gold"])) {
        next = { ...next, gold: raw["gold"] as GoldQuery[] };
        const protocol = raw["protocol"];
        if (protocol && typeof protocol === "object") {
          next = {
            ...next,
            protocol: { ...next.protocol, ...(protocol as Partial<ProtocolConfig>) },
          };
        }
      }
      if (viewId === "trazas" && Array.isArray(raw["traces"])) {
        next = { ...next, traces: raw["traces"] as TraceRow[] };
      }
      if (viewId === "exportacion" && Array.isArray(raw["snapshots"])) {
        next = { ...next, snapshots: raw["snapshots"] as LabState["snapshots"] };
      }
      return next;
    });
    this.markOnline();
  }

  refreshMetrics(): void {
    if (!this.auth.hasAccess() && !this.auth.hasRefresh()) {
      return;
    }
    this.http.get<unknown>(`${this.base}/metrics`).subscribe({
      next: (payload) => {
        const raw = deepCamel(payload) as {
          totals?: LabTotals;
          techniques?: MethodStat[];
        };
        if (Array.isArray(raw.techniques)) {
          this.remoteTechniques.set(raw.techniques);
          this.remoteMethods.set(raw.techniques);
        }
        if (raw.totals) {
          this.remoteTotals.set(raw.totals);
        }
      },
    });
  }

  refreshAudit(): void {
    if (!this.auth.hasAccess() && !this.auth.hasRefresh()) {
      return;
    }
    this.http.get<unknown>(`${this.base}/data/audit`, { params: { limit: 500 } }).subscribe({
      next: (payload) => {
        const raw = payload as { audit?: unknown };
        this.auditRows.set(Array.isArray(raw.audit) ? (deepCamel(raw.audit) as AuditRow[]) : []);
      },
    });
  }

  refreshBlockedIps(): void {
    if (!this.auth.hasAccess() && !this.auth.hasRefresh()) {
      return;
    }
    this.http.get<unknown>(`${this.base}/security/ips`).subscribe({
      next: (payload) => {
        const raw = payload as { blocked?: unknown };
        this.blockedIps.set(
          Array.isArray(raw.blocked) ? (deepCamel(raw.blocked) as BlockedIp[]) : [],
        );
      },
    });
  }

  loadSessionMetrics(participantId?: string | null): void {
    const params: Record<string, string> = {};
    if (participantId) {
      params["participant_id"] = participantId;
    }
    this.http.get<unknown>(`${this.base}/session/metrics`, { params }).subscribe({
      next: (payload) => {
        this.applySessionMetrics(deepCamel(payload) as SessionMetrics, participantId);
      },
    });
  }

  /** Aplica un payload de /session/metrics (FeedbackDataService / refresh). */
  applySessionMetrics(metrics: SessionMetrics, participantId?: string | null): void {
    this.sessionMetrics.set(metrics);
    if (metrics?.general?.techniques?.length) {
      this.setRemoteMethods(metrics.general.techniques);
    }
    const totalsPayload = metrics?.general?.totals;
    if (totalsPayload && typeof totalsPayload.nResponses === "number") {
      this.setRemoteTotals(totalsPayload);
    }
    const pid = (participantId || metrics?.participantId || "").trim();
    const particular = metrics?.particular?.traces ?? [];
    if (pid && particular.length) {
      this.mergeParticipantTraces(pid, particular);
      this.syncParticipantSession(particular, pid);
    } else if (pid) {
      this.syncParticipantSession(undefined, pid);
    } else {
      this.syncParticipantSession();
    }
  }

  /** Recarga trazas del participante desde DB y reconstruye chat/resumen. */
  refreshParticipantSession(participantId?: string | null): Promise<void> {
    const pid = (participantId || this.current()?.id || "").trim();
    if (!pid) {
      this.syncParticipantSession();
      return Promise.resolve();
    }
    return new Promise((resolve) => {
      this.http
        .get<unknown>(`${this.base}/session/metrics`, { params: { participant_id: pid } })
        .subscribe({
          next: (payload) => {
            this.applySessionMetrics(deepCamel(payload) as SessionMetrics, pid);
            resolve();
          },
          error: () => {
            this.syncParticipantSession();
            resolve();
          },
        });
    });
  }

  blockIp(ip: string, reason: string): void {
    this.http.post<unknown>(`${this.base}/security/block`, { ip, reason }).subscribe({
      next: (payload) => {
        const raw = payload as { ips?: unknown };
        this.blockedIps.set(Array.isArray(raw.ips) ? (deepCamel(raw.ips) as BlockedIp[]) : []);
        this.refreshAudit();
      },
    });
  }

  unblockIp(ip: string): void {
    this.http.delete<unknown>(`${this.base}/security/block/${encodeURIComponent(ip)}`).subscribe({
      next: (payload) => {
        const raw = payload as { ips?: unknown };
        this.blockedIps.set(Array.isArray(raw.ips) ? (deepCamel(raw.ips) as BlockedIp[]) : []);
        this.refreshAudit();
      },
    });
  }

  resetLocal(): void {
    this.state.set(structuredClone(INITIAL_LAB));
    this.online.set(false);
  }

  protocolChips(): PageChip[] {
    const p = this.state().protocol;
    const cur = this.current();
    return [
      { label: "Protocolo", value: p.version },
      { label: "KB", value: p.kbFingerprint },
      { label: "Sesión", value: cur?.code ?? "—" },
    ];
  }

  tesistaChips(): PageChip[] {
    const p = this.state().protocol;
    const n = this.state().participants.filter((x) => x.status === "complete").length;
    return [
      { label: "Protocolo", value: p.version },
      { label: "Completos", value: `${n} / ${p.nTarget}` },
      { label: "Semilla", value: p.seed },
    ];
  }

  statusLabel(status: Participant["status"]): string {
    return STATUS_LABEL[status];
  }

  goldById(id: string): GoldQuery | undefined {
    return this.state().gold.find((g) => g.id === id);
  }

  acceptConsent(): Promise<void> {
    return this.postAsync("/consent", { participant_id: this.current()?.id });
  }

  identify(input: {
    email?: string;
    dni: string;
    firstName?: string;
    lastName?: string;
    create: boolean;
  }): Promise<{ found: boolean; created: boolean }> {
    return new Promise((resolve, reject) => {
      this.http
        .post<unknown>(`${this.base}/identify`, {
          email: input.email ?? "",
          dni: input.dni,
          first_name: input.firstName ?? "",
          last_name: input.lastName ?? "",
          create: input.create,
        })
        .subscribe({
          next: (bundle) => {
            this.apply(bundle);
            const raw = bundle as { found?: boolean; created?: boolean };
            const found = !!raw.found;
            const created = !!raw.created;
            if (found || created) {
              const person = this.current();
              this.remember.save(person?.email || input.email || "", input.dni || person?.dni || "", {
                firstName: input.firstName || person?.firstName,
                lastName: input.lastName || person?.lastName,
              });
              // Prefetch async de trazas (no bloquea login/registro).
              const pid = person?.id;
              if (pid) {
                void this.refreshParticipantSession(pid);
              }
            }
            resolve({ found, created });
          },
          error: (err: unknown) => reject(err),
        });
    });
  }

  saveProfile(profile: ParticipantProfile, identity: { firstName: string; lastName: string; dni: string }): Promise<void> {
    return this.postAsync("/profile", {
      participant_id: this.current()?.id,
      first_name: identity.firstName,
      last_name: identity.lastName,
      dni: identity.dni,
      age_range: profile.ageRange,
      role: profile.role,
      scope: profile.scope,
      study_link: profile.studyLink,
      tramite_experience: profile.tramiteExperience,
      chatbot_experience: profile.chatbotExperience,
      device: profile.device,
    });
  }

  assignBlock(): Promise<void> {
    return this.postAsync("/assign", { participant_id: this.current()?.id });
  }

  /** No llama `/assign` si identify (u otro paso) ya dejó goldQueryIds. */
  ensureAssigned(): Promise<void> {
    if (this.current()?.assigned?.goldQueryIds?.length) {
      return Promise.resolve();
    }
    return this.assignBlock();
  }

  setCurrent(id: string): void {
    this.post(`/participants/${id}/use`, {});
  }

  exclude(id: string, reason = ""): void {
    this.post(`/participants/${id}/exclude`, { reason });
  }

  include(id: string): void {
    this.post(`/participants/${id}/include`, {});
  }

  deleteParticipant(id: string): void {
    this.post(`/participants/${id}/delete`, {});
  }

  inviteParticipant(): void {
    this.post("/participants", {});
  }

  saveProtocol(patch: Partial<ProtocolConfig>): void {
    this.http
      .put<unknown>(`${this.base}/protocol`, {
        version: patch.version,
        n_target: patch.nTarget,
        quota_likert: patch.quotaLikert,
        quota_compare: patch.quotaCompare,
        gold_per_session: patch.goldPerSession,
        inclusion: patch.inclusion,
        exclusion: patch.exclusion,
        seed: patch.seed,
      })
      .subscribe({ next: (b) => this.apply(b) });
  }

  freezeProtocol(): void {
    this.post("/protocol/freeze", {});
  }

  addGold(query: Omit<GoldQuery, "id">): void {
    this.post("/gold", {
      category: query.category,
      difficulty: query.difficulty,
      prompt: query.prompt,
      expected_hint: query.expectedHint,
    });
  }

  saveLikert(
    scores: LikertScores,
    extra?: { query?: string; conversationId?: number | null },
  ): void {
    this.post("/likert", {
      utilidad: scores.utilidad,
      completitud: scores.completitud,
      overall: scores.overall,
      claridad: scores.claridad || scores.overall,
      confianza: scores.confianza || scores.overall,
      participant_id: this.current()?.id,
      query: extra?.query || "",
      conversation_id: extra?.conversationId ?? null,
    });
  }

  saveCompare(
    choice: string,
    winnerId: string,
    methodId: string,
    conversationId?: number | null,
  ): void {
    this.post("/compare", {
      choice,
      winner_id: winnerId,
      method_id: methodId,
      participant_id: this.current()?.id,
      conversation_id: conversationId ?? null,
    });
  }

  saveFeedback(input: { overall: number; failed: string; missing: string; comment: string }): void {
    this.post("/feedback", { ...input, participant_id: this.current()?.id });
  }

  freezeSnapshot(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.http.post<unknown>(`${this.base}/snapshots`, {}).subscribe({
        next: (bundle) => {
          this.apply(bundle);
          resolve();
        },
        error: (err: unknown) => reject(err),
      });
    });
  }

  researchP1() {
    return this.http.get<unknown>(`${this.base}/research/p1`);
  }

  researchP2() {
    return this.http.get<unknown>(`${this.base}/research/p2`);
  }

  researchP3() {
    return this.http.get<unknown>(`${this.base}/research/p3`);
  }

  researchInstances(params?: Record<string, string | number>) {
    return this.http.get<unknown>(`${this.base}/research/instances`, { params });
  }

  researchAudit(compareRunId: string) {
    return this.http.get<unknown>(`${this.base}/research/audit/${encodeURIComponent(compareRunId)}`);
  }

  researchAuditByConversation(conversationId: string) {
    return this.http.get<unknown>(`${this.base}/research/audit`, {
      params: { conversation_id: conversationId },
    });
  }

  researchDashboard(params?: Record<string, string | number>) {
    return this.http.get<unknown>(`${this.base}/research/dashboard`, { params });
  }

  decisionDashboard() {
    return this.http.get<unknown>(`${this.base}/decision`);
  }

  researchSideBySide(queryHash: string, techniques?: string) {
    const params: Record<string, string> = { query_hash: queryHash };
    if (techniques) {
      params["techniques"] = techniques;
    }
    return this.http.get<unknown>(`${this.base}/research/dashboard/side-by-side`, { params });
  }

  researchConsultations(params?: Record<string, string | number | boolean>) {
    return this.http.get<unknown>(`${this.base}/research/dashboard/consultations`, { params });
  }

  researchConsultation(consultationId: string) {
    return this.http.get<unknown>(
      `${this.base}/research/dashboard/consultations/${encodeURIComponent(consultationId)}`,
    );
  }

  researchInspect(scoreId: string) {
    return this.http.get<unknown>(
      `${this.base}/research/dashboard/inspect/${encodeURIComponent(scoreId)}`,
    );
  }

  downloadPipelineConfig(params?: Record<string, string | number>): void {
    this.http
      .get(`${this.base}/research/dashboard/config.json`, { params, responseType: "blob" })
      .subscribe({
        next: (blob) => {
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = "pipeline_config.json";
          a.click();
          URL.revokeObjectURL(url);
        },
      });
  }

  downloadExport(name: string, params?: Record<string, string | number>): void {
    this.http
      .get(`${this.base}/export/${name}`, { params, responseType: "blob" })
      .subscribe({
        next: (blob) => {
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = name.includes("/") ? name.slice(name.lastIndexOf("/") + 1) : name;
          a.click();
          URL.revokeObjectURL(url);
        },
      });
  }

  fetchOpsLogs(params: {
    hours?: number;
    service?: string;
    q?: string;
    level?: string;
    corr_id?: string;
    limit?: number;
    errors_only?: boolean | number | string;
  }) {
    return this.http.get<{
      rows?: OpsLogRow[];
      count?: number;
      summary?: OpsLogSummary;
      sparkline?: OpsSparkline;
      timeline?: OpsTimeline;
      detail?: { code?: string; message?: string };
    }>(`${this.base}/ops-logs`, { params: params as Record<string, string | number | boolean> });
  }

  fetchOpsTimeline(corrId: string, hours = 4) {
    return this.http.get<OpsTimeline>(`${this.base}/ops-logs/timeline`, {
      params: { corr_id: corrId, hours },
    });
  }

  fetchSalud() {
    return this.http.get<Record<string, unknown>>(`${this.base}/salud`);
  }

  fetchHostMetricsHistory(minutes = 60) {
    return this.http.get<{ rows?: Array<Record<string, unknown>>; count?: number }>(
      `${this.base}/host-metrics/history`,
      { params: { minutes } },
    );
  }

  listExportTables() {
    return this.http.get<{ tables?: string[] }>(`${this.base}/export/tablas`);
  }

  latexTable(): string {
    const stats = this.methodStats();
    const p = this.state().protocol;
    const rows = stats
      .map((m) => {
        const likert = m.likertMean == null ? "—" : m.likertMean.toFixed(2);
        const win = m.winRate == null ? "—" : `${Math.round(m.winRate * 100)}\\%`;
        return `${m.methodId.replaceAll("_", "\\_")} & ${m.nResponses} & ${m.nSelections} & ${likert} & ${win} & ${m.tokensInTotal} & ${m.tokensOutTotal} & ${m.latencyMean} \\\\`;
      })
      .join("\n");
    return [
      "\\begin{table}[ht]",
      "\\centering",
      "\\caption{Respuestas, selecciones y tokens por técnica (casos válidos).}",
      "\\label{tab:tecnicas}",
      "\\begin{tabular}{lrrrrrrr}",
      "\\hline",
      "Técnica & Respuestas & Selecciones & Likert & Win-rate & Tok. in & Tok. out & Latencia (ms) \\\\",
      "\\hline",
      rows,
      "\\hline",
      "\\end{tabular}",
      `{\\small Protocolo ${p.version}; KB ${p.kbFingerprint}; semilla ${p.seed}.}`,
      "\\end{table}",
    ].join("\n");
  }

  private post(path: string, body: object): void {
    void this.postAsync(path, body);
  }

  private postAsync(path: string, body: object): Promise<void> {
    return new Promise((resolve, reject) => {
      this.http.post<unknown>(`${this.base}${path}`, body).subscribe({
        next: (bundle) => {
          this.apply(bundle);
          resolve();
        },
        error: (err: unknown) => reject(err),
      });
    });
  }

  private apply(bundle: unknown): void {
    const raw = bundle as { state?: unknown; methods?: unknown; totals?: unknown };
    if (Array.isArray(raw.methods)) {
      const methods = deepCamel(raw.methods) as MethodStat[];
      this.remoteMethods.set(methods);
      // Siempre pisar: /metrics puede llegar antes con filas snake_case o vacías.
      this.remoteTechniques.set(methods);
    }
    if (raw.totals && typeof raw.totals === "object") {
      this.remoteTotals.set(deepCamel(raw.totals) as LabTotals);
    }
    const mapped = deepCamel(raw.state ?? bundle) as LabState;
    if (!mapped.protocol) {
      return;
    }
    const prev = this.state();
    const participants = (mapped.participants ?? []).map((row) => ({
      ...row,
      firstName: row.firstName ?? "",
      lastName: row.lastName ?? "",
      email: row.email ?? "",
      dni: row.dni ?? "",
      profile: row.profile
        ? {
            ...row.profile,
            scope: row.profile.scope ?? "",
            studyLink: row.profile.studyLink ?? "",
          }
        : null,
    }));
    const snapshots = (mapped.snapshots ?? []).map((row) => {
      const snap = row as unknown as Record<string, unknown>;
      return {
        ...row,
        id: String(snap.id || snap.snapshotId || ""),
      };
    });
    // Lean: el chat/ficha no usan data_ledger ni blobs admin; no los meter en el signal.
    const lean: LabState = {
      protocol: {
        ...mapped.protocol,
        goldPerSession: mapped.protocol.goldPerSession || 10,
      },
      gold: mapped.gold?.length ? mapped.gold : prev.gold,
      participants,
      traces: mapped.traces ?? [],
      feedback: mapped.feedback ?? [],
      snapshots,
      currentId: mapped.currentId ?? "",
      lastTurn: mapped.lastTurn ?? null,
    };
    this.state.set(lean);
    this.online.set(true);
    this.syncParticipantSession(lean.traces);
  }

  private mergeParticipantTraces(participantId: string, traces: TraceRow[]): void {
    this.state.update((prev) => ({
      ...prev,
      traces: [
        ...prev.traces.filter((row) => row.participantId !== participantId),
        ...traces,
      ],
    }));
  }

  private syncParticipantSession(traces?: TraceRow[], participantId?: string | null): void {
    try {
      const session = this.injector.get(ParticipantSessionStore);
      session.syncFromTraces(traces, participantId);
    } catch {
      /* store aún no disponible */
    }
  }
}

function sum(xs: number[]): number {
  return xs.reduce((a, b) => a + b, 0);
}

function mean(xs: number[]): number {
  if (!xs.length) {
    return 0;
  }
  return xs.reduce((a, b) => a + b, 0) / xs.length;
}

function meanOrNull(xs: Array<number | null | undefined>): number | null {
  const nums = xs.filter((n): n is number => n != null);
  if (!nums.length) {
    return null;
  }
  return round(mean(nums));
}

function round(n: number): number {
  return Math.round(n * 100) / 100;
}

function roundMoney(xs: Array<number | null | undefined>): number | null {
  const nums = xs.filter((n): n is number => n != null && !Number.isNaN(n));
  if (!nums.length) {
    return null;
  }
  return Math.round(sum(nums) * 1_000_000) / 1_000_000;
}

function estimateFullUsd(row: TraceRow): number | null {
  const received = row.tokensReceived ?? row.tokensIn;
  if (received == null || Number.isNaN(received)) {
    return row.costClaudeUsd ?? null;
  }
  const completion = row.tokensOut == null || Number.isNaN(row.tokensOut) ? 180 : row.tokensOut;
  return (Number(received) * 3) / 1_000_000 + (completion * 15) / 1_000_000;
}
