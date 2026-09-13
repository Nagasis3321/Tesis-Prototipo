import { Injectable } from "@angular/core";

const KEY = "prototipo.participant.remember";
const TTL_MS = 7 * 24 * 60 * 60 * 1000;

export interface RememberedParticipant {
  email: string;
  dni: string;
  at: string;
}

@Injectable({ providedIn: "root" })
export class ParticipantRememberService {
  /** Credenciales válidas si el último ingreso fue hace ≤ 7 días. */
  read(): RememberedParticipant | null {
    const raw = this.load();
    if (!raw) {
      return null;
    }
    const at = Date.parse(raw.at);
    if (!Number.isFinite(at) || Date.now() - at > TTL_MS) {
      this.clear();
      return null;
    }
    const email = (raw.email || "").trim();
    const dni = (raw.dni || "").trim();
    if (!email || !dni) {
      this.clear();
      return null;
    }
    return { email, dni, at: raw.at };
  }

  /** Guarda o renueva el sello de ingreso (ventana de 7 días desde ahora). */
  save(email: string, dni: string): void {
    const cleanEmail = email.trim();
    const cleanDni = dni.trim();
    if (!cleanEmail || !cleanDni) {
      return;
    }
    const payload: RememberedParticipant = {
      email: cleanEmail,
      dni: cleanDni,
      at: new Date().toISOString(),
    };
    try {
      localStorage.setItem(KEY, JSON.stringify(payload));
    } catch {
      /* ignore quota / private mode */
    }
  }

  clear(): void {
    try {
      localStorage.removeItem(KEY);
    } catch {
      /* ignore */
    }
  }

  private load(): RememberedParticipant | null {
    try {
      const raw = localStorage.getItem(KEY);
      if (!raw) {
        return null;
      }
      return JSON.parse(raw) as RememberedParticipant;
    } catch {
      return null;
    }
  }
}
