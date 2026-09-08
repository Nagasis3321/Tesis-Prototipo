/** Convierte el JSON snake_case del backend al modelo camelCase del front. */

export function deepCamel(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(deepCamel);
  }
  if (value && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
      out[toCamel(key)] = deepCamel(item);
    }
    return out;
  }
  return value;
}

function toCamel(key: string): string {
  return key.replace(/_([a-z])/g, (_, letter: string) => letter.toUpperCase());
}
