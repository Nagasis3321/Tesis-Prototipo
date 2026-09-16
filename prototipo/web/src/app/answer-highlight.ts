import { displayAnswer } from "./text-display";

export type RichKind = "plain" | "mark" | "num" | "org" | "strong";

export interface RichToken {
  text: string;
  kind: RichKind;
}

export interface RichBlock {
  type: "p" | "li";
  tokens: RichToken[];
}

const TOKEN =
  /(\*\*[^*]+\*\*|\b(?:RENAPER|ANSES|DNI|CUIL|IMUSA|Municipalidad|Hospital|Registro Civil|Mi ANSES)\b|\b\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?\b|\b\d{1,2}(?::\d{2})\s*(?:hs|h|horas)?\b|\b\d{1,2}\s*(?:hs|horas)\b|\b\d{1,2}\s*(?:a|hasta)\s*\d{1,2}(?::\d{2})?\s*(?:hs|h|horas)?\b|\b(?:requisitos?|turno|horarios?|certificado|inscripci[oó]n|boleto|licencia|documentaci[oó]n|sedes?|plazos?)\b|\b\$\s?\d[\d.]*)/gi;

const FACT_TOKEN =
  /(\b(?:RENAPER|ANSES|DNI|CUIL|IMUSA|Municipalidad|Hospital|Registro Civil|Mi ANSES)\b|\b\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?\b|\b\d{1,2}(?::\d{2})\s*(?:hs|h|horas)?\b|\b\d{1,2}\s*(?:hs|horas)\b|\b\d{1,2}\s*(?:a|hasta)\s*\d{1,2}(?::\d{2})?\s*(?:hs|h|horas)?\b|\b\$\s?\d[\d.]*)/gi;

export function parseAnswer(raw: string): RichBlock[] {
  const text = displayAnswer(raw);
  if (!text) {
    return [];
  }
  const lines = text.split(/\n+/);
  const blocks: RichBlock[] = [];
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) {
      continue;
    }
    const bullet = /^[-*•]\s+/.test(trimmed) || /^\d+[.)]\s+/.test(trimmed);
    const heading = /^#{1,6}\s+/.test(trimmed);
    const body = trimmed
      .replace(/^[-*•]\s+/, "")
      .replace(/^\d+[.)]\s+/, "")
      .replace(/^#{1,6}\s+/, "");
    const tokens = tokenize(body);
    if (heading && tokens.length) {
      tokens.forEach((tok) => {
        if (tok.kind === "plain") {
          tok.kind = "strong";
        }
      });
    }
    blocks.push({ type: bullet ? "li" : "p", tokens });
  }
  return blocks;
}

export function extractFacts(raw: string, limit = 4): string[] {
  const text = displayAnswer(raw);
  const found: string[] = [];
  FACT_TOKEN.lastIndex = 0;
  let match = FACT_TOKEN.exec(text);
  while (match && found.length < limit) {
    const clean = unwrapBold(match[0]).replace(/\s+/g, " ").trim();
    const skip = /^\*{0,2}\d{1,2}\*{0,2}$/.test(clean);
    if (clean && !skip && !found.some((item) => item.toLowerCase() === clean.toLowerCase())) {
      found.push(clean);
    }
    match = FACT_TOKEN.exec(text);
  }
  return found.slice(0, limit);
}

function tokenize(text: string): RichToken[] {
  const parts = text.split(TOKEN).filter((part) => part !== undefined && part !== "");
  return parts.map((part) => ({ text: unwrapBold(part), kind: kindOf(part) }));
}

function unwrapBold(part: string): string {
  const match = /^\*\*([^*]+)\*\*$/.exec(part);
  return match ? match[1] : part;
}

function kindOf(part: string): RichKind {
  if (/^\*\*[^*]+\*\*$/.test(part)) {
    return "strong";
  }
  if (/\b(?:RENAPER|ANSES|DNI|CUIL|IMUSA|Municipalidad|Hospital|Registro Civil|Mi ANSES)\b/i.test(part)) {
    return "org";
  }
  if (
    /\d{1,2}[./-]\d{1,2}/.test(part) ||
    /\d{1,2}(?::\d{2})/.test(part) ||
    /\d\s*(?:hs|horas)/i.test(part) ||
    /\d\s*(?:a|hasta)\s*\d/.test(part) ||
    /\$\s?\d/.test(part)
  ) {
    return "num";
  }
  if (/\b(?:requisitos?|turno|horarios?|certificado|inscripci[oó]n|boleto|licencia|documentaci[oó]n|sedes?|plazos?)\b/i.test(part)) {
    return "mark";
  }
  return "plain";
}
