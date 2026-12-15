import { Injectable, inject } from "@angular/core";
import { formatApiError, formatErrorForUi, clientError } from "./error-report";
import { dniError, filterDni } from "./ficha-validators";
import { LabStore } from "./lab.store";
import { Participant } from "./lab.types";
import { ParticipantRememberService } from "./participant-remember.service";

export interface RememberedMatchResult {
  found: boolean;
  label: string;
  canEnterChat: boolean;
}

export interface DniLoginResult {
  ok: boolean;
  canEnterChat: boolean;
  error: string;
}

/** Lógica compartida de detección de registro previo e ingreso por DNI. */
@Injectable({ providedIn: "root" })
export class ParticipantEntryService {
  private lab = inject(LabStore);
  private remember = inject(ParticipantRememberService);

  canEnterChat(person: Participant | undefined = this.lab.current()): boolean {
    return !!person?.profile && !this.remember.peekPendingConsent();
  }

  formatParticipantLabel(person?: Participant | null, fallbackEmail = ""): string {
    const name = [person?.firstName, person?.lastName].filter(Boolean).join(" ").trim();
    if (name) {
      return name;
    }
    return person?.email || fallbackEmail || "";
  }

  async detectRemembered(): Promise<RememberedMatchResult> {
    const saved = this.remember.read();
    if (!saved) {
      return { found: false, label: "", canEnterChat: false };
    }
    try {
      const result = await this.lab.identify({
        email: saved.email,
        dni: saved.dni,
        firstName: saved.firstName,
        lastName: saved.lastName,
        create: false,
      });
      if (!result.found) {
        return { found: false, label: "", canEnterChat: false };
      }
      const person = this.lab.current();
      const display = this.formatParticipantLabel(person, saved.email) ||
        [saved.firstName, saved.lastName].filter(Boolean).join(" ").trim() ||
        saved.email;
      return {
        found: true,
        label: display,
        canEnterChat: this.canEnterChat(person),
      };
    } catch {
      return { found: false, label: "", canEnterChat: false };
    }
  }

  async loginWithDni(rawDni: string): Promise<DniLoginResult> {
    const dni = filterDni(rawDni);
    const validationErr = dniError(dni);
    if (validationErr) {
      return { ok: false, canEnterChat: false, error: validationErr };
    }
    try {
      const result = await this.lab.identify({ dni, create: false });
      if (!result.found) {
        return {
          ok: false,
          canEnterChat: false,
          error: formatErrorForUi(clientError("LAB_IDENTIFY_NOT_FOUND")),
        };
      }
      return {
        ok: true,
        canEnterChat: this.canEnterChat(this.lab.current()),
        error: "",
      };
    } catch (err: unknown) {
      return {
        ok: false,
        canEnterChat: false,
        error: formatApiError(err),
      };
    }
  }
}
