import { Component, OnInit, inject } from "@angular/core";
import { ActivatedRoute, Router } from "@angular/router";
import { FormsModule } from "@angular/forms";
import { LabStore } from "../../lab.store";
import { ParticipantProfile } from "../../lab.types";
import { GuidedTourService } from "../../guided-tour/guided-tour.service";
import { ParticipantEntryService } from "../../participant-entry.service";
import { ParticipantRememberService } from "../../participant-remember.service";
import { ParticipantSessionStore } from "../../participant-session.store";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { UiStateService } from "../../ui-state.service";
import { clientError, formatApiError, formatErrorForUi } from "../../error-report";
import {
  FICHA_SELECTS,
  dniError,
  emailError,
  filterDni,
  filterEmail,
  filterPersonName,
  formatDniDisplay,
  personNameError,
  selectError,
} from "../../ficha-validators";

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

type FieldKey =
  | "firstName"
  | "lastName"
  | "email"
  | "dni"
  | "ageRange"
  | "scope"
  | "studyLink"
  | "role"
  | "tramiteExperience"
  | "chatbotExperience"
  | "device";

@Component({
  selector: "app-ficha-view",
  standalone: true,
  imports: [FormsModule, ParticipantProgressComponent],
  templateUrl: "./ficha.view.html",
  styleUrl: "./ficha.view.css",
})
export class FichaViewComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private session = inject(ParticipantSessionStore);
  private remember = inject(ParticipantRememberService);
  private entry = inject(ParticipantEntryService);
  private guidedTour = inject(GuidedTourService);
  protected readonly lab = inject(LabStore);
  protected readonly chromeCollapsed = inject(UiStateService).participantChromeCollapsed;
  identity = { firstName: "", lastName: "", email: "", dni: "" };
  profile: ParticipantProfile = this.blank();
  fieldErrors: Partial<Record<FieldKey, string>> = {};
  touched: Partial<Record<FieldKey, boolean>> = {};
  busy = false;
  error = "";
  existingOpen = false;
  existingBusy = false;
  existingName = "";
  consentOpen = false;
  accepted = false;
  consentBusy = false;
  private hadCurrentBeforeCheck = false;

  constructor() {
    this.hydrateFromCurrent();
  }

  ngOnInit(): void {
    if (!this.remember.hasHint()) {
      this.guidedTour.markNewUser();
    }
    if (this.remember.peekPendingConsent()) {
      this.consentOpen = true;
    }
    if (this.route.snapshot.queryParamMap.get("nuevo") !== "1") {
      void this.detectRemembered();
    }
  }

  onFirstNameInput(value: string): void {
    this.identity.firstName = filterPersonName(value);
    this.validateField("firstName");
  }

  onLastNameInput(value: string): void {
    this.identity.lastName = filterPersonName(value);
    this.validateField("lastName");
  }

  onEmailInput(value: string): void {
    this.identity.email = filterEmail(value);
    this.validateField("email");
  }

  onDniInput(value: string): void {
    this.identity.dni = formatDniDisplay(value);
    this.validateField("dni");
  }

  onSelectChange(key: FieldKey): void {
    this.touched[key] = true;
    this.validateField(key);
  }

  markTouched(key: FieldKey): void {
    this.touched[key] = true;
    this.validateField(key);
  }

  canSave(): boolean {
    return (
      !personNameError(this.identity.firstName) &&
      !personNameError(this.identity.lastName) &&
      !emailError(this.identity.email) &&
      !dniError(this.identity.dni) &&
      !selectError(this.profile.ageRange, FICHA_SELECTS.ageRange) &&
      !selectError(this.profile.scope, FICHA_SELECTS.scope) &&
      !selectError(this.profile.studyLink, FICHA_SELECTS.studyLink) &&
      !selectError(this.profile.role, FICHA_SELECTS.role) &&
      !selectError(this.profile.tramiteExperience, FICHA_SELECTS.tramiteExperience) &&
      !selectError(this.profile.chatbotExperience, FICHA_SELECTS.chatbotExperience) &&
      !selectError(this.profile.device, FICHA_SELECTS.device)
    );
  }

  async saveAndGo(): Promise<void> {
    this.error = "";
    const valid = this.validateAll(true);
    if (!valid || this.busy || this.consentOpen || this.existingOpen) {
      if (!valid) {
        this.error = "Revise los campos marcados: hay datos incompletos o con formato inválido.";
      }
      return;
    }
    this.busy = true;
    try {
      const email = this.identity.email.trim();
      const dni = filterDni(this.identity.dni);
      const firstName = this.identity.firstName.trim();
      const lastName = this.identity.lastName.trim();
      const currentIdBefore = this.lab.current()?.id ?? "";
      this.hadCurrentBeforeCheck = !!currentIdBefore;

      const check = await this.lab.identify({
        email,
        dni,
        create: false,
      });
      if (check.found && this.lab.current()?.id !== currentIdBefore) {
        this.existingName = this.entry.formatParticipantLabel(this.lab.current(), email);
        this.existingOpen = true;
        return;
      }

      const result = await this.lab.identify({
        email,
        dni,
        firstName,
        lastName,
        create: true,
      });
      await this.lab.saveProfile(this.profile, { firstName, lastName, dni });
      // identify ya asigna gold; solo pega /assign si faltara.
      await this.lab.ensureAssigned();
      this.session.resetSession();
      if (result.created) {
        this.guidedTour.markNewUser();
      }
      const needsConsent = result.created && !this.remember.hasConsentUi(dni);
      if (needsConsent) {
        this.remember.armPendingConsent(dni);
        this.consentOpen = true;
        return;
      }
      await this.goToChat(false);
    } catch (err: unknown) {
      this.error = formatApiError(err) || formatErrorForUi(clientError("LAB_PROFILE_SAVE_FAILED"));
    } finally {
      this.busy = false;
    }
  }

  closeExisting(): void {
    if (this.existingBusy) {
      return;
    }
    this.existingOpen = false;
    this.existingName = "";
    this.identity.dni = "";
    this.touched.dni = false;
    delete this.fieldErrors.dni;
    if (!this.hadCurrentBeforeCheck) {
      this.session.clearPersisted();
      this.lab.resetLocal();
    }
  }

  async continueExisting(): Promise<void> {
    if (this.existingBusy) {
      return;
    }
    this.existingBusy = true;
    try {
      const person = this.lab.current();
      const dni = person?.dni || filterDni(this.identity.dni);
      await this.lab.ensureAssigned();
      this.session.resetSession();
      this.existingOpen = false;
      if (!person?.consentAt && !this.remember.hasConsentUi(dni)) {
        this.remember.armPendingConsent(dni);
        this.consentOpen = true;
        return;
      }
      await this.goToChat(false);
    } catch (err: unknown) {
      this.existingOpen = false;
      this.error = formatApiError(err);
    } finally {
      this.existingBusy = false;
    }
  }

  async acceptConsent(): Promise<void> {
    if (!this.accepted || this.consentBusy) {
      return;
    }
    this.consentBusy = true;
    try {
      await this.lab.acceptConsent();
      const dni = this.lab.current()?.dni || filterDni(this.identity.dni);
      this.remember.markConsentUi(dni);
      this.remember.clearPendingConsent();
      this.consentOpen = false;
      await this.goToChat(false);
    } catch (err: unknown) {
      this.error = formatApiError(err);
    } finally {
      this.consentBusy = false;
    }
  }

  private validateField(key: FieldKey): string {
    let message = "";
    switch (key) {
      case "firstName":
        message = personNameError(this.identity.firstName);
        break;
      case "lastName":
        message = personNameError(this.identity.lastName);
        break;
      case "email":
        message = emailError(this.identity.email);
        break;
      case "dni":
        message = dniError(this.identity.dni);
        break;
      case "ageRange":
        message = selectError(this.profile.ageRange, FICHA_SELECTS.ageRange);
        break;
      case "scope":
        message = selectError(this.profile.scope, FICHA_SELECTS.scope);
        break;
      case "studyLink":
        message = selectError(this.profile.studyLink, FICHA_SELECTS.studyLink);
        break;
      case "role":
        message = selectError(this.profile.role, FICHA_SELECTS.role);
        break;
      case "tramiteExperience":
        message = selectError(this.profile.tramiteExperience, FICHA_SELECTS.tramiteExperience);
        break;
      case "chatbotExperience":
        message = selectError(this.profile.chatbotExperience, FICHA_SELECTS.chatbotExperience);
        break;
      case "device":
        message = selectError(this.profile.device, FICHA_SELECTS.device);
        break;
    }
    if (message) {
      this.fieldErrors[key] = message;
    } else {
      delete this.fieldErrors[key];
    }
    return message;
  }

  private validateAll(markTouched: boolean): boolean {
    const keys: FieldKey[] = [
      "firstName",
      "lastName",
      "email",
      "dni",
      "ageRange",
      "scope",
      "studyLink",
      "role",
      "tramiteExperience",
      "chatbotExperience",
      "device",
    ];
    let ok = true;
    for (const key of keys) {
      if (markTouched) {
        this.touched[key] = true;
      }
      if (this.validateField(key)) {
        ok = false;
      }
    }
    return ok;
  }

  private async detectRemembered(): Promise<void> {
    if (!this.remember.hasHint()) {
      return;
    }
    const match = await this.entry.detectRemembered();
    if (match.found) {
      this.hydrateFromCurrent();
    }
  }

  private async goToChat(reset: boolean): Promise<void> {
    if (reset) {
      this.session.resetSession();
    }
    await this.router.navigateByUrl("/participante/chat");
  }

  private hydrateFromCurrent(): void {
    const cur = this.lab.current();
    this.identity = {
      firstName: filterPersonName(cur?.firstName ?? this.identity.firstName),
      lastName: filterPersonName(cur?.lastName ?? this.identity.lastName),
      email: filterEmail(cur?.email ?? this.identity.email),
      dni: formatDniDisplay(cur?.dni ?? this.identity.dni),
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
