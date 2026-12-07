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
    title: "Tu recorrido",
    body: "Son cuatro pasos: Registro, Chat, Resumen y Cierre. Esta barra te dice dónde estás y qué falta.",
    action: "Usala para orientarte; si un paso está habilitado, también podés volver.",
  },
  remember: {
    target: "remember",
    title: "¿Ya participaste?",
    body: "Si ya te registraste antes en este dispositivo, recuperá tu ficha acá sin cargar todo de nuevo.",
    action: "Solo si ya viniste. Si es la primera vez, seguí con el formulario.",
  },
  form: {
    target: "form",
    title: "Completá tus datos",
    body: "Nombre, apellido, correo, DNI y el perfil. El formulario es largo: desplazá para ver todos los campos.",
    action: "Desplazá y completá lo obligatorio.",
  },
  cta: {
    target: "cta",
    title: "Registrar e ir al chat",
    body: "Con la ficha lista, este botón te lleva a las 10 consultas de la prueba.",
    action: "Tocá «Registrar e ir al chat».",
  },
  counter: {
    target: "counter",
    title: "Progreso de consultas",
    body: "Llevás la cuenta de las 10 consultas asignadas. Cada elección confirmada suma una.",
    action: "Apuntá a completar las 10 para desbloquear el resumen.",
  },
  assigning: {
    target: "assigning",
    title: "Preparando tus consultas",
    body: "El sistema está armando tu bloque de 10 preguntas. En un momento aparece la primera.",
    action: "Esperá un instante; no hace falta tocar nada todavía.",
  },
  guide: {
    target: "guide",
    title: "Consulta asignada",
    body: "Esta es la pregunta que te toca ahora. Podés mandarla tal cual con el botón grande. Todavía no hace falta escribir abajo.",
    action: "Tocá el botón con el texto de la consulta para enviarla.",
  },
  retry: {
    target: "retry",
    title: "Reintentar respuestas",
    body: "Las tres opciones no llegaron. No mandes otra consulta: reintentá esta.",
    action: "Tocá «Reintentar».",
  },
  unlocked: {
    target: "unlocked",
    title: "Ya cumpliste las 10",
    body: "Completaste el bloque asignado. Podés seguir preguntando por gusto o pasar al resumen.",
    action: "Escribí una propia, usá sugerencias, o andá al resumen cuando quieras.",
  },
  extras: {
    target: "extras",
    title: "Consultas sugeridas extra",
    body: "Atajos para seguir comparando técnicas después de las 10 obligatorias.",
    action: "Tocá una si querés probar otra pregunta.",
  },
  "helper-topics": {
    target: "helper-topics",
    title: "Temas por los que podés preguntar",
    body: "Abre el mosaico de temas (trámites / organismos). Sirve para explorar de qué se puede hablar.",
    action: "Tocá «Temas por los que podés preguntar».",
  },
  "helper-bank": {
    target: "helper-bank",
    title: "Consultas que podés hacer",
    body: "Abre el banco de preguntas listas, incluidas las 10 asignadas. Útil si no querés inventar el texto.",
    action: "Tocá «Consultas que podés hacer».",
  },
  "composer-draft": {
    target: "composer-draft",
    title: "Caja de pregunta",
    body: "Acá escribís tu propia consulta cuando está habilitada. Si dice «Usá el botón de la consulta asignada», primero mandá la asignada de arriba.",
    action: "Leé el placeholder: te dice si podés escribir o debés usar la asignada.",
  },
  "composer-send": {
    target: "composer-send",
    title: "Enviar",
    body: "Manda lo que escribiste en la caja. Queda deshabilitado mientras debés usar la consulta asignada o si el texto está vacío.",
    action: "Cuando puedas escribir, redactá y tocá «Enviar».",
  },
  review: {
    target: "review",
    title: "Revisar una elección",
    body: "Ya contestaste esta consulta. Podés reabrir las tres opciones y cambiar la elección o las notas.",
    action: "Tocá el mensaje o «Cambiar elección».",
  },
  options: {
    target: "options",
    title: "Tres respuestas",
    body: "Cada opción usa una técnica distinta, pero no te la mostramos: elegí a ciegas. Leélas con calma y quedate con la que más te sirva para el trámite.",
    action: "Seleccioná A, B o C.",
  },
  scales: {
    target: "scales",
    title: "Utilidad y completitud",
    body: "Después de elegir, marcá del 1 al 5. Utilidad: 1 poco → 5 mucho para el trámite. Completitud: 1 falta → 5 trae requisitos, lugar y horario. No hay respuesta correcta.",
    action: "Marcá ambas escalas.",
  },
  confirm: {
    target: "confirm",
    title: "Confirmar respuesta",
    body: "Recién al confirmar se guarda el turno y cuenta para las 10.",
    action: "Tocá «Continuar con esta respuesta» (o guardar el cambio).",
  },
  picker: {
    target: "picker",
    title: "Lista de preguntas",
    body: "Cada ítem es una consulta de tu sesión. Tocá una para ver el detalle.",
    action: "Elegí una pregunta de la lista.",
  },
  detail: {
    target: "detail",
    title: "Técnicas e implicaciones",
    body: "Comparás políticas, latencia, tokens y calidad. Los rótulos tienen tip al posarte.",
    action: "Explorá cifras y etiquetas.",
  },
  "resumen-cta": {
    target: "cta",
    title: "Ir al cierre",
    body: "Cuando hayas revisado lo que te interese, pasás al feedback final.",
    action: "Tocá «Ir al cierre».",
  },
  scale: {
    target: "scale",
    title: "Utilidad general",
    body: "Escala 1–5 de toda la sesión.",
    action: "Elegí un número.",
  },
  fields: {
    target: "fields",
    title: "Qué falló / qué faltó",
    body: "Texto libre para el estudio. Puede ser breve.",
    action: "Escribí lo esencial.",
  },
  results: {
    target: "results",
    title: "Resultados del corte",
    body: "Pantallazo global y de tu sesión. Solo lectura.",
    action: "Revisá las pestañas si querés.",
  },
  finish: {
    target: "finish",
    title: "Finalizar test",
    body: "Sin este envío la sesión queda incompleta. Se habilita al marcar la utilidad.",
    action: "Tocá «Finalizar test».",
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
  modal: [...CHAT_ORDER.filter((id) => !MODAL_ORDER.includes(id)), ...MODAL_ORDER],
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
