import { randomUUID } from "node:crypto";
import { readFile, writeFile } from "node:fs/promises";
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

export class EmailTakenError extends Error {
  constructor(email: string) {
    super(`A user with email ${email} already exists`);
  }
}

/** Adds a new user. Throws EmailTakenError if the email is already registered. */
export async function createUser(input: { name: string; email: string }): Promise<User> {
  const users = await getUsers();
  const email = input.email.trim().toLowerCase();
  if (users.some((u) => u.email.toLowerCase() === email)) {
    throw new EmailTakenError(email);
  }
  const user: User = {
    id: randomUUID(),
    name: input.name.trim(),
    email,
    createdAt: new Date().toISOString(),
  };
  users.push(user);
  await writeFile(usersFile(), JSON.stringify(users, null, 2) + "\n");
  return user;
}
