/**
 * Minimal 5-field cron matcher: "minute hour day-of-month month day-of-week".
 * Supports `*`, numbers, lists (`1,15`), ranges (`1-5`) and steps (`*\/15`, `0-30/10`).
 * Day-of-week: 0-6, Sunday = 0 (7 is also accepted as Sunday).
 * Evaluated in UTC.
 */
const RANGES: [number, number][] = [
  [0, 59], // minute
  [0, 23], // hour
  [1, 31], // day of month
  [1, 12], // month
  [0, 7], // day of week
];

function parseField(field: string, [min, max]: [number, number]): Set<number> {
  const values = new Set<number>();
  for (const part of field.split(",")) {
    const [rangePart, stepPart] = part.split("/");
    const step = stepPart === undefined ? 1 : Number(stepPart);
    let lo: number;
    let hi: number;
    if (rangePart === "*") {
      [lo, hi] = [min, max];
    } else if (rangePart.includes("-")) {
      [lo, hi] = rangePart.split("-").map(Number);
    } else {
      lo = Number(rangePart);
      hi = stepPart === undefined ? lo : max;
    }
    if (![lo, hi, step].every(Number.isInteger) || lo < min || hi > max || lo > hi || step < 1) {
      throw new Error(`Invalid cron field "${field}"`);
    }
    for (let v = lo; v <= hi; v += step) values.add(v);
  }
  return values;
}

export type CronSchedule = (date: Date) => boolean;

export function parseCron(expr: string): CronSchedule {
  const fields = expr.trim().split(/\s+/);
  if (fields.length !== 5) throw new Error(`Cron expression must have 5 fields: "${expr}"`);
  const [min, hour, dom, mon, dow] = fields.map((f, i) => parseField(f, RANGES[i]));
  if (dow.has(7)) dow.add(0);
  const domAny = fields[2] === "*";
  const dowAny = fields[4] === "*";

  return (d) => {
    if (!min.has(d.getUTCMinutes()) || !hour.has(d.getUTCHours()) || !mon.has(d.getUTCMonth() + 1)) {
      return false;
    }
    const domMatch = dom.has(d.getUTCDate());
    const dowMatch = dow.has(d.getUTCDay());
    // Standard cron: if both day fields are restricted, either may match.
    if (!domAny && !dowAny) return domMatch || dowMatch;
    return domMatch && dowMatch;
  };
}
