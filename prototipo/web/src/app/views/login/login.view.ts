import { Component, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { Router, RouterLink } from "@angular/router";
import { AdminAuthService } from "../../admin-auth.service";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { BrandMarkComponent } from "../../components/brand-mark/brand-mark.component";
import { formatApiError } from "../../error-report";

@Component({
  selector: "app-login-view",
  standalone: true,
  imports: [FormsModule, RouterLink, BrandMarkComponent],
  templateUrl: "./login.view.html",
  styleUrl: "./login.view.css",
})
export class LoginViewComponent {
  private auth = inject(AdminAuthService);
  private data = inject(AdminLabDataService);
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
      this.data.enter("panel");
      await this.router.navigate(["/administracion/panel"]);
    } catch (err) {
      this.error = formatApiError(err);
    } finally {
      this.busy = false;
    }
  }
}
