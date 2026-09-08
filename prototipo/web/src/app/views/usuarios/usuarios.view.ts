import { Component, computed, inject } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableAction, DataTableColumn } from "../../components/data-table/data-table.types";
import { LabStore } from "../../lab.store";
import { UserStat } from "../../lab.types";

@Component({
  selector: "app-usuarios-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule, DataTableComponent],
  templateUrl: "./usuarios.view.html",
})
export class UsuariosViewComponent {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly users = this.lab.userStats;
  protected readonly totals = this.lab.totals;
  reason = "";

  protected readonly columns: DataTableColumn<UserStat>[] = [
    { id: "code", label: "Código", get: (u) => u.code },
    {
      id: "name",
      label: "Nombre",
      get: (u) => `${u.firstName} ${u.lastName}`.trim(),
    },
    { id: "dni", label: "DNI", get: (u) => u.dni || "—" },
    { id: "email", label: "Correo", get: (u) => u.email || "—" },
    {
      id: "status",
      label: "Estado",
      get: (u) => this.lab.statusLabel(u.status),
    },
    { id: "role", label: "Rol", get: (u) => u.role },
    { id: "nResponses", label: "Respuestas", get: (u) => u.nResponses, align: "right" },
    { id: "nSelections", label: "Selecciones", get: (u) => u.nSelections, align: "right" },
    { id: "tokensIn", label: "Tokens in", get: (u) => u.tokensInTotal, align: "right" },
    { id: "tokensOut", label: "Tokens out", get: (u) => u.tokensOutTotal, align: "right" },
    {
      id: "cost",
      label: "USD Claude",
      get: (u) => u.costClaudeUsdTotal ?? null,
      defaultVisible: false,
      align: "right",
      format: (v) => (v == null ? "—" : Number(v).toFixed(4)),
    },
  ];

  protected readonly actions: DataTableAction<UserStat>[] = [
    { label: "Usar", run: (u) => this.use(u.id) },
    { label: "Excluir", run: (u) => this.exclude(u.id), danger: true },
  ];

  trackUser = (u: UserStat) => u.id;

  invite(): void {
    this.lab.inviteParticipant();
  }

  use(id: string): void {
    this.lab.setCurrent(id);
  }

  exclude(id: string): void {
    this.lab.exclude(id, this.reason);
    this.reason = "";
  }
}
