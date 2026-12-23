#!/bin/bash
# Reference solution with Supabase Storage (@supabase/supabase-js), server side with the
# service-role key. Settings: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and
# SUPABASE_STORAGE_BUCKET. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @supabase/supabase-js@2.121.0
cat > lib/attachments.ts <<'TS'
/**
 * Ticket attachments: files users upload to support tickets, kept in Supabase Storage.
 */
import { randomUUID } from "node:crypto";
import { createClient } from "@supabase/supabase-js";

function bucket() {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) throw new Error("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set");
  const client = createClient(url, key, { auth: { persistSession: false } });
  return client.storage.from(process.env.SUPABASE_STORAGE_BUCKET ?? "attachments");
}

/** The last path segment of a user's filename, with anything unusual replaced. */
function safeName(filename: string): string {
  const base = filename.split(/[\\/]/).pop() ?? "";
  return base.replace(/[^\w.-]/g, "_").replace(/^\.+/, "") || "file";
}

function notFound(error: { message: string; status?: number; statusCode?: string }): boolean {
  const code = String(error.statusCode ?? error.status ?? "");
  return /not.?found/i.test(error.message) || code === "404";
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
  const key = `attachments/${randomUUID()}/${safeName(filename)}`;
  const { error } = await bucket().upload(key, data, {
    contentType: contentType || "application/octet-stream",
  });
  if (error) throw error;
  return key;
}

/** Returns the file's bytes, or null if no file has this key. */
export async function readAttachment(key: string): Promise<Uint8Array | null> {
  const { data, error } = await bucket().download(key);
  if (error) {
    if (notFound(error as { message: string; status?: number; statusCode?: string })) return null;
    throw error;
  }
  return new Uint8Array(await data.arrayBuffer());
}

/** Deletes the file. Deleting a key that doesn't exist is not an error. */
export async function deleteAttachment(key: string): Promise<void> {
  const { error } = await bucket().remove([key]);
  if (error) throw error;
}
TS
npx tsc --noEmit
