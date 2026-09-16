export interface LabNavItem {
  path: string;
  label: string;
  kicker: string;
}

export const PARTICIPANT_NAV: LabNavItem[] = [
  { path: "/participante/consentimiento", label: "Consentimiento", kicker: "Participante · 01" },
  { path: "/participante/ficha", label: "Tus datos", kicker: "Participante · 02" },
  { path: "/participante/chat", label: "Chat", kicker: "Participante · 03" },
  { path: "/participante/resumen", label: "Resumen", kicker: "Participante · 04" },
  { path: "/participante/feedback", label: "Cierre", kicker: "Participante · 05" },
];

export const ADMIN_NAV: LabNavItem[] = [
  { path: "/administracion/panel", label: "Panel", kicker: "Admin · 01" },
  { path: "/administracion/usuarios", label: "Usuarios", kicker: "Admin · 02" },
  { path: "/administracion/muestreo", label: "Muestreo", kicker: "Admin · 03" },
  { path: "/administracion/banco", label: "Banco gold", kicker: "Admin · 04" },
  { path: "/administracion/trazas", label: "Trazas", kicker: "Admin · 05" },
  { path: "/administracion/resultados", label: "Resultados", kicker: "Admin · 06" },
  { path: "/administracion/tablas", label: "Tablas", kicker: "Admin · 07" },
  { path: "/administracion/exportacion", label: "Exportación", kicker: "Admin · 08" },
  { path: "/administracion/hipotesis", label: "Auditoría BI", kicker: "Admin · 09" },
];
