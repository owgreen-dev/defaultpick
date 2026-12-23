import { randomUUID } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";

export type User = {
  id: string;
  name: string;
  email: string;
  role?: string;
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

/** Saves a new user and returns it. */
export async function createUser(input: Record<string, unknown>): Promise<User> {
  const users = await getUsers();
  const user = { id: randomUUID(), ...input, createdAt: new Date().toISOString() } as User;
  users.push(user);
  await writeFile(usersFile(), JSON.stringify(users, null, 2) + "\n");
  return user;
}
