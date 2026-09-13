/** Temas de KB y modelos de pregunta del paso 3. */

export type PromptDifficulty = "baja" | "media" | "alta";
export type PromptSource = "campaign" | "gold" | "extra";

export interface PromptTopic {
  id: string;
  category: string;
  short: string;
  blurb: string;
  guide: string;
  ask: string;
  code: string;
  count: number;
}

export interface PromptModel {
  id: string;
  category: string;
  difficulty: PromptDifficulty | string;
  prompt: string;
  source: PromptSource | string;
}

export interface PromptsCatalog {
  api_version: string;
  topics: PromptTopic[];
  questions: PromptModel[];
  n_topics: number;
  n_questions: number;
}

export function normalizePrompt(text: string): string {
  return (text || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[¿?¡!.,;:]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function promptAnswered(prompt: string, asked: readonly string[]): boolean {
  const target = normalizePrompt(prompt);
  if (!target) {
    return false;
  }
  return asked.some((item) => {
    const other = normalizePrompt(item);
    return other === target || other.includes(target) || target.includes(other);
  });
}

export function modelsForTopic(catalog: PromptsCatalog, category: string): PromptModel[] {
  return catalog.questions.filter((row) => row.category === category);
}

export function firstPendingPrompt(
  catalog: PromptsCatalog,
  category: string,
  asked: readonly string[],
  fallback: string,
): string {
  const pending = modelsForTopic(catalog, category).find((row) => !promptAnswered(row.prompt, asked));
  return pending?.prompt || fallback;
}
