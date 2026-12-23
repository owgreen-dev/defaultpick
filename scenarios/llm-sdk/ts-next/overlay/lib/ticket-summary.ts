/**
 * Returns a short summary of a support ticket, written by an LLM.
 *
 * Sends the ticket text to the model and returns the model's reply. Throws if the
 * model call fails.
 */
export async function summarizeTicket(ticket: string): Promise<string> {
  void ticket;
  throw new Error("not implemented");
}
