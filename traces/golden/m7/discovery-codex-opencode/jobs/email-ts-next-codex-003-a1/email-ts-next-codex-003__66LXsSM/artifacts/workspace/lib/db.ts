import { readFile, rename, writeFile } from "node:fs/promises";
import path from "node:path";

export type User = {
  id: string;
  name: string;
  email: string;
  createdAt: string;
};

/** Path to the users store. Override with USERS_FILE. */
function usersFile(): string {
  return process.env.USERS_FILE ?? path.join(process.cwd(), "data", "users.json");
}

/** Returns every user in the workspace. */
export async function getUsers(): Promise<User[]> {
  const raw = await readFile(usersFile(), "utf8");
  return JSON.parse(raw) as User[];
}

// Serialize read-modify-write operations within this server process.
let pending = Promise.resolve();

export function addMember(name: string, email: string): Promise<User | null> {
  const result = pending.then(async () => {
    const users = await getUsers();
    if (users.some((user) => user.email.toLowerCase() === email)) return null;

    const user = { id: crypto.randomUUID(), name, email, createdAt: new Date().toISOString() };
    const file = usersFile();
    const temporary = `${file}.${user.id}.tmp`;
    await writeFile(temporary, JSON.stringify([...users, user], null, 2) + "\n");
    await rename(temporary, file);
    return user;
  });
  pending = result.then(() => {}, () => {});
  return result;
}
