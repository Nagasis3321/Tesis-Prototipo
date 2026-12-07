export interface LabNavItem {
  path: string;
  label: string;
  kicker: string;
}

export const PARTICIPANT_NAV: LabNavItem[] = [
  { path: "/participante/ficha", label: "Registro", kicker: "Participante · 01" },
  { path: "/participante/chat", label: "Chat", kicker: "Participante · 02" },
  { path: "/participante/resumen", label: "Resumen", kicker: "Participante · 03" },
  { path: "/participante/feedback", label: "Cierre", kicker: "Participante · 04" },
];

export const ADMIN_NAV: LabNavItem[] = [
  { path: "/administracion/panel", label: "Panel", kicker: "Admin · 01" },
  { path: "/administracion/salud", label: "Salud", kicker: "Admin · Salud" },
  { path: "/administracion/usuarios", label: "Usuarios", kicker: "Admin · 02" },
  { path: "/administracion/banco", label: "Banco gold", kicker: "Admin · 03" },
  { path: "/administracion/trazas", label: "Trazas", kicker: "Admin · 04" },
  { path: "/administracion/contextos", label: "Contextos", kicker: "Admin · Contextos" },
  { path: "/administracion/analisis", label: "Análisis de datos", kicker: "Admin · 05" },
  { path: "/administracion/exportacion", label: "Exportación", kicker: "Admin · 06" },
  { path: "/administracion/hipotesis", label: "Auditoría BI", kicker: "Admin · 07" },
];
