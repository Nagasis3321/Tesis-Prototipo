import { Injectable } from "@angular/core";

const KEY = "prototipo.participant.remember";
/** Ventana de reingreso rápido en este navegador (30 días). */
const TTL_MS = 30 * 24 * 60 * 60 * 1000;

export interface RememberedParticipant {
  email: string;
  dni: string;
  at: string;
  firstName?: string;
  lastName?: string;
}

export interface RememberSaveOptions {
  firstName?: string;
  lastName?: string;
}

@Injectable({ providedIn: "root" })
export class ParticipantRememberService {
  /** Credenciales válidas si el último ingreso fue dentro del TTL. */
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
    return {
      email,
      dni,
      at: raw.at,
      firstName: (raw.firstName || "").trim() || undefined,
      lastName: (raw.lastName || "").trim() || undefined,
    };
  }

  /** Hay una pista local (aunque el TTL haya vencido se limpia en read). */
  hasHint(): boolean {
    return this.read() != null;
  }

  /** Guarda o renueva el sello de ingreso en este dispositivo. */
  save(email: string, dni: string, opts: RememberSaveOptions = {}): void {
    const cleanEmail = email.trim();
    const cleanDni = dni.trim();
    if (!cleanEmail || !cleanDni) {
      return;
    }
    const prev = this.load();
    const payload: RememberedParticipant = {
      email: cleanEmail,
      dni: cleanDni,
      at: new Date().toISOString(),
      firstName: (opts.firstName || prev?.firstName || "").trim() || undefined,
      lastName: (opts.lastName || prev?.lastName || "").trim() || undefined,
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
