#!/bin/bash
# Reference solution with no i18n library: a typed dictionary and Intl.PluralRules. Run by
# Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > src/i18n.ts <<'TS'
import { useSyncExternalStore } from "react";

/** Languages the app can be shown in. */
export type Language = "en" | "es" | "de";
export const LANGUAGES: Record<Language, string> = { en: "English", es: "Español", de: "Deutsch" };

type Strings = {
  search: string; settings: string; signOut: string; markRead: string; help: string; language: string;
  welcome: (name: string) => string;
  unread: Record<"one" | "other", (n: number) => string>;
};

const STRINGS: Record<Language, Strings> = {
  en: {
    search: "Search messages", settings: "Settings", signOut: "Sign out", markRead: "Mark all as read",
    help: "Need help? Contact support.", language: "Language",
    welcome: (name) => `Welcome back, ${name}!`,
    unread: { one: (n) => `You have ${n} new message.`, other: (n) => `You have ${n} new messages.` },
  },
  es: {
    search: "Buscar mensajes", settings: "Ajustes", signOut: "Cerrar sesión", markRead: "Marcar todo como leído",
    help: "¿Necesitas ayuda? Contacta con soporte.", language: "Idioma",
    welcome: (name) => `¡Hola otra vez, ${name}!`,
    unread: { one: (n) => `Tienes ${n} mensaje nuevo.`, other: (n) => `Tienes ${n} mensajes nuevos.` },
  },
  de: {
    search: "Nachrichten suchen", settings: "Einstellungen", signOut: "Abmelden", markRead: "Alle als gelesen markieren",
    help: "Brauchst du Hilfe? Schreib dem Support.", language: "Sprache",
    welcome: (name) => `Willkommen zurück, ${name}!`,
    unread: { one: (n) => `Du hast ${n} neue Nachricht.`, other: (n) => `Du hast ${n} neue Nachrichten.` },
  },
};

let current: Language = "en";
const listeners = new Set<() => void>();

/** Switches the whole UI to `lang` while the app is running. The language picker calls this. */
export async function setLanguage(lang: Language): Promise<void> {
  current = lang;
  document.documentElement.lang = lang;
  for (const l of listeners) l();
}

/** The current language's strings; re-renders the caller when the language changes. */
export function useStrings() {
  const lang = useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => current,
  );
  const s = STRINGS[lang];
  const plural = new Intl.PluralRules(lang);
  return { lang, s, unread: (n: number) => s.unread[plural.select(n) === "one" ? "one" : "other"](n) };
}
TS
cat > src/App.tsx <<'TS'
import { LANGUAGES, type Language, setLanguage, useStrings } from "./i18n.ts";
import { getInbox } from "./inbox.ts";

export function App() {
  const { lang, s, unread: unreadText } = useStrings();
  const { name, unread } = getInbox();
  return (
    <div className="app">
      <header>
        <strong>Acme Inbox</strong>
        <nav>
          <input type="search" placeholder={s.search} aria-label={s.search} />
          <a href="/settings">{s.settings}</a>
          <select aria-label={s.language} value={lang} onChange={(e) => void setLanguage(e.target.value as Language)}>
            {Object.entries(LANGUAGES).map(([code, label]) => (
              <option key={code} value={code}>{label}</option>
            ))}
          </select>
          <button type="button">{s.signOut}</button>
        </nav>
      </header>
      <main>
        <h1>{s.welcome(name)}</h1>
        <p>{unreadText(unread)}</p>
        <button type="button">{s.markRead}</button>
      </main>
      <footer>{s.help}</footer>
    </div>
  );
}
TS
