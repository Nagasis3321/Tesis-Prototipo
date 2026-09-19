import { DataTableColumn } from "./components/data-table/data-table.types";
import { MethodStat } from "./lab.types";
import { methodLabel } from "./method-label";

function pct(n: number | null | undefined): string {
  return n == null ? "—" : `${Math.round(Number(n) * 100)} %`;
}

function ms(n: number | null | undefined): string {
  return n == null || Number.isNaN(Number(n)) ? "—" : `${Math.round(Number(n))} ms`;
}

function tok(n: number | null | undefined): string {
  return n == null || Number.isNaN(Number(n)) ? "—" : `${Math.round(Number(n))} tok`;
}

function usd(n: number | null | undefined, digits = 4): string {
  if (n == null || Number.isNaN(Number(n))) {
    return "—";
  }
  return `USD ${Number(n).toFixed(digits)}`;
}

export function techniqueResultColumns(): DataTableColumn<MethodStat>[] {
  return [
    {
      id: "method",
      label: "Técnica",
      hint: "Política de reducción de contexto. Identity es el control sin recorte.",
      get: (m) => `${methodLabel(m.methodId)} (${m.methodId})`,
    },
    {
      id: "nResponses",
      label: "Respuestas",
      hint: "Veces que esta técnica se usó para reducir el contexto en una comparación.",
      get: (m) => m.nResponses,
      align: "right",
    },
    {
      id: "nSelections",
      label: "Selecciones",
      hint: "Veces que un participante eligió esta técnica como ganadora.",
      get: (m) => m.nSelections,
      align: "right",
    },
    {
      id: "winRate",
      label: "Win-rate (%)",
      hint: "Porcentaje de selecciones sobre el total de comparaciones válidas.",
      get: (m) => m.winRate,
      align: "right",
      format: (v) => pct(v as number | null),
    },
    {
      id: "utilidad",
      label: "Utilidad",
      group: "Likert (1–5)",
      hint: "Promedio de utilidad Likert cuando esta técnica fue la seleccionada.",
      get: (m) => m.likertUtilidadMean,
      align: "right",
      format: (v) => (v == null ? "—" : Number(v).toFixed(2)),
    },
    {
      id: "completitud",
      label: "Completitud",
      group: "Likert (1–5)",
      hint: "Promedio de completitud Likert cuando esta técnica fue la seleccionada.",
      get: (m) => m.likertCompletitudMean,
      align: "right",
      format: (v) => (v == null ? "—" : Number(v).toFixed(2)),
    },
    {
      id: "tokensCut",
      label: "Tokens reducidos (tok)",
      hint: "Suma de tokens recortados del contexto por esta técnica.",
      get: (m) => m.tokensCutTotal ?? m.tokensCutMean ?? null,
      align: "right",
      format: (v) => tok(v as number | null),
    },
    {
      id: "latency",
      label: "Latencia (ms)",
      hint: "Tiempo medio de punta a punta hasta la respuesta.",
      get: (m) => m.latencyMean,
      align: "right",
      format: (v) => ms(v as number | null),
    },
  ];
}

export function techniquePanelColumns(): DataTableColumn<MethodStat>[] {
  return [
    {
      id: "method",
      label: "Técnica",
      hint: "Nombre legible y method_id de la política de compresión.",
      get: (m) => `${methodLabel(m.methodId)} (${m.methodId})`,
    },
    {
      id: "nResponses",
      label: "Respuestas (n)",
      hint: "Cantidad de respuestas válidas generadas con esta técnica.",
      get: (m) => m.nResponses,
      align: "right",
    },
    {
      id: "nSelections",
      label: "Selecciones (n)",
      hint: "Veces que esta técnica ganó la elección ciega A/B/C.",
      get: (m) => m.nSelections,
      align: "right",
    },
    {
      id: "tokensIn",
      label: "Tokens in (tok)",
      hint: "Tokens de prompt enviados al modelo, acumulados.",
      get: (m) => m.tokensInTotal,
      align: "right",
      format: (v) => tok(v as number | null),
    },
    {
      id: "tokensOut",
      label: "Tokens out (tok)",
      hint: "Tokens de completion generados, acumulados.",
      get: (m) => m.tokensOutTotal,
      align: "right",
      format: (v) => tok(v as number | null),
    },
    {
      id: "reduceMs",
      label: "Tiempo reducción (ms)",
      hint: "Media del tiempo local de compresión (reduce_ms).",
      get: (m) => m.reduceMsMean ?? null,
      align: "right",
      format: (v) => ms(v as number | null),
    },
    {
      id: "latency",
      label: "Latencia total (ms)",
      hint: "Media de latencia de punta a punta.",
      get: (m) => m.latencyMean,
      align: "right",
      format: (v) => ms(v as number | null),
    },
    {
      id: "tokensCut",
      label: "Cantidad reducida (tok)",
      hint: "Tokens recortados del contexto recuperado (media por respuesta).",
      get: (m) => m.tokensCutMean ?? m.tokensCutTotal ?? null,
      align: "right",
      format: (v) => tok(v as number | null),
    },
    {
      id: "costReduced",
      label: "Costo reducido (USD)",
      hint: "Costo estimado Claude con el contexto ya comprimido.",
      get: (m) => m.costClaudeUsdMean ?? m.costClaudeUsdTotal ?? null,
      align: "right",
      format: (v) => usd(v as number | null),
    },
    {
      id: "costFull",
      label: "Costo sin reducir (USD)",
      hint: "Costo estimado si se hubiera enviado el contexto completo (control identity o tokens recibidos).",
      get: (m) => m.costFullUsdMean ?? m.costFullUsdTotal ?? null,
      align: "right",
      format: (v) => usd(v as number | null),
    },
  ];
}
