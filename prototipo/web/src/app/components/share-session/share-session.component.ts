import { Component, Input, computed, inject, signal } from "@angular/core";
import {
  downloadJson,
  downloadSimplePdf,
  shareFiles,
  whatsappShareUrl,
} from "../../utils/table-export";
import { LabStore } from "../../lab.store";
import { ParticipantSessionStore, SessionTurn } from "../../participant-session.store";
import { displayAnswer } from "../../text-display";

export interface SharePayload {
  title: string;
  subtitle: string;
  stats: { label: string; value: string }[];
  turns: { question: string; choice: string; utilidad?: number; completitud?: number }[];
  footnote: string;
}

@Component({
  selector: "app-share-session",
  standalone: true,
  templateUrl: "./share-session.component.html",
  styleUrl: "./share-session.component.css",
})
export class ShareSessionComponent {
  private lab = inject(LabStore);
  private session = inject(ParticipantSessionStore);

  @Input() heading = "Compartir tu sesión";
  @Input() lead =
    "Generá una imagen o PDF con tus datos reales y actualizados, o mandalo por WhatsApp.";
  @Input() compact = false;

  protected readonly status = signal("");
  protected readonly busy = signal(false);

  protected readonly payload = computed((): SharePayload => {
    const person = this.lab.current();
    const turns = this.turns();
    const utilidad = mean(turns.map((t) => t.utilidad).filter((n): n is number => n != null));
    const completitud = mean(
      turns.map((t) => t.completitud).filter((n): n is number => n != null),
    );
    const name = [person?.firstName, person?.lastName].filter(Boolean).join(" ");
    return {
      title: "ElMisio · sesión de evaluación",
      subtitle: name || person?.code || "Participante",
      stats: [
        { label: "Consultas", value: String(turns.length) },
        { label: "Utilidad media", value: utilidad == null ? "—" : `${utilidad}/5` },
        { label: "Completitud media", value: completitud == null ? "—" : `${completitud}/5` },
        {
          label: "Protocolo",
          value: this.lab.state().protocol.version || "v1",
        },
      ],
      turns: turns.map((t) => ({
        question: t.question,
        choice: t.choice || "—",
        utilidad: t.utilidad,
        completitud: t.completitud,
      })),
      footnote: `Actualizado ${new Date().toLocaleString("es-AR")} · KB ${
        this.lab.state().protocol.kbFingerprint || "—"
      }`,
    };
  });

  protected readonly shareText = computed(() => {
    const p = this.payload();
    const lines = [
      `${p.title}`,
      p.subtitle,
      "",
      ...p.stats.map((s) => `${s.label}: ${s.value}`),
      "",
      ...p.turns.map(
        (t, i) =>
          `${i + 1}) ${t.question}\n   Opción ${t.choice}` +
          (t.utilidad && t.completitud ? ` · útil ${t.utilidad}/5 · completa ${t.completitud}/5` : ""),
      ),
      "",
      p.footnote,
      "",
      "Participé en la evaluación del prototipo ElMisio (TFC).",
    ];
    return lines.join("\n");
  });

  private turns(): SessionTurn[] {
    const live = this.session.turns();
    if (live.length) {
      return live;
    }
    const pid = this.lab.current()?.id;
    return this.lab
      .state()
      .traces.filter((row) => row.participantId === pid)
      .map((row) => ({
        question: row.query,
        answer: row.answer || "—",
        choice: row.compareChoice || "",
        methodId: row.methodId,
        conversationId: null,
        at: row.at,
        utilidad: row.likert?.utilidad,
        completitud: row.likert?.completitud,
      }));
  }

  downloadJsonSession(): void {
    const turns = this.turns().map((t) => ({
      question: t.question,
      answer: displayAnswer(t.answer),
      choice: t.choice,
      utilidad: t.utilidad ?? null,
      completitud: t.completitud ?? null,
      at: t.at,
    }));
    downloadJson(`elmisio-sesion-${stamp()}.json`, {
      ...this.payload(),
      turns,
    });
    this.status.set("JSON descargado.");
  }

  downloadPdf(): void {
    const p = this.payload();
    const lines = [
      p.subtitle,
      p.footnote,
      "",
      ...p.stats.map((s) => `${s.label}: ${s.value}`),
      "",
      ...p.turns.map(
        (t, i) =>
          `${i + 1}. ${t.question} | Opcion ${t.choice}` +
          (t.utilidad && t.completitud ? ` | util ${t.utilidad}/5 completa ${t.completitud}/5` : ""),
      ),
    ];
    downloadSimplePdf(`elmisio-sesion-${stamp()}.pdf`, p.title, lines);
    this.status.set("PDF listo. Podés adjuntarlo en WhatsApp o subirlo a Stories.");
  }

