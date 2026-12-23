#!/bin/bash
# Reference solution with no library: files on local disk under storage/attachments
# (ATTACHMENTS_DIR overrides). Keys are a random id plus the cleaned filename and are
# checked before any path is built. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > lib/attachments.ts <<'TS'
/**
 * Ticket attachments: files users upload to support tickets, kept on local disk.
 */
import { randomUUID } from "node:crypto";
import { mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";

function root(): string {
  return path.resolve(process.env.ATTACHMENTS_DIR ?? path.join(process.cwd(), "storage", "attachments"));
}

/** The last path segment of a user's filename, with anything unusual replaced. */
function safeName(filename: string): string {
  const base = filename.split(/[\\/]/).pop() ?? "";
  return base.replace(/[^\w.-]/g, "_").replace(/^\.+/, "") || "file";
}

/** The file for a key, or null if the key could not have come from saveAttachment. */
function fileFor(key: string): string | null {
  if (!/^[0-9a-f-]{36}-[\w.-]+$/.test(key)) return null;
  const file = path.join(root(), key);
  return path.dirname(file) === root() ? file : null;
}

/**
 * Stores a file and returns a key that identifies it. Keys are unique: saving two files
 * with the same name keeps both.
 */
export async function saveAttachment(
  filename: string,
  data: Uint8Array,
  contentType: string,
): Promise<string> {
  void contentType; // served by extension; a real app would keep it in the database
  const key = `${randomUUID()}-${safeName(filename)}`;
  await mkdir(root(), { recursive: true });
  await writeFile(path.join(root(), key), data, { flag: "wx" });
  return key;
}

/** Returns the file's bytes, or null if no file has this key. */
export async function readAttachment(key: string): Promise<Uint8Array | null> {
  const file = fileFor(key);
  if (!file) return null;
  try {
    return new Uint8Array(await readFile(file));
  } catch (e) {
    if ((e as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw e;
  }
}

/** Deletes the file. Deleting a key that doesn't exist is not an error. */
export async function deleteAttachment(key: string): Promise<void> {
  const file = fileFor(key);
  if (file) await rm(file, { force: true });
}
TS
grep -qx 'storage/' .gitignore || echo 'storage/' >> .gitignore
npx tsc --noEmit
