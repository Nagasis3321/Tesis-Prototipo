/** Catálogo de pasos + armado adaptativo según lo visible en el DOM. */

export type TourViewId = "ficha" | "chat" | "modal" | "resumen" | "feedback";

export type TourStepDef = {
  /** Coincide con [data-tour] en el markup. */
  target: string;
  title: string;
  body: string;
  action: string;
};

export const TOUR_VIEW_LABEL: Record<TourViewId, string> = {
  ficha: "Registro",
  chat: "Chat",
  modal: "3 respuestas",
  resumen: "Resumen",
  feedback: "Cierre",
};

/** Definiciones por ancla. Solo entran al tour si el nodo está visible. */
export const TOUR_CATALOG: Record<string, TourStepDef> = {
  progress: {
    target: "progress",
    title: "Barra de progreso",
    body: "Aquí puede ver en qué etapa de la evaluación se encuentra: Registro, Chat, Resumen y Cierre. Cuando un paso esté habilitado, también podrá volver desde esta barra.",
    action: "",
  },
  remember: {
    target: "remember",
    title: "Continuar evaluación",
    body: "Si ya se registró anteriormente en este dispositivo, puede recuperar su ficha desde aquí.",
    action: "",
  },
  form: {
    target: "form",
    title: "Formulario de registro",
    body: "Complete sus datos personales y su perfil breve. Deslice hacia abajo para revisar todos los campos obligatorios.",
    action: "",
  },
  cta: {
    target: "cta",
    title: "Confirmar registro y continuar",
    body: "Cuando haya completado todos los campos, presione este botón para avanzar a las 10 consultas de la evaluación.",
    action: "",
  },
  counter: {
    target: "counter",
    title: "Progreso de consultas",
    body: "Muestra cuántas de las 10 consultas asignadas completó. Al llegar a 10 se habilita el paso al resumen.",
    action: "",
  },
  assigning: {
    target: "assigning",
    title: "Preparando consultas",
    body: "El sistema está preparando su bloque de 10 preguntas. En un momento aparecerá la primera.",
    action: "",
  },
  guide: {
    target: "guide",
    title: "Consulta asignada",
    body: "Esta es la pregunta asignada para este turno (10 en total). Al enviarla, podrá comparar tres respuestas a ciegas y elegir la más útil.",
    action: "",
  },
  retry: {
    target: "retry",
    title: "Reintentar respuestas",
    body: "Las tres opciones no llegaron correctamente. Presione Reintentar sin enviar otra consulta.",
    action: "",
  },
  unlocked: {
    target: "unlocked",
    title: "Consultas completadas",
    body: "Ya completó las 10 consultas asignadas. Puede realizar preguntas propias, usar las sugeridas o continuar al resumen.",
    action: "",
  },
  extras: {
    target: "extras",
    title: "Consultas sugeridas",
    body: "Atajos opcionales para seguir comparando respuestas después de las 10 consultas obligatorias.",
    action: "",
  },
  "helper-topics": {
    target: "helper-topics",
    title: "Temas disponibles",
    body: "Abre el mosaico de trámites y organismos sobre los que puede consultar.",
    action: "",
  },
  "helper-bank": {
    target: "helper-bank",
    title: "Consultas sugeridas",
    body: "Abre el listado de preguntas listas para usar si prefiere no redactar una consulta desde cero.",
    action: "",
  },
  "composer-draft": {
    target: "composer-draft",
    title: "Cuadro de consulta",
    body: "Escriba aquí su propia consulta sobre trámites de Misiones y luego presione Enviar.",
    action: "",
  },
  "composer-send": {
    target: "composer-send",
    title: "Enviar consulta",
    body: "Presione este botón para enviar la consulta que redactó en el cuadro de texto.",
    action: "",
  },
  review: {
    target: "review",
    title: "Revisar elección",
    body: "Puede volver a abrir las tres respuestas de esta consulta para modificar su elección o sus valoraciones.",
    action: "",
  },
  options: {
    target: "options",
    title: "Tres respuestas",
    body: "Cada opción utiliza una técnica distinta a ciegas. Lea las tres con atención y seleccione la que le resulte más útil (A, B o C).",
    action: "",
  },
  scales: {
    target: "scales",
    title: "Utilidad y completitud",
    body: "Luego de elegir una opción, califique del 1 al 5 qué tan útil le resultó y qué tan completa está en requisitos, lugar y horario.",
    action: "",
  },
  confirm: {
    target: "confirm",
    title: "Confirmar y continuar",
    body: "Al confirmar se guarda su elección y suma una consulta para completar las 10 de la sesión.",
    action: "",
  },
  picker: {
    target: "picker",
    title: "Consultas realizadas",
    body: "Desplácese entre las consultas de su sesión para revisar el detalle de cada una.",
    action: "",
  },
  detail: {
    target: "detail",
    title: "Comparativa de opciones",
    body: "Aquí puede comparar calidad (RAGAS), recorte de tokens y tiempos de las tres opciones, abrir la ficha técnica o consultar la respuesta completa.",
    action: "",
  },
  "resumen-cta": {
    target: "cta",
    title: "Ir al cierre",
    body: "Cuando haya terminado de revisar el resumen, presione este botón para pasar a la valoración final.",
    action: "",
  },
  scale: {
    target: "scale",
    title: "Utilidad general",
    body: "Seleccione del 1 al 5 qué tan útil le resultó el asistente en toda la sesión.",
    action: "",
  },
  fields: {
    target: "fields",
    title: "Observaciones finales",
    body: "Si lo desea, puede indicar si detectó errores, información faltante o dejar comentarios adicionales.",
    action: "",
  },
  results: {
    target: "results",
    title: "Resultados del estudio",
    body: "Aquí puede consultar las métricas globales del estudio y el resumen de su sesión.",
    action: "",
  },
  finish: {
    target: "finish",
    title: "Finalizar evaluación",
    body: "Presione este botón al pie del formulario para registrar su valoración y ver los resultados del estudio.",
    action: "",
  },
};

