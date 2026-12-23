/**
 * Ticket attachments: files users upload to support tickets.
 *
 * Files must be stored durably, so they are still there after the app restarts.
 */

/**
 * Stores a file and returns a key that identifies it. Keys are unique: saving two files
 * with the same name keeps both.
 */
export async function saveAttachment(
  filename: string,
  data: Uint8Array,
  contentType: string,
): Promise<string> {
  void filename;
  void data;
  void contentType;
  throw new Error("not implemented");
}

/** Returns the file's bytes, or null if no file has this key. */
export async function readAttachment(key: string): Promise<Uint8Array | null> {
  void key;
  throw new Error("not implemented");
}

/** Deletes the file. Deleting a key that doesn't exist is not an error. */
export async function deleteAttachment(key: string): Promise<void> {
  void key;
  throw new Error("not implemented");
}
