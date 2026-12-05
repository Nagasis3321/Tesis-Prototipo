import { Injectable } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import {
  AnswerLabel,
  CatalogResponse,
  ChatRequest,
  ChatResponse,
  ChatTurnIn,
  CompareAnswer,
  CompareChoiceResponse,
  CompareRagasResponse,
  CompareResponse,
  CompareStreamEvent,
} from "./api.types";
import { PromptsCatalog } from "./prompt-catalog";

@Injectable({ providedIn: "root" })
export class ChatService {
  /** Prefijo nginx: /api → backend. El servicio no conoce fases internas. */
  private readonly base = "/api/v1";

  constructor(private http: HttpClient) {}

  health() {
    return this.http.get<{ ok: boolean }>(`${this.base}/health`);
  }

  catalog() {
    return this.http.get<CatalogResponse>(`${this.base}/catalog`);
  }

  prompts() {
    return this.http.get<PromptsCatalog>(`${this.base}/prompts`);
  }

  chat(
    message: string,
    history: ChatTurnIn[],
    conversationId: number | null,
    methodId: string,
    participantId: string | null = null,
  ) {
    const body: ChatRequest = {
      message,
      history,
      conversation_id: conversationId,
      user_id: 1,
      generate: false,
      method_id: methodId,
      participant_id: participantId,
    };
    return this.http.post<ChatResponse>(`${this.base}/chat`, body);
  }

  compare(
    message: string,
    techniques: string[],
    history: ChatTurnIn[],
    conversationId: number | null,
    participantId: string | null = null,
  ) {
    return this.http.post<CompareResponse>(`${this.base}/compare`, {
      message,
      techniques,
      history,
      conversation_id: conversationId,
      user_id: 1,
      participant_id: participantId,
    });
  }

  /**
   * Comparación ciega por SSE (1..3 técnicas). Llama `onEvent` por cada
   * delta A/B/C; el JSON sync `/compare` queda para scripts/tests.
   */
  async compareStream(
    message: string,
    techniques: string[],
    history: ChatTurnIn[],
    conversationId: number | null,
    participantId: string | null = null,
    onEvent?: (ev: CompareStreamEvent) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    const t0 = typeof performance !== "undefined" ? performance.now() : Date.now();
    let clientRttMs: number | null = null;
    const body = {
      message,
      techniques: techniques.slice(0, 3),
      history,
      conversation_id: conversationId,
      user_id: 1,
      participant_id: participantId,
    };
    const res = await fetch(`${this.base}/compare/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
      },
      body: JSON.stringify(body),
      signal,
    });
    if (!res.ok || !res.body) {
      let errBody: unknown = null;
      let detail = `HTTP ${res.status}`;
      try {
        errBody = await res.json();
        const nested =
          errBody &&
          typeof errBody === "object" &&
          (errBody as { detail?: unknown }).detail;
        if (nested && typeof nested === "object" && nested !== null) {
          const msg = (nested as { message?: unknown }).message;
          if (typeof msg === "string" && msg.trim()) {
            detail = msg;
          }
        } else if (errBody && typeof errBody === "object") {
          const raw = errBody as {
            message?: unknown;
            detail?: unknown;
            error?: unknown;
          };
          detail = String(raw.message || raw.detail || raw.error || detail);
        }
      } catch {
        /* ignore */
      }
      // Misma forma que HttpErrorResponse para parseApiError / COMPARE_BUSY.
      throw { status: res.status, error: errBody, message: String(detail) };
    }
    // TTFB del stream ≈ RTT + setup del servidor hasta el primer byte.
    clientRttMs = Math.max(
      0,
      Math.round(
        (typeof performance !== "undefined" ? performance.now() : Date.now()) - t0,
      ),
    );
    this.lastClientRttMs = clientRttMs;
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      buf += dec.decode(value, { stream: true });
      let sep = buf.indexOf("\n\n");
      while (sep >= 0) {
        const raw = buf.slice(0, sep);
        buf = buf.slice(sep + 2);
        const parsed = this.parseSseBlock(raw);
        if (parsed) {
          onEvent?.(parsed);
        }
        sep = buf.indexOf("\n\n");
      }
    }
    if (buf.trim()) {
      const parsed = this.parseSseBlock(buf);
      if (parsed) {
        onEvent?.(parsed);
      }
    }
  }

  /** Último TTFB de compare/stream (ms), para pegarlo en /choice. */
  lastClientRttMs: number | null = null;

  private parseSseBlock(raw: string): CompareStreamEvent | null {
    let event = "message";
    let data = "";
    for (const line of raw.split(/\r?\n/)) {
      if (line.startsWith("event:")) {
        event = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        data += (data ? "\n" : "") + line.slice(5).trimStart();
      }
    }
    if (!data) {
      return null;
    }
    try {
      const payload = JSON.parse(data) as Record<string, unknown>;
      return { event, data: payload } as CompareStreamEvent;
    } catch {
      return null;
    }
  }

  choose(
    conversationId: number | null,
    choice: AnswerLabel,
    participantId: string | null = null,
    opts?: { dwellMs?: number | null; clientRttMs?: number | null; abandoned?: boolean },
  ) {
    return this.http.post<CompareChoiceResponse>(`${this.base}/compare/choice`, {
      conversation_id: conversationId,
      choice,
      participant_id: participantId,
      dwell_ms: opts?.dwellMs ?? null,
      client_rtt_ms: opts?.clientRttMs ?? this.lastClientRttMs,
      abandoned: opts?.abandoned ?? null,
    });
  }

  /** Reabre A/B/C ya calculados (pending_blind) sin nuevo compare. */
  pendingCompare(conversationId: number | null, participantId: string | null = null) {
    const params: Record<string, string> = {};
    if (conversationId != null) {
      params["conversation_id"] = String(conversationId);
    }
    if (participantId) {
      params["participant_id"] = participantId;
    }
    return this.http.get<{
      conversation_id: number | null;
      question: string;
      answers: CompareAnswer[];
      participant_id?: string | null;
    }>(`${this.base}/compare/pending`, { params });
  }

  compareRagas(conversationId: number | null) {
    const params: Record<string, string> = {};
    if (conversationId != null) {
      params["conversation_id"] = String(conversationId);
    }
    return this.http.get<CompareRagasResponse>(`${this.base}/compare/ragas`, { params });
  }

  /** Fuerza el cálculo síncrono de RAGAS para una conversación (paso 4). */
  forceCompareRagas(conversationId: number | null) {
    return this.http.post<CompareRagasResponse>(`${this.base}/compare/ragas`, {
      conversation_id: conversationId,
      force: true,
    });
  }

  rate(conversationId: number | null, rating: number) {
    return this.http.post(`${this.base}/chat/rating`, {
      conversation_id: conversationId,
      rating,
    });
  }
}
