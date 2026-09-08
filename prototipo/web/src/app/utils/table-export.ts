/** Export helpers for admin tables and participant share cards (no npm PDF deps). */

export type ExportCell = string | number | boolean | null | undefined;

export function downloadBlob(filename: string, blob: Blob): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function downloadText(filename: string, text: string, mime: string): void {
  downloadBlob(filename, new Blob([text], { type: mime }));
}

export function toCsv(headers: string[], rows: ExportCell[][]): string {
  const esc = (v: ExportCell): string => {
    const s = v == null ? "" : String(v);
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return [headers.map(esc).join(","), ...rows.map((r) => r.map(esc).join(","))].join("\n");
}

export function downloadCsv(filename: string, headers: string[], rows: ExportCell[][]): void {
  downloadText(filename, toCsv(headers, rows), "text/csv;charset=utf-8");
}

export function downloadJson(filename: string, data: unknown): void {
  downloadText(filename, JSON.stringify(data, null, 2), "application/json;charset=utf-8");
}

/** Minimal single-page PDF (Helvetica, Latin-1-ish sanitize). */
export function downloadSimplePdf(filename: string, title: string, lines: string[]): void {
  const sanitize = (s: string) =>
    s
      .replace(/[^\x20-\x7EáéíóúñÁÉÍÓÚÑüÜ¿¡°]/g, "?")
      .replace(/[áàä]/g, "a")
      .replace(/[éèë]/g, "e")
      .replace(/[íìï]/g, "i")
      .replace(/[óòö]/g, "o")
      .replace(/[úùü]/g, "u")
      .replace(/[ñ]/g, "n")
      .replace(/[ÁÀÄ]/g, "A")
      .replace(/[ÉÈË]/g, "E")
      .replace(/[ÍÌÏ]/g, "I")
      .replace(/[ÓÒÖ]/g, "O")
      .replace(/[ÚÙÜ]/g, "U")
      .replace(/[Ñ]/g, "N")
      .replace(/[¿¡°]/g, "?");

  const contentLines = [sanitize(title), "", ...lines.map(sanitize)].slice(0, 48);
  let y = 780;
  const ops: string[] = ["BT", "/F1 12 Tf", "50 800 Td", "16 TL"];
  for (const line of contentLines) {
    const safe = line.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
    ops.push(`(${safe}) Tj`, "T*");
    y -= 16;
    if (y < 50) {
      break;
    }
  }
  ops.push("ET");
  const stream = ops.join("\n");
  const objects: string[] = [];
  objects.push("1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n");
  objects.push("2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n");
  objects.push(
    "3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n",
  );
  objects.push(`4 0 obj<< /Length ${stream.length} >>stream\n${stream}\nendstream\nendobj\n`);
  objects.push("5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n");

  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  for (const obj of objects) {
    offsets.push(pdf.length);
    pdf += obj;
  }
  const xref = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n`;
  pdf += "0000000000 65535 f \n";
  for (let i = 1; i < offsets.length; i++) {
    pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`;
  downloadBlob(filename, new Blob([pdf], { type: "application/pdf" }));
}

export function openPrintHtml(title: string, bodyHtml: string): void {
  const w = window.open("", "_blank", "noopener,noreferrer,width=900,height=700");
  if (!w) {
    return;
  }
  w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${title}</title>
<style>
  body{font-family:Segoe UI,system-ui,sans-serif;color:#111;padding:1.5rem;line-height:1.45}
  h1{font-size:1.25rem;margin:0 0 .75rem}
  table{width:100%;border-collapse:collapse;font-size:12px}
  th,td{border-bottom:1px solid #ccc;padding:.4rem;text-align:left;vertical-align:top}
  th{color:#555;text-transform:uppercase;font-size:10px;letter-spacing:.04em}
  .meta{color:#555;font-size:.9rem;margin-bottom:1rem}
  @media print{button{display:none}}
</style></head><body>
<h1>${title}</h1>
${bodyHtml}
<p><button onclick="window.print()">Imprimir / guardar PDF</button></p>
</body></html>`);
  w.document.close();
}

export function whatsappShareUrl(text: string): string {
  return `https://wa.me/?text=${encodeURIComponent(text)}`;
}

export async function shareFiles(opts: {
  title: string;
  text: string;
  files?: File[];
}): Promise<"shared" | "copied" | "opened" | "failed"> {
  const nav = navigator as Navigator & {
    share?: (data: ShareData) => Promise<void>;
    canShare?: (data: ShareData) => boolean;
  };
  try {
    if (nav.share) {
      const data: ShareData = { title: opts.title, text: opts.text };
      if (opts.files?.length && (!nav.canShare || nav.canShare({ files: opts.files }))) {
        data.files = opts.files;
      }
      await nav.share(data);
      return "shared";
    }
  } catch {
    /* fall through */
  }
  try {
    await navigator.clipboard.writeText(opts.text);
    return "copied";
  } catch {
    window.open(whatsappShareUrl(opts.text), "_blank", "noopener,noreferrer");
    return "opened";
  }
}
