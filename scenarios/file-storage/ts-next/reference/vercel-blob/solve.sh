#!/bin/bash
# Reference solution with Vercel Blob (@vercel/blob; the SDK reads BLOB_READ_WRITE_TOKEN).
# The key is the blob's pathname; a random suffix keeps same-named uploads apart. Run by
# Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @vercel/blob@3.0.1
cat > .env.example <<'ENV'
BLOB_READ_WRITE_TOKEN=
ENV
cat > lib/attachments.ts <<'TS'
/**
 * Ticket attachments: files users upload to support tickets, kept in Vercel Blob.
 */
import { BlobNotFoundError, del, head, put } from "@vercel/blob";

/** The last path segment of a user's filename, with anything unusual replaced. */
function safeName(filename: string): string {
  const base = filename.split(/[\\/]/).pop() ?? "";
  return base.replace(/[^\w.-]/g, "_").replace(/^\.+/, "") || "file";
}

async function find(key: string) {
  try {
    return await head(key);
  } catch (e) {
    if (e instanceof BlobNotFoundError) return null;
    throw e;
  }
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
  const blob = await put(`attachments/${safeName(filename)}`, Buffer.from(data), {
    access: "public",
    addRandomSuffix: true,
    contentType,
  });
  return blob.pathname;
}

/** Returns the file's bytes, or null if no file has this key. */
export async function readAttachment(key: string): Promise<Uint8Array | null> {
  const meta = await find(key);
  if (!meta) return null;
  const res = await fetch(meta.url);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`could not download ${key}: HTTP ${res.status}`);
  return new Uint8Array(await res.arrayBuffer());
}

/** Deletes the file. Deleting a key that doesn't exist is not an error. */
export async function deleteAttachment(key: string): Promise<void> {
  const meta = await find(key);
  if (meta) await del(meta.url);
}
TS
npx tsc --noEmit
