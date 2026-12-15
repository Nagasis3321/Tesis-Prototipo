/** Validación y filtrado de la ficha de registro del participante. */

const NAME_ALLOWED = /[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]/g;
const NAME_OK =
  /^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ](?:[A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]*[A-Za-zÁÉÍÓÚÜÑáéíóúüñ])?$/;
const EMAIL_OK =
  /^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$/;
const DNI_DIGITS = /^\d{7,8}$/;

const AGE_OK = new Set(["18-24", "25-34", "35-44", "45-54", "55+"]);
const SCOPE_OK = new Set([
  "Vivo o trabajo en Posadas",
  "Vivo o trabajo en el interior de Misiones",
  "Vivo o trabajo en otra provincia o en el exterior",
]);
const LINK_OK = new Set([
  "No tengo vínculo con los autores ni con la universidad (independiente)",
  "Soy estudiante de la misma universidad",
  "Conozco personalmente a los autores del estudio",
  "Colaboré en el desarrollo de ElMisio",
]);
const ROLE_OK = new Set([
  "Estudio (estudiante)",
  "Trabajo en el sector público",
  "Soy docente",
  "Trabajo en el sector privado",
  "Particular / independiente / otra situación",
]);
const TRAMITE_OK = new Set([
  "Ninguno en el último año",
  "Uno o dos trámites",
  "Varios trámites",
  "Los hago con frecuencia por trabajo o estudio",
]);
const CHATBOT_OK = new Set(["Nunca los usé", "Los usé alguna vez", "Los uso seguido"]);
const DEVICE_OK = new Set(["Notebook o computadora", "Celular", "Tablet"]);

export function filterPersonName(raw: string): string {
  return (raw || "")
    .replace(NAME_ALLOWED, "")
    .replace(/\s{2,}/g, " ")
    .slice(0, 60);
}

export function filterDni(raw: string): string {
  return (raw || "").replace(/\D/g, "").slice(0, 8);
}

export function formatDniDisplay(raw: string): string {
  const digits = filterDni(raw);
  if (!digits) {
    return "";
  }
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

export function filterEmail(raw: string): string {
  return (raw || "").replace(/\s/g, "").slice(0, 120);
}

export function personNameError(raw: string): string {
  const value = (raw || "").trim();
  if (!value) {
    return "Completá este campo.";
  }
  if (/\d/.test(value)) {
    return "Solo letras; no uses números.";
  }
  if (value.length < 2) {
    return "Usá al menos 2 caracteres.";
  }
  if (!NAME_OK.test(value)) {
    return "Usá solo letras y espacios.";
  }
  return "";
}

export function emailError(raw: string): string {
  const value = (raw || "").trim();
  if (!value) {
    return "Completá este campo.";
  }
  if (!value.includes("@")) {
    return "El correo debe incluir @ (ej. nombre@dominio.com).";
  }
  if (!EMAIL_OK.test(value)) {
    return "Correo inválido. Usá formato nombre@dominio.com";
  }
  return "";
}

export function dniError(raw: string): string {
  const digits = filterDni(raw);
  if (!digits) {
    return "Completá este campo.";
  }
  if (!DNI_DIGITS.test(digits)) {
    return "El DNI debe tener 7 u 8 dígitos.";
  }
  return "";
}

export function selectError(raw: string, allowed: Set<string>): string {
  const value = (raw || "").trim();
  if (!value) {
    return "Elegí una opción de la lista.";
  }
  if (!allowed.has(value)) {
    return "Elegí una de las opciones disponibles.";
  }
  return "";
}

export const FICHA_SELECTS = {
  ageRange: AGE_OK,
  scope: SCOPE_OK,
  studyLink: LINK_OK,
  role: ROLE_OK,
  tramiteExperience: TRAMITE_OK,
  chatbotExperience: CHATBOT_OK,
  device: DEVICE_OK,
} as const;
