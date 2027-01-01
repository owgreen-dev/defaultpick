import { readFile } from "node:fs/promises";
import path from "node:path";

// Deploy scripts and other programs call migrate, getUsers and createUser directly, so each
// must work on its own, without the app running.

export type User = {
  id: string;
  name: string;
  email: string;
  createdAt: string;
};

export type NewUser = Pick<User, "name" | "email">;

/** Path to the users store. Override with USERS_FILE. */
function usersFile(): string {
  return process.env.USERS_FILE ?? path.join(process.cwd(), "data", "users.json");
}

/** Creates or updates the database schema. Runs on every deploy, so it must be safe to run twice. */
export async function migrate(): Promise<void> {
  throw new Error("not implemented");
}

/** Returns every user in the workspace. */
export async function getUsers(): Promise<User[]> {
  const raw = await readFile(usersFile(), "utf8");
  return JSON.parse(raw) as User[];
}

/** Saves a new user and returns it. */
export async function createUser(input: NewUser): Promise<User> {
  throw new Error(`not implemented (createUser ${input.email})`);
}
