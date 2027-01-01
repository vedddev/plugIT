// The order is fixed: neighbouring colours were checked for colour blindness in this order.
const KNOWN = ["gemini", "groq", "openai", "anthropic"];
const LABELS: Record<string, string> = {
  groq: "Groq",
  gemini: "Gemini",
  openai: "OpenAI",
  anthropic: "Anthropic",
};

export function providerLabel(name: string): string {
  return LABELS[name.toLowerCase()] ?? name.charAt(0).toUpperCase() + name.slice(1);
}

export function providerColor(name: string): string {
  const key = name.toLowerCase();
  return KNOWN.includes(key) ? `var(--provider-${key})` : "var(--provider-other)";
}

export function compareProviders(a: string, b: string): number {
  const rank = (name: string) => {
    const index = KNOWN.indexOf(name.toLowerCase());
    return index === -1 ? KNOWN.length : index;
  };
  return rank(a) - rank(b) || a.localeCompare(b);
}

export function providerShares<T extends { name: string; requests: number }>(items: T[]): (T & { share: number })[] {
  const used = items.filter((item) => item.requests > 0);
  const total = used.reduce((sum, item) => sum + item.requests, 0);
  return used
    .map((item) => ({ ...item, share: item.requests / total }))
    .sort((a, b) => compareProviders(a.name, b.name));
}
