import { HttpErrorResponse } from "@angular/common/http";
import { Component, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { Router, RouterLink } from "@angular/router";
import { AdminAuthService } from "../../admin-auth.service";
import { BrandMarkComponent } from "../../components/brand-mark/brand-mark.component";
import { LabStore } from "../../lab.store";

@Component({
  selector: "app-login-view",
  standalone: true,
  imports: [FormsModule, RouterLink, BrandMarkComponent],
  templateUrl: "./login.view.html",
  styleUrl: "./login.view.css",
})
export class LoginViewComponent {
  private auth = inject(AdminAuthService);
  private lab = inject(LabStore);
  private router = inject(Router);

  username = "";
  password = "";
  error = "";
  busy = false;

  async submit(): Promise<void> {
    if (this.busy) {
      return;
    }
    this.busy = true;
    this.error = "";
    try {
      await this.auth.login(this.username.trim(), this.password);
      this.lab.refresh();
      await this.router.navigate(["/administracion/panel"]);
    } catch (err) {
      this.error = loginMessage(err);
    } finally {
      this.busy = false;
    }
  }
}

function loginMessage(err: unknown): string {
  if (err instanceof HttpErrorResponse) {
    const detail = err.error?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (err.status === 503) {
      return "Administración no configurada. Completá TESIS_ADMIN_PASSWORD y TESIS_JWT_SECRET en prototipo/.env.";
    }
  }
  return "No se pudo iniciar sesión.";
}
