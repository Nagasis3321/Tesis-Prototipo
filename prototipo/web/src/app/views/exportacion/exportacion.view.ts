import { Component, OnInit, computed, inject, signal } from "@angular/core";
import { FormsModule } from "@angular/forms";
import { PageFrameComponent } from "../../components/page-frame/page-frame.component";
import { AdminLabDataService } from "../../admin-lab-data.service";
import { LabStore } from "../../lab.store";

interface ExportFile {
  name: string;
  label: string;
  detail: string;
}

interface ExportModule {
  id: string;
  title: string;
  lead: string;
  files: ExportFile[];
}

interface ExportSection {
  id: string;
  title: string;
  lead: string;
  modules: ExportModule[];
}

@Component({
  selector: "app-exportacion-view",
  standalone: true,
  imports: [PageFrameComponent, FormsModule],
  templateUrl: "./exportacion.view.html",
  styleUrl: "./exportacion.view.css",
})
export class ExportacionViewComponent implements OnInit {
  protected readonly lab = inject(LabStore);
  private readonly data = inject(AdminLabDataService);
  protected readonly chips = computed(() => this.lab.tesistaChips());
  protected readonly snaps = computed(() => this.lab.state().snapshots);
  protected readonly tables = signal<string[]>([]);
  busy = false;
  opsService = "all";
  opsFormat: "full" | "compact" = "full";

