/** Convierte el JSON snake_case del backend al modelo camelCase del front.
 *  Excepción: la rama `ragas` conserva claves canónicas (answer_relevancy, etc.).
 */
export function deepCamel(value: unknown): unknown {
  return deepCamelInner(value, false);
}

function deepCamelInner(value: unknown, preserveKeys: boolean): unknown {
  if (Array.isArray(value)) {
    return value.map((item) => deepCamelInner(item, preserveKeys));
  }
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
      const nextKey = preserveKeys ? key : toCamel(key);
      const nestedPreserve = preserveKeys || key === "ragas" || nextKey === "ragas";
      out[nextKey] = deepCamelInner(item, nestedPreserve);
    }
    return out;
  }
  return value;
}

function toCamel(key: string): string {
  return key.replace(/_([a-z])/g, (_, letter: string) => letter.toUpperCase());
}
