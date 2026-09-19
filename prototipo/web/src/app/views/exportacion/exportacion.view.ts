import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { LabStore } from "../../lab.store";

interface ExportFile {
  name: string;
  label: string;
}

interface ExportModule {
  id: string;
  title: string;
  lead: string;
  file?: string;
  files?: ExportFile[];
  table?: string;
}

@Component({
  selector: "app-exportacion-view",
  standalone: true,
  imports: [PageFrameComponent],
  templateUrl: "./exportacion.view.html",
  styleUrl: "./exportacion.view.css",
})
export class ExportacionViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly snaps = computed(() => this.lab.state().snapshots);
  protected readonly tables = signal<string[]>([]);
  busy = false;

  protected readonly modules: ExportModule[] = [
    {
      id: "tecnicas",
      title: "Resultados de técnicas",
      lead: "Técnica, respuestas, selecciones, win-rate, Likert (utilidad y completitud), tokens reducidos y latencia.",
      file: "tecnicas-resultados.csv",
    },
    {
      id: "usuarios",
      title: "Resultados por usuario",
      lead: "Código, nombre, correo, DNI, estado, rol, cantidad respondida, selecciones y tokens utilizados.",
      file: "usuarios.csv",
    },
    {
      id: "logs",
      title: "Logs",
      lead: "Estructura completa de lab_audit_log: actor, IP, user-agent, before/after y extra.",
      file: "logs.csv",
    },
    {
      id: "respuestas",
      title: "Resultados de respuestas",
      lead: "Por cada pregunta: usuario, respuestas ofrecidas, respuesta seleccionada, Likert y resultados RAGAS.",
      file: "respuestas.csv",
    },
    {
      id: "respuestas-detalle",
      title: "Detalle de respuestas generadas",
      lead: "Todas las respuestas A/B/C con pipeline, RAGAS, tokens, contexto, latencia, tiempos, costos, valoración humana y el texto de cada respuesta.",
      files: [
        { name: "respuestas-detalle.txt", label: "Descargar informe TXT" },
        { name: "respuestas-detalle.csv", label: "Descargar CSV detallado" },
      ],
    },
  ];

  ngOnInit(): void {
    this.lab.refresh();
    this.lab.listExportTables().subscribe({
      next: (payload) => this.tables.set(payload.tables || []),
    });
  }

  filesOf(mod: ExportModule): ExportFile[] {
    if (mod.files?.length) {
      return mod.files;
    }
    if (mod.file) {
      return [{ name: mod.file, label: "Descargar CSV" }];
    }
    return [];
  }

  download(file: string): void {
    this.lab.downloadExport(file);
  }

  downloadTable(name: string): void {
    this.lab.downloadExport(`tablas/${name}.csv`);
  }

  tableHint(name: string): string {
    const hints: Record<string, string> = {
      lab_protocol: "Versión congelada del protocolo de muestreo.",
      lab_gold_queries: "Banco de consultas gold.",
      lab_participants: "Ficha y estado de cada tester.",
      lab_assignments: "Bloque asignado a cada sesión.",
      lab_assignment_methods: "Técnicas sorteadas por participante.",
      lab_assignment_gold: "Consultas gold sorteadas por participante.",
      lab_traces: "Una fila por respuesta/técnica.",
      lab_compare_runs: "Corridas A/B/C de comparación ciega.",
      lab_compare_arms: "Respuestas ofrecidas en cada corrida.",
      lab_compare_choices: "Elección del tester.",
      lab_pending_blind: "Comparaciones a la espera de elección.",
      lab_feedback: "Cierre cualitativo de sesión.",
      lab_client_quotas: "Cuotas por cliente/IP.",
      lab_technique_stats: "Agregados cacheados por técnica.",
      lab_query_index: "Índice de consultas.",
      lab_snapshots: "Metadatos de snapshots firmados.",
      lab_snapshot_payloads: "Payload JSON de cada snapshot.",
      lab_audit_log: "Bitácora de alta, baja y modificación.",
      lab_blocked_ips: "IPs denegadas.",
      lab_ragas_scores: "Puntajes RAGAS por técnica × pregunta.",
    };
    return hints[name] || "Tabla relacional del laboratorio.";
  }

  async freeze(): Promise<void> {
    this.busy = true;
    await this.lab.freezeSnapshot();
    this.busy = false;
  }
}