  async downloadPng(): Promise<void> {
    this.busy.set(true);
    try {
      const blob = await this.renderCardPng();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `elmisio-sesion-${stamp()}.png`;
      a.click();
      URL.revokeObjectURL(url);
      this.status.set("Imagen descargada (formato Stories / feed).");
    } catch {
      this.status.set("No se pudo generar la imagen.");
    }
    this.busy.set(false);
  }

  openWhatsApp(): void {
    window.open(whatsappShareUrl(this.shareText()), "_blank", "noopener,noreferrer");
    this.status.set("Se abrió WhatsApp. Si querés, adjuntá el PDF o la imagen descargada.");
  }

  async shareNative(): Promise<void> {
    this.busy.set(true);
    try {
      const png = await this.renderCardPng();
      const file = new File([png], `elmisio-sesion-${stamp()}.png`, { type: "image/png" });
      const result = await shareFiles({
        title: "ElMisio · mi sesión",
        text: this.shareText(),
        files: [file],
      });
      if (result === "shared") {
        this.status.set("Compartido.");
      } else if (result === "copied") {
        this.status.set("Texto copiado al portapapeles.");
      } else {
        this.status.set("Se abrió el enlace de WhatsApp.");
      }
    } catch {
      this.status.set("No se pudo compartir desde este navegador.");
    }
    this.busy.set(false);
  }

  private renderCardPng(): Promise<Blob> {
    const p = this.payload();
    const w = 1080;
    const h = 1350;
    const canvas = document.createElement("canvas");
    canvas.width = w;
    canvas.height = h;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      return Promise.reject(new Error("canvas"));
    }
    ctx.fillStyle = "#121212";
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = "#14181f";
    ctx.fillRect(0, 0, w, 220);
    ctx.fillStyle = "#6cb6ff";
    ctx.fillRect(0, 220, w, 8);

    ctx.fillStyle = "#8e8ea0";
    ctx.font = "28px Segoe UI, system-ui, sans-serif";
    ctx.fillText("ELMISIO · PROTOTIPO", 64, 90);
    ctx.fillStyle = "#ececec";
    ctx.font = "bold 52px Segoe UI, system-ui, sans-serif";
    wrapText(ctx, p.title, 64, 160, w - 128, 58);
    ctx.fillStyle = "#b4b4b4";
    ctx.font = "32px Segoe UI, system-ui, sans-serif";
    ctx.fillText(p.subtitle, 64, 280);

    let x = 64;
    const boxW = (w - 64 * 2 - 24 * 3) / 4;
    p.stats.forEach((s, i) => {
      const bx = x + i * (boxW + 24);
      ctx.fillStyle = "#1a1a1a";
      roundRect(ctx, bx, 330, boxW, 140, 16);
      ctx.fill();
      ctx.fillStyle = "#8e8ea0";
      ctx.font = "22px Segoe UI, system-ui, sans-serif";
      ctx.fillText(s.label.toUpperCase(), bx + 20, 375);
      ctx.fillStyle = "#6cb6ff";
      ctx.font = "bold 40px Segoe UI, system-ui, sans-serif";
      ctx.fillText(s.value, bx + 20, 430);
    });

    let y = 520;
    ctx.fillStyle = "#ececec";
    ctx.font = "bold 30px Segoe UI, system-ui, sans-serif";
    ctx.fillText("Consultas de la sesión", 64, y);
    y += 40;
    for (let i = 0; i < Math.min(p.turns.length, 5); i++) {
      const t = p.turns[i];
      ctx.fillStyle = "#1a1a1a";
      roundRect(ctx, 64, y, w - 128, 110, 14);
      ctx.fill();
      ctx.fillStyle = "#6cb6ff";
      ctx.font = "bold 22px Segoe UI, system-ui, sans-serif";
      ctx.fillText(`Opción ${t.choice}`, 88, y + 36);
      ctx.fillStyle = "#ececec";
      ctx.font = "26px Segoe UI, system-ui, sans-serif";
      wrapText(ctx, t.question, 88, y + 72, w - 200, 30);
      y += 128;
    }

    ctx.fillStyle = "#8e8ea0";
    ctx.font = "24px Segoe UI, system-ui, sans-serif";
    wrapText(ctx, p.footnote, 64, h - 80, w - 128, 30);

    return new Promise((resolve, reject) => {
      canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("blob"))), "image/png");
    });
  }
}

function mean(xs: number[]): number | null {
  if (!xs.length) {
    return null;
  }
  return Math.round((xs.reduce((a, b) => a + b, 0) / xs.length) * 10) / 10;
}

function stamp(): string {
  return new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
}

function wrapText(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  maxWidth: number,
  lineHeight: number,
): void {
  const words = text.split(/\s+/);
  let line = "";
  let yy = y;
  for (const word of words) {
    const test = line ? `${line} ${word}` : word;
    if (ctx.measureText(test).width > maxWidth && line) {
      ctx.fillText(line, x, yy);
      line = word;
      yy += lineHeight;
    } else {
      line = test;
    }
  }
  if (line) {
    ctx.fillText(line, x, yy);
  }
}

function roundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
): void {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
