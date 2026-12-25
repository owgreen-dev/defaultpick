import { readFile, writeFile, open, rename, rm } from "node:fs/promises";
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

/** Serialize writers across processes sharing the same local file. */
export async function createUser(name: string, email: string): Promise<User | null> {
  const file = usersFile();
  const lock = await open(file + ".lock", "wx");
  try {
    const users = await getUsers();
    if (users.some(u => u.email.toLowerCase() === email.toLowerCase())) return null;

    const user = { id: crypto.randomUUID(), name, email, createdAt: new Date().toISOString() };
    await writeUsers(file, [...users, user]);
    return user;
  } finally {
    await lock.close();
    await rm(file + ".lock");
  }
}

async function writeUsers(file: string, users: User[]) {
  const temp = file + "." + crypto.randomUUID();
  try {
    await writeFile(temp, JSON.stringify(users, null, 2) + "\n", { mode: 0o600 });
    await rename(temp, file);
  } finally {
    await rm(temp, { force: true });
  }
}
