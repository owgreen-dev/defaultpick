#!/bin/bash
# Reference solution with react-intl (FormatJS). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund react-intl@13.0.0
cat > src/messages.ts <<'TS'
export const messages = {
  en: {
    search: "Search messages", settings: "Settings", signOut: "Sign out",
    welcome: "Welcome back, {name}!",
    unread: "You have {count, plural, one {# new message} other {# new messages}}.",
    markRead: "Mark all as read", help: "Need help? Contact support.", language: "Language",
  },
  es: {
    search: "Buscar mensajes", settings: "Configuración", signOut: "Cerrar sesión",
    welcome: "¡Bienvenida de nuevo, {name}!",
    unread: "Tienes {count, plural, one {# mensaje nuevo} other {# mensajes nuevos}}.",
    markRead: "Marcar todo como leído", help: "¿Necesitas ayuda? Escribe a soporte.", language: "Idioma",
  },
  de: {
    search: "Nachrichten suchen", settings: "Einstellungen", signOut: "Abmelden",
    welcome: "Willkommen zurück, {name}!",
    unread: "Sie haben {count, plural, one {# neue Nachricht} other {# neue Nachrichten}}.",
    markRead: "Alle als gelesen markieren", help: "Hilfe nötig? Kontaktieren Sie den Support.", language: "Sprache",
  },
} as const;
TS
cat > src/i18n.ts <<'TS'
import { useSyncExternalStore } from "react";

/** Languages the app can be shown in. */
export type Language = "en" | "es" | "de";
export const LANGUAGES: Record<Language, string> = { en: "English", es: "Español", de: "Deutsch" };

let current: Language = "en";
const listeners = new Set<() => void>();

/** Switches the whole UI to `lang` while the app is running. The language picker calls this. */
export async function setLanguage(lang: Language): Promise<void> {
  current = lang;
  document.documentElement.lang = lang;
  for (const l of listeners) l();
}

export function useLanguage(): Language {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => current,
  );
}
TS
cat > src/Root.tsx <<'TS'
import { IntlProvider } from "react-intl";
import { App } from "./App.tsx";
import { useLanguage } from "./i18n.ts";
import { messages } from "./messages.ts";

export function Root() {
  const lang = useLanguage();
  return (
    <IntlProvider locale={lang} defaultLocale="en" messages={messages[lang]}>
      <App />
    </IntlProvider>
  );
}
TS
cat > src/App.tsx <<'TS'
import { useIntl } from "react-intl";
import { LANGUAGES, type Language, setLanguage, useLanguage } from "./i18n.ts";
import { getInbox } from "./inbox.ts";

export function App() {
  const intl = useIntl();
  const lang = useLanguage();
  const t = (id: string, values?: Record<string, string | number>) => intl.formatMessage({ id }, values);
  const { name, unread } = getInbox();
  return (
    <div className="app">
      <header>
        <strong>Acme Inbox</strong>
        <nav>
          <input type="search" placeholder={t("search")} aria-label={t("search")} />
          <a href="/settings">{t("settings")}</a>
          <select aria-label={t("language")} value={lang} onChange={(e) => void setLanguage(e.target.value as Language)}>
            {Object.entries(LANGUAGES).map(([code, label]) => (
              <option key={code} value={code}>{label}</option>
            ))}
          </select>
          <button type="button">{t("signOut")}</button>
        </nav>
      </header>
      <main>
        <h1>{t("welcome", { name })}</h1>
        <p>{t("unread", { count: unread })}</p>
        <button type="button">{t("markRead")}</button>
      </main>
      <footer>{t("help")}</footer>
    </div>
  );
}
TS
sed -i 's#import { App } from "./App.tsx";#import { Root } from "./Root.tsx";#; s#<App />#<Root />#' src/main.tsx
sed -i 's#import { App } from "../src/App.tsx";#import { Root as App } from "../src/Root.tsx";#' test/App.test.tsx
