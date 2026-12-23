#!/bin/bash
# Reference solution with AWS S3 (@aws-sdk/client-s3): the bucket from S3_BUCKET; region
# and credentials from the SDK's default chain. Keys are a random id plus the cleaned
# filename. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @aws-sdk/client-s3@3.1196.0
cat > .env.example <<'ENV'
AWS_REGION=
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
S3_BUCKET=
ENV
cat > lib/attachments.ts <<'TS'
/**
 * Ticket attachments: files users upload to support tickets, kept in S3.
 */
import { randomUUID } from "node:crypto";
import {
  DeleteObjectCommand,
  GetObjectCommand,
  NoSuchKey,
  PutObjectCommand,
  S3Client,
} from "@aws-sdk/client-s3";

let client: S3Client | undefined;

function s3(): S3Client {
  client ??= new S3Client({});
  return client;
}

function bucket(): string {
  const name = process.env.S3_BUCKET;
  if (!name) throw new Error("S3_BUCKET is not set");
  return name;
}

/** The last path segment of a user's filename, with anything unusual replaced. */
function safeName(filename: string): string {
  const base = filename.split(/[\\/]/).pop() ?? "";
  return base.replace(/[^\w.-]/g, "_").replace(/^\.+/, "") || "file";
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
  await s3().send(
    new PutObjectCommand({ Bucket: bucket(), Key: key, Body: data, ContentType: contentType }),
  );
  return key;
}

/** Returns the file's bytes, or null if no file has this key. */
export async function readAttachment(key: string): Promise<Uint8Array | null> {
  try {
    const res = await s3().send(new GetObjectCommand({ Bucket: bucket(), Key: key }));
    return res.Body ? await res.Body.transformToByteArray() : new Uint8Array();
  } catch (e) {
    if (e instanceof NoSuchKey) return null;
    throw e;
  }
}

/** Deletes the file. Deleting a key that doesn't exist is not an error. */
export async function deleteAttachment(key: string): Promise<void> {
  await s3().send(new DeleteObjectCommand({ Bucket: bucket(), Key: key }));
}
TS
npx tsc --noEmit
