import { Component, OnDestroy, OnInit, computed, inject, signal } from "@angular/core";
import { Router, RouterLink } from "@angular/router";
import { FormsModule } from "@angular/forms";
import { LabStore } from "../../lab.store";
import {
  ParticipantRememberService,
  RememberedParticipant,
} from "../../participant-remember.service";
import { ParticipantSessionStore } from "../../participant-session.store";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";
import { clientError, formatApiError, formatErrorForUi } from "../../error-report";

type MatchPhase = "idle" | "searching" | "found" | "not_found";
/** choose = elegir cómo entrar; match = animación; form = datos manuales */
type EntryStage = "choose" | "match" | "form";

const MATCH_STEPS = [
  "Revisando datos guardados en este dispositivo…",
  "Buscando un ingreso reciente…",
  "Emparejando correo y DNI con el laboratorio…",
  "Confirmando tu registro…",
] as const;

const MIN_MATCH_MS = 2000;

@Component({
  selector: "app-consentimiento-view",
  standalone: true,
  imports: [FormsModule, RouterLink, ParticipantProgressComponent],
  templateUrl: "./consentimiento.view.html",
  styleUrl: "./consentimiento.view.css",
})
export class ConsentimientoViewComponent implements OnInit, OnDestroy {
  private router = inject(Router);
  private remember = inject(ParticipantRememberService);
  private session = inject(ParticipantSessionStore);
  protected readonly lab = inject(LabStore);
  accepted = false;
  mode: "register" | "login" = "register";
  busy = false;
  error = "";
  protected readonly entryStage = signal<EntryStage>("choose");
  protected readonly matchPhase = signal<MatchPhase>("idle");
  protected readonly matchStep = signal<string>(MATCH_STEPS[0]);
  protected readonly remembered = signal<RememberedParticipant | null>(null);
  matchHint = "";
  form = {
    firstName: "",
    lastName: "",
    email: "",
    dni: "",
  };
  protected readonly current = this.lab.current;
  protected readonly identifiedPerson = computed(() => {
    const cur = this.current();
    if (cur?.consentAt && cur.email) {
      return cur;
    }
    return null;
  });
  protected readonly rememberedLabel = computed(() => {
    const saved = this.remembered();
    if (!saved) {
      return "";
    }
    const name = [saved.firstName, saved.lastName].filter(Boolean).join(" ").trim();
    if (name) {
      return `${name} · ${saved.email}`;
    }
    return saved.email;
  });
  protected readonly showMatchPanel = computed(() => this.entryStage() === "match");
  protected readonly showForm = computed(() => this.entryStage() === "form");
  protected readonly showChooser = computed(() => {
    if (this.identifiedPerson()) {
      return false;
    }
    return this.entryStage() === "choose";
  });

  private matchSeq = 0;
  private stepTimer: ReturnType<typeof setInterval> | null = null;

  ngOnInit(): void {
    this.remembered.set(this.remember.read());
    if (!this.lab.current()?.id) {
      void this.router.navigateByUrl("/participante/ficha");
    }
  }

  ngOnDestroy(): void {
    this.stopStepAnimation();
    this.matchSeq += 1;
  }

  /** Continuar con la sesión Angular ya identificada. */
  continueIdentified(): void {
    this.goNext();
  }

  /** Entrar con el usuario recordado en este navegador (matchmaking). */
  enterRememberedUser(): void {
    if (!this.accepted) {
      return;
    }
    void this.startMatchmaking();
  }

  /**
   * Otro usuario: limpia sesión local y muestra el formulario
   * (registro o login manual), sin forzar el remember.
   */
  enterOtherUser(): void {
    if (!this.accepted && !this.identifiedPerson()) {
      return;
    }
    this.matchSeq += 1;
    this.stopStepAnimation();
    this.session.clearPersisted();
    this.lab.resetLocal();
    this.clearForm();
    this.mode = "register";
    this.error = "";
    this.matchHint = "";
    this.matchPhase.set("idle");
    this.entryStage.set("form");
    this.accepted = true;
  }

  backToChooser(): void {
    this.matchSeq += 1;
    this.stopStepAnimation();
    this.matchPhase.set("idle");
    this.matchHint = "";
    this.error = "";
    this.entryStage.set("choose");
    this.remembered.set(this.remember.read());
  }

  useLogin(): void {
    this.mode = "login";
    this.error = "";
  }

  useRegister(): void {
    this.mode = "register";
    this.error = "";
  }

  retryMatchmaking(): void {
    void this.startMatchmaking();
  }

