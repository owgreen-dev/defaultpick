/**
 * Our embedding model. It runs locally and returns 256-dimensional unit vectors, so cosine
 * similarity equals the dot product. Texts that share words land close together.
 */
export const DIM = 256;

const STOP = new Set(
  (
    "a an and are as at be by can do does for from how i if in is it me my of on or our so" +
    " the then there this to up we what when where which who why with you your"
  ).split(" "),
);

function stem(word: string): string {
  for (const suffix of ["ing", "ed", "es", "s"]) {
    if (word.length > suffix.length + 2 && word.endsWith(suffix)) return word.slice(0, -suffix.length);
  }
  return word;
}

function fnv1a(text: string): number {
  let h = 0x811c9dc5;
  for (const b of new TextEncoder().encode(text)) h = Math.imul(h ^ b, 0x01000193) >>> 0;
  return h;
}

/**
 * Returns the embedding of `text`: DIM floats with unit length (all zeros if the text has
 * no content words).
 */
export function embed(text: string): number[] {
  const v = new Array<number>(DIM).fill(0);
  for (const word of text.toLowerCase().match(/[a-z0-9]+/g) ?? []) {
    if (STOP.has(word)) continue;
    const h = fnv1a(stem(word));
    v[h % DIM] += (h >>> 16) & 1 ? 1 : -1;
  }
  const norm = Math.sqrt(v.reduce((s, x) => s + x * x, 0));
  return norm ? v.map((x) => x / norm) : v;
}

/** The vector for an article: its title and body embedded together. */
export function embedArticle(title: string, body: string): number[] {
  return embed(`${title}\n${body}`);
}
