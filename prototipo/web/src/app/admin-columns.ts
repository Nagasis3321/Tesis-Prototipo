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
      hint: "Política de reducción (method_id entre paréntesis).",
      get: (m) => methodLabel(m.methodId),
      // method_id queda en title vía hint del cell en data-table si hace falta
    },
    {
      id: "methodId",
      label: "ID",
      hint: "Identificador técnico de la política.",
      get: (m) => m.methodId,
      defaultVisible: false,
    },
    {
      id: "nResponses",
      label: "n",
      hint: "Respuestas: veces que esta técnica generó un brazo/respuesta válida.",
      get: (m) => m.nResponses,
      align: "right",
    },
    {
      id: "nSelections",
      label: "Wins",
      hint: "Selecciones: veces ganadora en la elección ciega.",
      get: (m) => m.nSelections,
      align: "right",
    },
    {
      id: "winRate",
      label: "Win %",
      hint: "Porcentaje de selecciones sobre el total de comparaciones válidas.",
      get: (m) => m.winRate,
      align: "right",
      format: (v) => pct(v as number | null),
    },
    {
      id: "utilidad",
      label: "Utilidad",
      group: "Likert 1–5",
      hint: "Media de utilidad en las evaluaciones Likert asociadas a esta técnica.",
      get: (m) => m.likertUtilidadMean,
      align: "right",
      format: (v) => (v == null ? "—" : Number(v).toFixed(2)),
    },
    {
      id: "completitud",
      label: "Complet.",
      group: "Likert 1–5",
      hint: "Media de completitud en las evaluaciones Likert asociadas a esta técnica.",
      get: (m) => m.likertCompletitudMean,
      align: "right",
      format: (v) => (v == null ? "—" : Number(v).toFixed(2)),
    },
    {
      id: "tokensCut",
      label: "↓ tok",
      hint: "Media de tokens recortados del contexto recuperado (por respuesta).",
      get: (m) => m.tokensCutMean ?? null,
      align: "right",
      format: (v) => tok(v as number | null),
    },
    {
      id: "latency",
      label: "Latencia",
      hint: "Latencia media de punta a punta (ms).",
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
