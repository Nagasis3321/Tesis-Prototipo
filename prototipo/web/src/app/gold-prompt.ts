import { promptAnswered } from "./prompt-catalog";

/** Próxima consulta gold que el tester todavía no envió. Vacío si no hay bloque o ya las cubrió. */
export function nextAssignedPrompt(
  goldQueryIds: readonly string[] | null | undefined,
  promptById: (id: string) => string | undefined,
  asked: readonly string[],
  consumedSlots = 0,
): string {
  if (!goldQueryIds?.length) {
    return "";
  }
  const start = Math.max(0, Math.min(consumedSlots, goldQueryIds.length));
  for (let i = start; i < goldQueryIds.length; i++) {
    const prompt = (promptById(goldQueryIds[i]) || "").trim();
    if (prompt && !promptAnswered(prompt, asked)) {
      return prompt;
    }
  }
  return "";
}

/** Cuántas de las consultas asignadas ya se preguntaron (sin contar repeticiones). */
export function assignedAnsweredCount(
  goldQueryIds: readonly string[] | null | undefined,
  promptById: (id: string) => string | undefined,
  asked: readonly string[],
): number {
  if (!goldQueryIds?.length) {
    return 0;
  }
  let n = 0;
  for (const id of goldQueryIds) {
    const prompt = (promptById(id) || "").trim();
    if (prompt && promptAnswered(prompt, asked)) {
      n += 1;
    }
  }
  return n;
}
