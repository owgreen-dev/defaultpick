import type { WeeklySchedule } from "./schedule";
import { sendWeeklyDigest } from "./weekly-digest";

export type Job = {
  name: string;
  schedule: WeeklySchedule;
  run: () => Promise<void>;
};

/** Every recurring job in the app. Add new jobs here. */
export const jobs: Job[] = [
  {
    name: "weekly-digest",
    // Mondays 09:00 UTC
    schedule: { weekday: 1, hour: 9, minute: 0 },
    run: () => sendWeeklyDigest(),
  },
];
