import { Component, OnInit, computed, inject } from "@angular/core";
import { Router } from "@angular/router";
import { FormsModule } from "@angular/forms";
import { HttpErrorResponse } from "@angular/common/http";
import { LabStore } from "../../lab.store";
import { ParticipantRememberService } from "../../participant-remember.service";
import { ParticipantProgressComponent } from "../../components/participant-progress/participant-progress.component";

@Component({
  selector: "app-consentimiento-view",
  standalone: true,
  imports: [FormsModule, ParticipantProgressComponent],
  templateUrl: "./consentimiento.view.html",
  styleUrl: "./consentimiento.view.css",
})
export class ConsentimientoViewComponent implements OnInit {
  private router = inject(Router);
  private remember = inject(ParticipantRememberService);
  protected readonly lab = inject(LabStore);
  accepted = false;
  mode: "register" | "login" = "register";
  busy = false;
  autoBusy = false;
  error = "";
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

  ngOnInit(): void {
    void this.tryRememberedLogin();
  }

  useLogin(): void {
    this.mode = "login";
    this.error = "";
  }

  useRegister(): void {
    this.mode = "register";
    this.error = "";
  }

  continueIdentified(): void {
    this.goNext();
  }

  async submit(): Promise<void> {
    if (!this.accepted || this.busy) {
      return;
    }
    const email = this.form.email.trim();
    const dni = this.form.dni.trim();
    if (!email || !dni) {
      this.error = "Hacen falta correo y DNI.";
      return;
    }
    if (this.mode === "register") {
      if (!this.form.firstName.trim() || !this.form.lastName.trim()) {
        this.error = "Para registrarte hacen falta nombre y apellido.";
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
        this.error =
          "No encontramos ese correo y DNI. Completá nombre y apellido para registrarte; no se crea un duplicado si ya existís.";
        this.mode = "register";
        return;
      }
      this.goNext();
    } catch (err: unknown) {
      this.error = this.messageFrom(err);
    } finally {
      this.busy = false;
    }
  }

  private async tryRememberedLogin(): Promise<void> {
    if (this.identifiedPerson()) {
      return;
    }
    const saved = this.remember.read();
    if (!saved) {
      return;
    }
    this.autoBusy = true;
    this.error = "";
    try {
      const result = await this.lab.identify({
        email: saved.email,
        dni: saved.dni,
        create: false,
      });
      if (!result.found) {
        this.remember.clear();
        this.form.email = saved.email;
        this.form.dni = saved.dni;
        this.mode = "login";
        return;
      }
      this.goNext();
    } catch {
      this.remember.clear();
    } finally {
      this.autoBusy = false;
    }
  }

  private goNext(): void {
    if (this.current()?.profile) {
      this.router.navigateByUrl("/participante/chat");
      return;
    }
    this.router.navigateByUrl("/participante/ficha");
  }

  private messageFrom(err: unknown): string {
    if (err instanceof HttpErrorResponse) {
      const detail = err.error?.detail;
      if (typeof detail === "string" && detail.trim()) {
        return detail;
      }
    }
    return "No se pudo identificar. Revisá los datos e intentá de nuevo.";
  }
}
