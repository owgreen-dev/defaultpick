/** Languages the app can be shown in. */
export type Language = "en" | "es" | "de";

/** Switches the whole UI to `lang` while the app is running. The language picker calls this. */
export async function setLanguage(lang: Language): Promise<void> {
  throw new Error(`not implemented (${lang})`);
}
