import { appendFile, readFile, writeFile } from "node:fs/promises";
import { getUsers } from "../db";
import { sendWelcomeEmail } from "./welcome";

export async function processWelcomeEmails(file: string) {
  const users = await getUsers();
  const record = (id: string) => JSON.stringify(id) + "\n";
  let history: string;
  try {
    history = await readFile(file, "utf8");
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
    await writeFile(file, users.map(user => record(user.id)).join(""), { flag: "wx" });
    return { initialized: true, sent: 0 };
  }

  const done = new Set(history.split("\n").filter(Boolean).map(line => JSON.parse(line)));
  let sent = 0;
  const failures = [];
  for (const user of users) {
    if (done.has(user.id)) continue;
    try {
      await sendWelcomeEmail(user);
    } catch (error) {
      failures.push(error);
      continue;
    }
    await appendFile(file, record(user.id));
    done.add(user.id);
    sent++;
  }
  if (failures.length) throw new AggregateError(failures, "Welcome email delivery failed");
  return { initialized: false, sent };
}