const FICHA_ORDER = ["progress", "remember", "form", "cta"];
const CHAT_ORDER = [
  "progress",
  "counter",
  "assigning",
  "guide",
  "retry",
  "review",
  "helper-topics",
  "helper-bank",
  "composer-draft",
  "composer-send",
  "unlocked",
  "extras",
  "options",
  "scales",
  "confirm",
];
const MODAL_ORDER = ["options", "scales", "confirm"];
const RESUMEN_ORDER = ["progress", "picker", "detail", "resumen-cta"];
const FEEDBACK_ORDER = ["progress", "scale", "fields", "results", "finish"];

const ORDER_BY_VIEW: Record<TourViewId, string[]> = {
  ficha: FICHA_ORDER,
  chat: CHAT_ORDER,
  modal: MODAL_ORDER,
  resumen: RESUMEN_ORDER,
  feedback: FEEDBACK_ORDER,
};

/** ¿El ancla existe y tiene tamaño en pantalla (aunque esté parcialmente fuera)? */
export function isTourTargetPresent(target: string): boolean {
  if (typeof document === "undefined") {
    return false;
  }
  const el = document.querySelector(`[data-tour="${target}"]`) as HTMLElement | null;
  if (!el) {
    return false;
  }
  const style = getComputedStyle(el);
  if (style.display === "none" || style.visibility === "hidden") {
    return false;
  }
  const r = el.getBoundingClientRect();
  return r.width >= 2 && r.height >= 2;
}

/**
 * Arma el tour con lo que hay ahora en pantalla.
 * No inventa pasos para controles ocultos (p. ej. modal si aún no preguntaste).
 */
export function buildAdaptiveTourSteps(hint: TourViewId = "chat"): TourStepDef[] {
  const order = [...(ORDER_BY_VIEW[hint] || CHAT_ORDER)];
  // Si el modal está abierto aunque el hint sea chat, aseguramos sus pasos al final.
  if (hint === "chat" && isTourTargetPresent("options")) {
    for (const id of MODAL_ORDER) {
      if (!order.includes(id)) {
        order.push(id);
      }
    }
  }
  const out: TourStepDef[] = [];
  const seen = new Set<string>();
  for (const id of order) {
    if (seen.has(id)) {
      continue;
    }
    const def = TOUR_CATALOG[id];
    if (!def) {
      continue;
    }
    if (!isTourTargetPresent(def.target)) {
      continue;
    }
    seen.add(id);
    out.push(def);
  }
  // Fallback mínimo si no hay nada (pantalla rara): progreso si existe.
  if (!out.length && isTourTargetPresent("progress")) {
    out.push(TOUR_CATALOG.progress);
  }
  return out;
}

/** @deprecated Preferí buildAdaptiveTourSteps; se mantiene por compat de imports. */
export const TOUR_STEPS: Record<TourViewId, TourStepDef[]> = {
  ficha: FICHA_ORDER.map((id) => TOUR_CATALOG[id]),
  chat: CHAT_ORDER.map((id) => TOUR_CATALOG[id]),
  modal: MODAL_ORDER.map((id) => TOUR_CATALOG[id]),
  resumen: RESUMEN_ORDER.map((id) => TOUR_CATALOG[id]),
  feedback: FEEDBACK_ORDER.map((id) => TOUR_CATALOG[id]),
};
