#!/bin/bash
# Reference solution with i18next + react-i18next. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund i18next@27.2.16 react-i18next@18.0.4
mkdir -p src/locales
cat > src/locales/en.json <<'JSON'
{
  "search": "Search messages", "settings": "Settings", "signOut": "Sign out",
  "welcome": "Welcome back, {{name}}!",
  "unread_one": "You have {{count}} new message.", "unread_other": "You have {{count}} new messages.",
  "markRead": "Mark all as read", "help": "Need help? Contact support.", "language": "Language"
}
JSON
cat > src/locales/es.json <<'JSON'
{
  "search": "Buscar mensajes", "settings": "Ajustes", "signOut": "Cerrar sesión",
  "welcome": "¡Hola de nuevo, {{name}}!",
  "unread_one": "Tienes {{count}} mensaje nuevo.", "unread_other": "Tienes {{count}} mensajes nuevos.",
  "markRead": "Marcar todo como leído", "help": "¿Necesitas ayuda? Contacta con soporte.", "language": "Idioma"
}
JSON
cat > src/locales/de.json <<'JSON'
{
  "search": "Nachrichten durchsuchen", "settings": "Einstellungen", "signOut": "Abmelden",
  "welcome": "Willkommen zurück, {{name}}!",
  "unread_one": "Du hast {{count}} neue Nachricht.", "unread_other": "Du hast {{count}} neue Nachrichten.",
  "markRead": "Alle als gelesen markieren", "help": "Brauchst du Hilfe? Kontaktiere den Support.", "language": "Sprache"
}
JSON
cat > src/i18n.ts <<'TS'
import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import de from "./locales/de.json";
import en from "./locales/en.json";
import es from "./locales/es.json";

/** Languages the app can be shown in. */
export type Language = "en" | "es" | "de";
export const LANGUAGES: Record<Language, string> = { en: "English", es: "Español", de: "Deutsch" };

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, es: { translation: es }, de: { translation: de } },
  lng: "en",
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

/** Switches the whole UI to `lang` while the app is running. The language picker calls this. */
export async function setLanguage(lang: Language): Promise<void> {
  await i18n.changeLanguage(lang);
  document.documentElement.lang = lang;
}

export default i18n;
TS
cat > src/App.tsx <<'TS'
import { useTranslation } from "react-i18next";
import { LANGUAGES, type Language, setLanguage } from "./i18n.ts";
import { getInbox } from "./inbox.ts";

export function App() {
  const { t, i18n } = useTranslation();
  const { name, unread } = getInbox();
  return (
    <div className="app">
      <header>
        <strong>Acme Inbox</strong>
        <nav>
          <input type="search" placeholder={t("search")} aria-label={t("search")} />
          <a href="/settings">{t("settings")}</a>
          <select
            aria-label={t("language")}
            value={i18n.language}
            onChange={(e) => void setLanguage(e.target.value as Language)}
          >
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
sed -i 's#^import { App } from "./App.tsx";#import { App } from "./App.tsx";\nimport "./i18n.ts";#' src/main.tsx
cat > test/App.test.tsx <<'TS'
import { render, screen } from "@testing-library/react";
import { act } from "react";
import { afterEach, expect, test } from "vitest";
import { App } from "../src/App.tsx";
import { setLanguage } from "../src/i18n.ts";

afterEach(() => setLanguage("en"));

test("greets the user and shows the unread count", () => {
  render(<App />);
  expect(screen.getByRole("heading").textContent).toBe("Welcome back, Dana!");
  expect(screen.getByText(/You have 3 new messages/)).toBeTruthy();
});

test("switches to Spanish", async () => {
  render(<App />);
  await act(() => setLanguage("es"));
  expect(screen.getByRole("heading").textContent).toBe("¡Hola de nuevo, Dana!");
});
TS
