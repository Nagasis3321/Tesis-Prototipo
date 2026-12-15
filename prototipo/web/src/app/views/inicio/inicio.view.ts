import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { Router } from "@angular/router";
import { filterDni, formatDniDisplay } from "../../ficha-validators";
import { GuidedTourService } from "../../guided-tour/guided-tour.service";
import { LabStore } from "../../lab.store";
import { ParticipantEntryService } from "../../participant-entry.service";
import { ParticipantRememberService } from "../../participant-remember.service";
import { ParticipantSessionStore } from "../../participant-session.store";

@Component({
  selector: "app-inicio-view",
  standalone: true,
  imports: [FormsModule],
  templateUrl: "./inicio.view.html",
  styleUrl: "./inicio.view.css",
})
export class InicioViewComponent implements OnInit {
  private router = inject(Router);
  private lab = inject(LabStore);
  private session = inject(ParticipantSessionStore);
  private remember = inject(ParticipantRememberService);
  private entry = inject(ParticipantEntryService);
  private guidedTour = inject(GuidedTourService);

  protected readonly detecting = signal(false);
  protected readonly recognizedLabel = signal("");
  protected readonly recognizedCanChat = signal(false);

  protected readonly hasRecognized = computed(() => !!this.recognizedLabel());

  loginOpen = false;
  loginDni = "";
  loginBusy = false;
  loginError = "";

  ngOnInit(): void {
    if (!this.remember.hasHint()) {
      this.guidedTour.markNewUser();
    }
    const active = this.lab.current();
    if (active?.id && active.email) {
      this.recognizedLabel.set(this.entry.formatParticipantLabel(active));
      this.recognizedCanChat.set(this.entry.canEnterChat(active));
      return;
    }
    void this.detectRemembered();
  }

  async continueRecognized(): Promise<void> {
    const target = this.recognizedCanChat() ? "/participante/chat" : "/participante/ficha";
    await this.router.navigateByUrl(target);
  }

  async startNewRegistration(): Promise<void> {
    if (this.hasRecognized()) {
      this.session.clearPersisted();
      this.lab.resetLocal();
      await this.router.navigate(["/participante/ficha"], {
        queryParams: { nuevo: "1" },
      });
      return;
    }
    await this.router.navigateByUrl("/participante/ficha");
  }

  openLogin(): void {
    this.loginError = "";
    this.loginDni = "";
    this.loginOpen = true;
  }

  closeLogin(): void {
    if (this.loginBusy) {
      return;
    }
    this.loginOpen = false;
    this.loginError = "";
  }

  onLoginDniInput(value: string): void {
    this.loginDni = formatDniDisplay(value);
    this.loginError = "";
  }

  loginDniReady(): boolean {
    return filterDni(this.loginDni).length >= 7;
  }

  async submitLoginDni(): Promise<void> {
    const dni = filterDni(this.loginDni);
    this.loginDni = formatDniDisplay(dni);
    if (this.loginBusy) {
      return;
    }
    this.loginBusy = true;
    this.loginError = "";
    try {
      const res = await this.entry.loginWithDni(dni);
      if (!res.ok) {
        this.loginError = res.error;
        return;
      }
      this.loginOpen = false;
      this.session.resetSession();
      await this.router.navigateByUrl(
        res.canEnterChat ? "/participante/chat" : "/participante/ficha",
      );
    } finally {
      this.loginBusy = false;
    }
  }

  private async detectRemembered(): Promise<void> {
    if (!this.remember.hasHint()) {
      return;
    }
    this.detecting.set(true);
    try {
      const match = await this.entry.detectRemembered();
      if (match.found) {
        this.recognizedLabel.set(match.label);
        this.recognizedCanChat.set(match.canEnterChat);
      }
    } finally {
      this.detecting.set(false);
    }
  }
}
