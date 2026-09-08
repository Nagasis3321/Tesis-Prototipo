import { Injectable } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import {
  AnswerLabel,
  CatalogResponse,
  ChatRequest,
  ChatResponse,
  ChatTurnIn,
  CompareChoiceResponse,
  CompareResponse,
} from "./api.types";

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

  choose(
    conversationId: number | null,
    choice: AnswerLabel,
    participantId: string | null = null,
  ) {
    return this.http.post<CompareChoiceResponse>(`${this.base}/compare/choice`, {
      conversation_id: conversationId,
      choice,
      participant_id: participantId,
    });
  }

  rate(conversationId: number | null, rating: number) {
    return this.http.post(`${this.base}/chat/rating`, {
      conversation_id: conversationId,
      rating,
    });
  }
}
