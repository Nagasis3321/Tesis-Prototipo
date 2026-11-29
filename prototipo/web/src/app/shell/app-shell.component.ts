import { Component, Input, OnInit, inject } from "@angular/core";
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from "@angular/router";
import { AdminAuthService } from "../admin-auth.service";
import { BrandMarkComponent } from "../components/brand-mark/brand-mark.component";
import { ThemeToggleComponent } from "../components/theme-toggle/theme-toggle.component";
import { GuidedTourHostComponent } from "../guided-tour/guided-tour-host.component";
import { LabNavItem } from "../lab-nav";
import { LabStore } from "../lab.store";
import { UiStateService } from "../ui-state.service";

@Component({
  selector: "app-shell",
  standalone: true,
  imports: [
    RouterOutlet,
    RouterLink,
    RouterLinkActive,
    BrandMarkComponent,
    ThemeToggleComponent,
    GuidedTourHostComponent,
  ],
  templateUrl: "./app-shell.component.html",
  styleUrl: "./app-shell.component.css",
})
export class AppShellComponent implements OnInit {
  private router = inject(Router);
  private auth = inject(AdminAuthService);
  private lab = inject(LabStore);
  private ui = inject(UiStateService);

  @Input({ required: true }) area = "";
  @Input({ required: true }) hint = "";
  @Input({ required: true }) items: LabNavItem[] = [];
  @Input() bare = false;

  protected readonly navCollapsed = this.ui.adminNavCollapsed;

  ngOnInit(): void {
    if (!this.bare) {
      this.lab.refresh();
    }
  }

  toggleNav(): void {
    this.ui.toggleAdminNav();
  }

  goParticipant(): void {
    this.lab.resetLocal();
    void this.router.navigate(["/participante"]);
  }

  logout(): void {
    this.auth.logout();
    this.lab.resetLocal();
    void this.router.navigate(["/administracion/login"]);
  }
}
