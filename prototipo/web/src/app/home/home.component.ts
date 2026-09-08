import { Component } from "@angular/core";
import { RouterLink } from "@angular/router";
import { BrandMarkComponent } from "../components/brand-mark/brand-mark.component";

@Component({
  selector: "app-home",
  standalone: true,
  imports: [RouterLink, BrandMarkComponent],
  template: `
    <main class="home">
      <div class="brand">
        <app-brand-mark size="lg" />
        <div>
          <strong>ElMisio</strong>
          <span>prototipo</span>
        </div>
      </div>
      <h1>Participá en la sesión</h1>
      <p class="note">Consentimiento, datos, chat y cierre. Te vamos guiando en cada paso.</p>
      <div class="choices">
        <a class="card" routerLink="/participante">
          <span>Participante</span>
          <b>Empezar la sesión</b>
        </a>
      </div>
      <a class="admin" routerLink="/administracion">Administración</a>
    </main>
  `,
  styles: `
    :host {
      display: block;
      height: 100%;
    }
    .home {
      max-width: 40rem;
      margin: 0 auto;
      padding: 3rem 1.25rem;
    }
    .brand {
      display: flex;
      gap: 0.65rem;
      align-items: center;
      margin-bottom: 2rem;
    }
    .brand strong {
      display: block;
    }
    .brand span,
    .note,
    .card span {
      color: var(--muted);
      font-size: 0.85rem;
    }
    h1 {
      font-size: 1.6rem;
      font-weight: 600;
      margin: 0 0 0.5rem;
    }
    .note {
      margin: 0 0 1.5rem;
    }
    .choices {
      display: grid;
      gap: 0.75rem;
    }
    .card {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      padding: 1rem 1.1rem;
      background: var(--bg-card);
      border: 1px solid var(--line-strong);
      border-radius: var(--radius);
      text-decoration: none;
      color: var(--text);
    }
    .card:hover {
      border-color: var(--accent);
    }
    .card b {
      font-weight: 600;
    }
    .admin {
      display: inline-block;
      margin-top: 2.5rem;
      font-size: 0.72rem;
      color: #4a4a4a;
      text-decoration: none;
    }
    .admin:hover,
    .admin:focus-visible {
      color: var(--muted);
    }
  `,
})
export class HomeComponent {}
