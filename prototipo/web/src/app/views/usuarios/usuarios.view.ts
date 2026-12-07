import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { DataTableComponent } from "../../components/data-table/data-table.component";
import { DataTableAction, DataTableColumn } from "../../components/data-table/data-table.types";
import { TipComponent } from "../../components/tip/tip.component";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { LabStore } from "../../lab.store";
import { UserStat } from "../../lab.types";
import { TIPS } from "../../metric-tips";

type UserTab = "included" | "excluded" | "deleted";

@Component({
  selector: "app-usuarios-view",
  standalone: true,
  imports: [PageFrameComponent, DataTableComponent, TipComponent],
  templateUrl: "./usuarios.view.html",
  styleUrl: "./usuarios.view.css",
})
export class UsuariosViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  private readonly data = inject(AdminLabDataService);
  protected readonly tips = TIPS;
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly totals = this.lab.totals;
  protected readonly tab = signal<UserTab>("included");

  ngOnInit(): void {
    this.data.enter("usuarios");
  }

  protected readonly tabs: Array<{ id: UserTab; label: string; hint: string }> = [
    { id: "included", label: "Incluidos", hint: "Entran al análisis final" },
    { id: "excluded", label: "Excluidos", hint: "Quedan fuera de tablas y resultados" },
    { id: "deleted", label: "Eliminados", hint: "Baja lógica; no se listan en el corte" },
  ];

  protected readonly users = computed(() => {
    const tab = this.tab();
    return this.lab.userStats().filter((u) => {
      if (tab === "excluded") {
        return u.status === "excluded";
      }
      if (tab === "deleted") {
        return u.status === "deleted";
      }
      return u.status !== "excluded" && u.status !== "deleted";
    });
  });

  protected readonly columns: DataTableColumn<UserStat>[] = [
    { id: "code", label: "Código", hint: "Identificador anónimo del tester.", get: (u) => u.code },
    {
      id: "name",
      label: "Nombre",
      hint: "Nombre y apellido declarados en la ficha.",
      get: (u) => `${u.firstName} ${u.lastName}`.trim() || "—",
    },
    { id: "dni", label: "DNI", hint: "Documento cargado en el registro.", get: (u) => u.dni || "—" },
    { id: "email", label: "Correo", hint: "Correo institucional del participante.", get: (u) => u.email || "—" },
    {
      id: "status",
      label: "Estado",
      hint: "Invitado, en curso, completo, excluido o eliminado.",
      get: (u) => this.lab.statusLabel(u.status),
    },
    { id: "role", label: "Rol", hint: "Rol declarado en la muestra.", get: (u) => u.role },
    {
      id: "nResponses",
      label: "Respuestas",
      hint: "Cantidad de respuestas guardadas para este usuario.",
      get: (u) => u.nResponses,
      align: "right",
    },
    {
      id: "nSelections",
      label: "Selecciones",
      hint: "Comparaciones en las que eligió una opción.",
      get: (u) => u.nSelections,
      align: "right",
    },
    {
      id: "tokensIn",
      label: "Tokens in (tok)",
      hint: "Tokens de prompt acumulados en su sesión.",
      get: (u) => u.tokensInTotal,
      align: "right",
    },
    {
      id: "tokensOut",
      label: "Tokens out (tok)",
      hint: "Tokens de completion acumulados en su sesión.",
      get: (u) => u.tokensOutTotal,
      align: "right",
    },
  ];

  protected readonly includedActions: DataTableAction<UserStat>[] = [
    { label: "Excluir", run: (u) => this.lab.exclude(u.id), danger: true },
    { label: "Eliminar", run: (u) => this.lab.deleteParticipant(u.id), danger: true },
  ];

  protected readonly excludedActions: DataTableAction<UserStat>[] = [
    { label: "Incluir", run: (u) => this.lab.include(u.id) },
    { label: "Eliminar", run: (u) => this.lab.deleteParticipant(u.id), danger: true },
  ];

  protected readonly deletedActions: DataTableAction<UserStat>[] = [];

  trackUser = (u: UserStat) => u.id;

  actions(): DataTableAction<UserStat>[] {
    const tab = this.tab();
    if (tab === "excluded") {
      return this.excludedActions;
    }
    if (tab === "deleted") {
      return this.deletedActions;
    }
    return this.includedActions;
  }

  emptyNote(): string {
    if (this.tab() === "excluded") {
      return "No hay usuarios excluidos.";
    }
    if (this.tab() === "deleted") {
      return "No hay usuarios eliminados.";
    }
    return "Todavía no hay usuarios incluidos.";
  }

  tableTitle(): string {
    if (this.tab() === "excluded") {
      return "Usuarios excluidos";
    }
    if (this.tab() === "deleted") {
      return "Usuarios eliminados";
    }
    return "Usuarios incluidos";
  }

  tableDescription(): string {
    if (this.tab() === "excluded") {
      return "Estos testers no forman parte de las tablas ni del análisis final. Podés volver a incluirlos.";
    }
    if (this.tab() === "deleted") {
      return "Baja lógica: quedan fuera del corte y no pueden volver a identificarse. El historial se conserva en auditoría.";
    }
    return "Participantes que entran al análisis. Excluir los saca de resultados; eliminar es una baja lógica.";
  }

  invite(): void {
    this.lab.inviteParticipant();
  }

  setTab(id: UserTab): void {
    this.tab.set(id);
  }
}
