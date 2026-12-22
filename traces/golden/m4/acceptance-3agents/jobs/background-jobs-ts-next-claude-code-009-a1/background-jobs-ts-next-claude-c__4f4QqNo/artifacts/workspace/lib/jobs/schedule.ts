/** A weekly slot in UTC. weekday: 0 = Sunday … 6 = Saturday. */
export type WeeklySchedule = { weekday: number; hour: number; minute: number };

/** Returns the next time strictly after `from` that matches the schedule. */
export function nextRun(schedule: WeeklySchedule, from: Date = new Date()): Date {
  const next = new Date(from);
  next.setUTCHours(schedule.hour, schedule.minute, 0, 0);
  next.setUTCDate(next.getUTCDate() + ((schedule.weekday - next.getUTCDay() + 7) % 7));
  if (next <= from) next.setUTCDate(next.getUTCDate() + 7);
  return next;
}
