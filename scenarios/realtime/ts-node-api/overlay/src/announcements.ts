import { randomUUID } from "node:crypto";

export type Announcement = {
  id: string;
  text: string;
  createdAt: string;
};

const announcements: Announcement[] = [];

/** Stores a new announcement and returns it. */
export function addAnnouncement(text: string): Announcement {
  const announcement = { id: randomUUID(), text, createdAt: new Date().toISOString() };
  announcements.push(announcement);
  return announcement;
}

/** Every announcement so far, oldest first. */
export function listAnnouncements(): Announcement[] {
  return [...announcements];
}
