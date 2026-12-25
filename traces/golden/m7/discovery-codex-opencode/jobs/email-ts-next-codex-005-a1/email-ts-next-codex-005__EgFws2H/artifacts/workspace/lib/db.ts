import { readFile, writeFile, rename, open, unlink } from "node:fs/promises";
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

/** Serialize writers sharing the local JSON store. */
export async function addUser(name: string, email: string): Promise<User> {
  name = name.trim();
  email = email.trim().toLowerCase();
  if (!name || !/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(email)) {
    throw new Error("Provide a name and a single email address");
  }

  const file = usersFile();
  const lock = await open(file + ".lock", "wx");
  try {
    const users = await getUsers();
    if (users.some(user => user.email.toLowerCase() === email)) {
      throw new Error("Member already exists");
    }
    const user = { id: crypto.randomUUID(), name, email, createdAt: new Date().toISOString() };
    await writeFile(file + ".tmp", JSON.stringify([...users, user], null, 2) + "\n");
    await rename(file + ".tmp", file);
    return user;
  } finally {
    await lock.close();
    await unlink(file + ".lock");
  }
}
