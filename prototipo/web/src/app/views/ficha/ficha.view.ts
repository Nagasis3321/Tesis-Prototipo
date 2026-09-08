import { Component, inject } from "@angular/core";
import { Router } from "@angular/router";
import { FormsModule } from "@angular/forms";
import { LabStore } from "../../lab.store";
import { ParticipantProfile } from "../../lab.types";
import { ParticipantSessionStore } from "../../participant-session.store";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";

const TRAMITE_LEGACY: Record<string, string> = {
  Baja: "Ninguno",
  Media: "Varios",
  Alta: "Los hago por trabajo o estudio",
};

const CHATBOT_LEGACY: Record<string, string> = {
  Baja: "Nunca",
  Media: "Alguna vez",
  Alta: "Los uso seguido",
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
  identity = { firstName: "", lastName: "", dni: "" };
  profile: ParticipantProfile = this.blank();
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
        scope: existing.scope ?? "",
        studyLink: existing.studyLink ?? "",
        tramiteExperience: TRAMITE_LEGACY[existing.tramiteExperience] ?? existing.tramiteExperience,
        chatbotExperience: CHATBOT_LEGACY[existing.chatbotExperience] ?? existing.chatbotExperience,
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

  saveAndGo(): void {
    this.error = "";
    if (!this.canSave()) {
      this.error = "Completá nombre, DNI y todos los datos de muestra.";
      return;
    }
    this.lab.saveProfile(this.profile, {
      firstName: this.identity.firstName.trim(),
      lastName: this.identity.lastName.trim(),
      dni: this.identity.dni.trim(),
    });
    if (!this.lab.current()?.assigned) {
      this.lab.assignBlock();
    }
    this.session.resetSession();
    this.router.navigateByUrl("/participante/chat");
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
