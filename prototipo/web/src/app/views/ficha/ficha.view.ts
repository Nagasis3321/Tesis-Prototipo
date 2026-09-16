import { Component, inject } from "@angular/core";
import { Router } from "@angular/router";
import { FormsModule } from "@angular/forms";
import { LabStore } from "../../lab.store";
import { ParticipantProfile } from "../../lab.types";
import { ParticipantSessionStore } from "../../participant-session.store";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { UiStateService } from "../../ui-state.service";
import { clientError, formatApiError, formatErrorForUi } from "../../error-report";

const SCOPE_LEGACY: Record<string, string> = {
  Posadas: "Vivo o trabajo en Posadas",
  "Interior de Misiones": "Vivo o trabajo en el interior de Misiones",
  "Otra provincia o país": "Vivo o trabajo en otra provincia o en el exterior",
};

const LINK_LEGACY: Record<string, string> = {
  Independiente: "No tengo vínculo con los autores ni con la universidad (independiente)",
  "Estudiante de la misma universidad": "Soy estudiante de la misma universidad",
  "Conocido de los autores": "Conozco personalmente a los autores del estudio",
  "Colaboró en ElMisio": "Colaboré en el desarrollo de ElMisio",
};

const ROLE_LEGACY: Record<string, string> = {
  Estudiante: "Estudio (estudiante)",
  "Empleado público": "Trabajo en el sector público",
  Docente: "Soy docente",
  "Trabajador privado": "Trabajo en el sector privado",
  Particular: "Particular / independiente / otra situación",
};

const TRAMITE_LEGACY: Record<string, string> = {
  Baja: "Ninguno en el último año",
  Media: "Varios trámites",
  Alta: "Los hago con frecuencia por trabajo o estudio",
  Ninguno: "Ninguno en el último año",
  "1 o 2": "Uno o dos trámites",
  Varios: "Varios trámites",
  "Los hago por trabajo o estudio": "Los hago con frecuencia por trabajo o estudio",
};

const CHATBOT_LEGACY: Record<string, string> = {
  Baja: "Nunca los usé",
  Media: "Los usé alguna vez",
  Alta: "Los uso seguido",
  Nunca: "Nunca los usé",
  "Alguna vez": "Los usé alguna vez",
  "Los uso seguido": "Los uso seguido",
};

const DEVICE_LEGACY: Record<string, string> = {
  Notebook: "Notebook o computadora",
};

@Component({
  selector: "app-ficha-view",
  standalone: true,
  imports: [FormsModule, ParticipantProgressComponent],
  templateUrl: "./ficha.view.html",
  styleUrl: "./ficha.view.css",
})
export class FichaViewComponent {
  private router = inject(Router);
  private session = inject(ParticipantSessionStore);
  protected readonly lab = inject(LabStore);
  protected readonly chromeCollapsed = inject(UiStateService).participantChromeCollapsed;
  identity = { firstName: "", lastName: "", dni: "" };
  profile: ParticipantProfile = this.blank();
  busy = false;
  error = "";

  constructor() {
    const cur = this.lab.current();
    this.identity = {
      firstName: cur?.firstName ?? "",
      lastName: cur?.lastName ?? "",
      dni: cur?.dni ?? "",
    };
    const existing = cur?.profile;
    if (existing) {
      this.profile = {
        ...this.blank(),
        ...existing,
        scope: SCOPE_LEGACY[existing.scope] ?? existing.scope ?? "",
        studyLink: LINK_LEGACY[existing.studyLink] ?? existing.studyLink ?? "",
        role: ROLE_LEGACY[existing.role] ?? existing.role ?? "",
        tramiteExperience: TRAMITE_LEGACY[existing.tramiteExperience] ?? existing.tramiteExperience,
        chatbotExperience: CHATBOT_LEGACY[existing.chatbotExperience] ?? existing.chatbotExperience,
        device: DEVICE_LEGACY[existing.device] ?? existing.device ?? "",
      };
    }
  }

  canSave(): boolean {
    return (
      !!this.identity.firstName.trim() &&
      !!this.identity.dni.trim() &&
      !!this.profile.ageRange &&
      !!this.profile.role &&
      !!this.profile.scope &&
      !!this.profile.studyLink &&
      !!this.profile.tramiteExperience &&
      !!this.profile.chatbotExperience &&
      !!this.profile.device
    );
  }

  async saveAndGo(): Promise<void> {
    this.error = "";
    if (!this.canSave() || this.busy) {
      if (!this.canSave()) {
        this.error = formatErrorForUi(clientError("LAB_PROFILE_INCOMPLETE_UI"));
      }
      return;
    }
    this.busy = true;
    try {
      await this.lab.saveProfile(this.profile, {
        firstName: this.identity.firstName.trim(),
        lastName: this.identity.lastName.trim(),
        dni: this.identity.dni.trim(),
      });
      if (!this.lab.current()?.assigned?.goldQueryIds?.length) {
        await this.lab.assignBlock();
      }
      this.session.resetSession();
      await this.router.navigateByUrl("/participante/chat");
    } catch (err: unknown) {
      this.error = formatApiError(err) || formatErrorForUi(clientError("LAB_PROFILE_SAVE_FAILED"));
    } finally {
      this.busy = false;
    }
  }

  private blank(): ParticipantProfile {
    return {
      ageRange: "",
      role: "",
      scope: "",
      studyLink: "",
      tramiteExperience: "",
      chatbotExperience: "",
      device: "",
    };
  }
}
