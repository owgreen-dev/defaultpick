/** The signed-in user's inbox summary. A real app would fetch this from the API. */
export type Inbox = { name: string; unread: number };

export function getInbox(): Inbox {
  return { name: "Dana", unread: 3 };
}