  protected readonly sections: ExportSection[] = [
    {
      id: "datos",
      title: "Descarga de datos",
      lead: "Cortes CSV para la tesis: respuestas de todos los usuarios, agregados y tablas auxiliares.",
      modules: [
        {
          id: "respuestas",
          title: "Descarga de respuestas",
          lead: "Una fila por pregunta/compare de todos los usuarios. Elegí el paquete según qué columnas necesitás.",
          files: [
            {
              name: "respuestas-metricas.csv",
              label: "Respuestas con métricas (Likert, RAGAS)",
              detail:
                "Incluye: pregunta, respuestas ofrecidas por técnica, selección del usuario, Likert de la pregunta y RAGAS (de la elegida y por técnica). Sin datos personales del tester.",
            },
            {
              name: "respuestas-usuarios.csv",
              label: "Respuestas con usuarios",
              detail:
                "Incluye: pregunta, respuestas ofrecidas por técnica, selección del usuario y el usuario asociado (nombre, código, participant_id, correo, DNI, estado). Sin Likert ni RAGAS.",
            },
            {
              name: "respuestas-metricas-usuario.csv",
              label: "Respuestas con métricas y usuario",
              detail:
                "Incluye: pregunta, respuestas ofrecidas por técnica, selección del usuario, usuario asociado, Likert de la pregunta y RAGAS (elegida + por técnica).",
            },
            {
              name: "respuestas-completo.csv",
              label: "Respuestas completo",
              detail:
                "Incluye todo lo anterior (usuario + Likert + RAGAS) y además telemetría de la selección: tokens, recorte %, latencias, costos, justificación, KB fingerprint, api_version y eval_kind.",
            },
          ],
        },
        {
          id: "otros-datos",
          title: "Otros datos",
          lead: "Agregados por técnica/usuario e informe detallado brazo a brazo (A/B/C). En trazas.csv también salen ops (CPU/RAM, TTFT, retries, Redis, RTT, dwell, cupo) y calidad S4 (RRF).",
          files: [
            {
              name: "tecnicas-resultados.csv",
              label: "Resultados de técnicas",
              detail:
                "Incluye: técnica, respuestas, selecciones, win-rate, Likert (utilidad/completitud), tokens reducidos y latencia media.",
            },
            {
              name: "usuarios.csv",
              label: "Resultados por usuario",
              detail:
                "Incluye: código, nombre, correo, DNI, estado, rol, cantidad respondida, selecciones y tokens utilizados.",
            },
            {
              name: "respuestas-detalle.csv",
              label: "Detalle por técnica (CSV)",
              detail:
                "Una fila por respuesta generada (brazo A/B/C). Incluye usuario, pipeline, preferida, Likert, RAGAS, tokens, tiempos, costos y texto completo.",
            },
            {
              name: "respuestas-detalle.txt",
              label: "Detalle por técnica (TXT)",
              detail:
                "Informe legible de todas las fichas A/B/C con las mismas métricas del CSV detallado.",
            },
            {
              name: "research.csv",
              label: "Research instances",
              detail:
                "Incluye: instancias del tablero BI (telemetría + RAGAS derivados) usadas en Auditoría BI.",
            },
            {
              name: "trazas.csv",
              label: "Trazas crudas",
              detail: "Incluye: volcado de trazas válidas del laboratorio (una fila por técnica × pregunta).",
            },
          ],
        },
      ],
    },
    {
      id: "logs",
      title: "Logs de auditoría (lab)",
      lead: "Bitácora lab_audit_log filtrada por ventana temporal (UTC). Columnas: actor, IP, user-agent, before/after y extra.",
      modules: [
        {
          id: "logs-ventanas",
          title: "Ventanas temporales",
          lead: "Descargá todos los eventos de auditoría del laboratorio dentro de la ventana elegida.",
          files: [
            {
              name: "logs-24h.csv",
              label: "Auditoría · 24 horas",
              detail: "Incluye: todos los eventos de lab_audit_log de las últimas 24 horas.",
            },
            {
              name: "logs-8h.csv",
              label: "Auditoría · 8 horas",
              detail: "Incluye: todos los eventos de lab_audit_log de las últimas 8 horas.",
            },
            {
              name: "logs-4h.csv",
              label: "Auditoría · 4 horas",
              detail: "Incluye: todos los eventos de lab_audit_log de las últimas 4 horas.",
            },
            {
              name: "logs-1h.csv",
              label: "Auditoría · 1 hora",
              detail: "Incluye: todos los eventos de lab_audit_log de la última hora.",
            },
            {
              name: "logs-20m.csv",
              label: "Auditoría · 20 minutos",
              detail: "Incluye: todos los eventos de lab_audit_log de los últimos 20 minutos.",
            },
            {
              name: "logs.csv",
              label: "Auditoría reciente (sin filtro)",
              detail: "Incluye: hasta 1000 eventos más recientes de lab_audit_log, sin recorte por tiempo.",
            },
          ],
        },
      ],
    },
    {
      id: "ops-logs",
      title: "Logs de infraestructura (ops)",
      lead: "Loki + host metrics. CSV con role/family/job_id/duration_ms. Preset errors_only=true para solo ERROR+WARN.",
      modules: [
        {
          id: "ops-ventanas",
          title: "Ventanas temporales (contenedores)",
          lead: "Descarga CSV consolidada del stack. Topes por ventana para no saturar el API.",
          files: [
            {
              name: "ops-logs-24h.csv",
              label: "Ops · 24 horas",
              detail: "Hasta 50k líneas. Incluye duration_ms, family, job_id, phase.",
            },
            {
              name: "ops-logs-8h.csv",
              label: "Ops · 8 horas",
              detail: "Hasta 40k líneas del stack ELMISIO-TESIS.",
            },
            {
              name: "ops-logs-4h.csv",
              label: "Ops · 4 horas",
              detail: "Hasta 30k líneas.",
            },
            {
              name: "ops-logs-1h.csv",
              label: "Ops · 1 hora",
              detail: "Hasta 20k líneas.",
            },
            {
              name: "ops-logs-20m.csv",
              label: "Ops · 20 minutos",
              detail: "Hasta 10k líneas — incidente reciente.",
            },
            {
              name: "ops-logs.csv",
              label: "Ops reciente (~1 h)",
              detail: "Ventana corta. Sumá errors_only=true desde Trazas.",
            },
          ],
        },
        {
          id: "host-pack",
          title: "Host + bitácora",
          lead: "Telemetría CPU/RAM y paquete zip para el corte de tesis.",
          files: [
            {
              name: "host-metrics-1h.csv",
              label: "Host metrics · 1 h",
              detail: "Samples Redis ring: load, mem, cpu/mem por contenedor, near_ceiling.",
            },
            {
              name: "host-metrics-20m.csv",
              label: "Host metrics · 20 m",
              detail: "Ventana corta alineada a ops-logs-20m.",
            },
            {
              name: "incidente.md",
              label: "Corte de incidente (Markdown)",
              detail: "Summary + top errores + timeline corr_id + snapshot CPU/RAM.",
            },
            {
              name: "bitacora-pack.zip",
              label: "Paquete bitácora",
              detail: "ops + audit + host-metrics + health + incidente.md.",
            },
          ],
        },
      ],
    },
  ];

  ngOnInit(): void {
    this.data.enter("exportacion");
    const cached = this.data.exportTables.snapshot();
    if (cached?.length) {
      this.tables.set(cached);
    }
    this.data.exportTables$().subscribe({
      next: (list) => this.tables.set(list),
      error: () => undefined,
    });
  }

  download(file: string): void {
    if (file.startsWith("ops-logs")) {
      this.lab.downloadExport(file, {
        service: this.opsService || "all",
        format: this.opsFormat || "full",
      });
      return;
    }
    if (file.startsWith("host-metrics") || file === "incidente.md" || file === "bitacora-pack.zip") {
      this.lab.downloadExport(file, {
        service: this.opsService || "all",
        hours: 1,
      });
      return;
    }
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
