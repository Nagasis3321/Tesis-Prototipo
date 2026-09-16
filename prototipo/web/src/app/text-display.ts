export function displayAnswer(text: string): string {
  const raw = (text || "").replace(/\r\n/g, "\n");
  const stripped = raw.replace(/^\[echo:[^\]]+\]\s*/i, "").trim();
  const source = stripped || raw.trim();
  return sanitizeCitizenAnswer(source);
}

const FRAGMENTS =
  /^\s*No hay fragmentos de tr[aá]mites para armar una respuesta/i;
const RESPUESTA = /(?:^|\n)\s*Respuesta\s*:\s*/gi;
const BOLD = /\*\*([^*]+)\*\*/g;
const HEADING = /^#{1,6}\s+/;
const HR = /^\s*-{3,}\s*$/;
const TITLE_ONLY = /^[^.\n]{1,48}:\s*$/;
const CLOSER = /(?:\n+\s*)?¿Necesit[aá]s(?:\s+\S+){0,24}\?\s*$/i;
const COT =
  /^(?:\s*)(?:an[aá]lisis interno|clasificaci[oó]n\s*:|checklist|historial\s*:|contexto de documentos|consulta actual\s*:|banda\s*:|campo pedido\s*:|organismo dominante\s*:|tipo de consulta|antes de responder)\b/i;

const MISSING = "No figura en la información disponible.";

function sanitizeCitizenAnswer(text: string): string {
  const raw = (text || "").trim();
  if (!raw) {
    return "";
  }
  if (FRAGMENTS.test(raw)) {
    return MISSING;
  }

  let body = raw;
  const parts = body.split(RESPUESTA);
  if (parts.length > 1) {
    body = (parts[parts.length - 1] || "").trim();
  }

  const cleaned: string[] = [];
  for (const line of body.split("\n")) {
    let stripped = line.trim();
    if (HR.test(stripped) || COT.test(stripped)) {
      continue;
    }
    stripped = stripped.replace(HEADING, "");
    stripped = stripped.replace(BOLD, "$1").trim();
    if (TITLE_ONLY.test(stripped)) {
      continue;
    }
    cleaned.push(stripped);
  }

  while (cleaned.length && !cleaned[0]) {
    cleaned.shift();
  }
  while (cleaned.length && !cleaned[cleaned.length - 1]) {
    cleaned.pop();
  }

  const compact: string[] = [];
  let blank = false;
  for (const line of cleaned) {
    if (!line) {
      if (!blank) {
        compact.push("");
      }
      blank = true;
      continue;
    }
    compact.push(line);
    blank = false;
  }

  let out = compact.join("\n").trim().replace(CLOSER, "").trim();
  if (!out || COT.test(out)) {
    return MISSING;
  }
  return out;
}
