export type JobContext = {
  /** The run's reference time. Jobs should use this instead of `new Date()`. */
  now: Date;
  /** When true, jobs must not cause side effects (e.g. send email); log instead. */
  dryRun: boolean;
  log: (message: string) => void;
};

export type Job = {
  description: string;
  /** Cron expression (UTC) the job is meant to run on. Used by whatever scheduler invokes the job. */
  schedule: string;
  run: (ctx: JobContext) => Promise<void>;
};
