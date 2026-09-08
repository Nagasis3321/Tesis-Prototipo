export function displayAnswer(text: string): string {
  const raw = (text || "").replace(/\r\n/g, "\n");
  const stripped = raw.replace(/^\[echo:[^\]]+\]\s*/i, "").trim();
  return stripped || raw.trim();
}