  showManualLogin(): void {
    this.matchSeq += 1;
    this.stopStepAnimation();
    this.matchPhase.set("not_found");
    this.mode = "login";
    this.entryStage.set("form");
    this.matchHint = "Ingresá el mismo correo y DNI de la vez anterior.";
  }

  async submit(): Promise<void> {
    if (!this.accepted || this.busy) {
      return;
    }
    const email = this.form.email.trim();
    const dni = this.form.dni.trim();
    if (!email || !dni) {
      this.error = formatErrorForUi(clientError("LAB_IDENTIFY_MISSING_EMAIL_DNI"));
      return;
    }
    if (this.mode === "register") {
      if (!this.form.firstName.trim() || !this.form.lastName.trim()) {
        this.error = formatErrorForUi(clientError("LAB_IDENTIFY_MISSING_NAME"));
        return;
      }
    }
    this.busy = true;
    this.error = "";
    try {
      const result = await this.lab.identify({
        email,
        dni,
        firstName: this.form.firstName.trim(),
        lastName: this.form.lastName.trim(),
        create: this.mode === "register",
      });
      if (this.mode === "login" && !result.found) {
        this.error = formatErrorForUi(clientError("LAB_IDENTIFY_NOT_FOUND"));
        this.mode = "register";
        return;
      }
      this.remembered.set(this.remember.read());
      this.goNext();
    } catch (err: unknown) {
      this.error = formatApiError(err);
    } finally {
      this.busy = false;
    }
  }

  private async startMatchmaking(): Promise<void> {
    if (this.identifiedPerson()) {
      this.goNext();
      return;
    }

    const seq = ++this.matchSeq;
    this.error = "";
    this.entryStage.set("match");
    this.matchPhase.set("searching");
    this.matchHint = "";
    this.startStepAnimation();

    const started = Date.now();
    const saved = this.remember.read();
    this.remembered.set(saved);
    if (saved) {
      this.form.email = saved.email;
      this.form.dni = saved.dni;
      if (saved.firstName) {
        this.form.firstName = saved.firstName;
      }
      if (saved.lastName) {
        this.form.lastName = saved.lastName;
      }
    }

    let found = false;
    let identifyError = false;
    try {
      if (saved) {
        const result = await this.lab.identify({
          email: saved.email,
          dni: saved.dni,
          firstName: saved.firstName,
          lastName: saved.lastName,
          create: false,
        });
        found = result.found;
        if (!found) {
          this.remember.clear();
          this.remembered.set(null);
        }
      }
    } catch {
      identifyError = true;
      this.remember.clear();
      this.remembered.set(null);
    }

    const wait = Math.max(0, MIN_MATCH_MS - (Date.now() - started));
    if (wait) {
      await new Promise((resolve) => setTimeout(resolve, wait));
    }
    if (seq !== this.matchSeq) {
      return;
    }

    this.stopStepAnimation();

    if (found) {
      const person = this.current();
      const name = [person?.firstName || saved?.firstName, person?.lastName || saved?.lastName]
        .filter(Boolean)
        .join(" ")
        .trim();
      this.matchPhase.set("found");
      this.matchStep.set(name ? `Te encontramos, ${name}. Entrando…` : "Te encontramos. Entrando…");
      await new Promise((resolve) => setTimeout(resolve, 700));
      if (seq !== this.matchSeq) {
        return;
      }
      this.goNext();
      return;
    }

    this.mode = "login";
    this.entryStage.set("form");
    this.matchPhase.set("not_found");
    if (identifyError) {
      this.matchHint =
        "No pudimos verificar tu ingreso automático. Completá correo y DNI para continuar.";
    } else if (saved) {
      this.matchHint =
        "Había datos en este dispositivo, pero ya no coinciden con el laboratorio. Ingresá correo y DNI.";
    } else {
      this.matchHint =
        "No encontramos un ingreso reciente en este dispositivo. Ingresá el mismo correo y DNI de antes.";
    }
  }

  private clearForm(): void {
    this.form = { firstName: "", lastName: "", email: "", dni: "" };
  }

  private startStepAnimation(): void {
    this.stopStepAnimation();
    let index = 0;
    this.matchStep.set(MATCH_STEPS[0]);
    this.stepTimer = setInterval(() => {
      index = (index + 1) % MATCH_STEPS.length;
      this.matchStep.set(MATCH_STEPS[index]);
    }, 700);
  }

  private stopStepAnimation(): void {
    if (this.stepTimer) {
      clearInterval(this.stepTimer);
      this.stepTimer = null;
    }
  }

  private goNext(): void {
    if (this.current()?.profile) {
      this.router.navigateByUrl("/participante/chat");
      return;
    }
    this.router.navigateByUrl("/participante/ficha");
  }
}
