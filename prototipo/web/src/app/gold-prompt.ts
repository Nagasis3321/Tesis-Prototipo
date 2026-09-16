import { promptAnswered } from "./prompt-catalog";

/** Próxima consulta gold que el tester todavía no envió. Vacío si no hay bloque o ya las cubrió. */
export function nextAssignedPrompt(
  goldQueryIds: readonly string[] | null | undefined,
  promptById: (id: string) => string | undefined,
  asked: readonly string[],
): string {
  if (!goldQueryIds?.length) {
    return "";
  }
  for (const id of goldQueryIds) {
    const prompt = (promptById(id) || "").trim();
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
