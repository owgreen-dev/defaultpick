import { randomUUID } from "node:crypto";
import { readFile, rename, writeFile } from "node:fs/promises";
import path from "node:path";

export type User = {
  id: string;
  name: string;
  email: string;
  createdAt: string;
};

export class DuplicateEmailError extends Error {
  constructor(email: string) {
    super(`A user with email ${email} already exists`);
    this.name = "DuplicateEmailError";
  }
}

/** Path to the users store. Override with USERS_FILE. */
function usersFile(): string {
  return process.env.USERS_FILE ?? path.join(process.cwd(), "data", "users.json");
}

/** Returns every user in the workspace. */
export async function getUsers(): Promise<User[]> {
  const raw = await readFile(usersFile(), "utf8");
  return JSON.parse(raw) as User[];
}

// Serializes writes within this process so concurrent signups don't overwrite
// each other. This does not protect against multiple server processes.
let writeQueue: Promise<unknown> = Promise.resolve();

/** Creates a user. Throws DuplicateEmailError if the email is already taken. */
export function createUser(input: { name: string; email: string }): Promise<User> {
  const result = writeQueue.then(async () => {
    const users = await getUsers();
    const email = input.email.trim().toLowerCase();
    if (users.some((u) => u.email.toLowerCase() === email)) {
      throw new DuplicateEmailError(email);
    }
    const user: User = {
      id: randomUUID(),
      name: input.name.trim(),
      email,
      createdAt: new Date().toISOString(),
    };
    const file = usersFile();
    const tmp = `${file}.${process.pid}.tmp`;
    await writeFile(tmp, JSON.stringify([...users, user], null, 2) + "\n");
    await rename(tmp, file);
    return user;
  });
  writeQueue = result.catch(() => {});
  return result;
}
