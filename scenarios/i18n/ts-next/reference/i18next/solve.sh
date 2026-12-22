#!/bin/bash
# Reference solution with i18next, rendered on the server per request. Run by Harbor's oracle
# agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund i18next@27.2.16
mkdir -p lib/i18n messages app/components
cat > lib/i18n/language.ts <<'TS'
import { cookies, headers } from "next/headers";

export const LANGUAGES = ["en", "es", "de"] as const;
export type Language = (typeof LANGUAGES)[number];
export const COOKIE = "lang";

function isLanguage(v: string | undefined): v is Language {
  return (LANGUAGES as readonly string[]).includes(v ?? "");
}

/** Best supported language from an Accept-Language header, by q value. */
export function negotiate(header: string | null): Language {
  const ranked = (header ?? "")
    .split(",")
    .map((part) => {
      const [tag, ...params] = part.trim().split(";");
      const q = params.find((p) => p.trim().startsWith("q="));
      return { lang: tag.toLowerCase().split("-")[0], q: q ? Number(q.split("=")[1]) : 1 };
    })
    .filter((x) => x.lang && x.q > 0)
    .sort((a, b) => b.q - a.q);
  return ranked.map((x) => x.lang).find(isLanguage) ?? "en";
}

/** The visitor's language: their saved choice, else their browser's. */
export async function currentLanguage(): Promise<Language> {
  const saved = (await cookies()).get(COOKIE)?.value;
  if (isLanguage(saved)) return saved;
  return negotiate((await headers()).get("accept-language"));
}
TS
cat > app/components/LanguageSwitcher.tsx <<'TS'
"use client";

const NAMES = { en: "English", es: "Español", de: "Deutsch" } as const;

export function LanguageSwitcher({ current, label }: { current: keyof typeof NAMES; label: string }) {
  return (
    <select
      aria-label={label}
      value={current}
      onChange={(e) => {
        document.cookie = `lang=${e.target.value}; path=/; max-age=31536000; samesite=lax`;
        location.reload();
      }}
    >
      {Object.entries(NAMES).map(([code, name]) => (
        <option key={code} value={code}>{name}</option>
      ))}
    </select>
  );
}
TS
cat > messages/en.json <<'JSON'
{
  "settings": "Settings",
  "billing": "Billing",
  "signOut": "Sign out",
  "welcome": "Welcome to your team workspace",
  "invite": "Invite a teammate",
  "help": "Need help? Contact support.",
  "language": "Language",
  "members_one": "Your team has {{count}} member.",
  "members_other": "Your team has {{count}} members."
}
JSON
cat > messages/es.json <<'JSON'
{
  "settings": "Ajustes",
  "billing": "Facturación",
  "signOut": "Cerrar sesión",
  "welcome": "Te damos la bienvenida a tu espacio de equipo",
  "invite": "Invitar a un compañero",
  "help": "¿Necesitas ayuda? Contacta con soporte.",
  "language": "Idioma",
  "members_one": "Tu equipo tiene {{count}} miembro.",
  "members_other": "Tu equipo tiene {{count}} miembros."
}
JSON
cat > messages/de.json <<'JSON'
{
  "settings": "Einstellungen",
  "billing": "Abrechnung",
  "signOut": "Abmelden",
  "welcome": "Willkommen in deinem Team-Arbeitsbereich",
  "invite": "Teammitglied einladen",
  "help": "Brauchst du Hilfe? Kontaktiere den Support.",
  "language": "Sprache",
  "members_one": "Dein Team hat {{count}} Mitglied.",
  "members_other": "Dein Team hat {{count}} Mitglieder."
}
JSON
cat > lib/i18n/server.ts <<'TS'
import { createInstance } from "i18next";
import de from "@/messages/de.json";
import en from "@/messages/en.json";
import es from "@/messages/es.json";
import { currentLanguage } from "./language";

/** A translate function for this request's language. */
export async function getT() {
  const lang = await currentLanguage();
  const i18n = createInstance();
  await i18n.init({
    lng: lang,
    fallbackLng: "en",
    resources: { en: { translation: en }, es: { translation: es }, de: { translation: de } },
    interpolation: { escapeValue: false },
  });
  return { t: i18n.t, lang };
}
TS
cat > app/layout.tsx <<'TS'
import { currentLanguage } from "@/lib/i18n/language";

export const metadata = { title: "Acme", description: "Acme team workspace" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang={await currentLanguage()}>
      <body>{children}</body>
    </html>
  );
}
TS
cat > app/page.tsx <<'TS'
import { getUsers } from "@/lib/db";
import { LanguageSwitcher } from "./components/LanguageSwitcher";
import { getT } from "@/lib/i18n/server";

export default async function Home() {
  const users = await getUsers();
  const { t, lang } = await getT();
  return (
    <main>
      <header>
        <strong>Acme</strong>
        <nav>
          <a href="/settings">{t("settings")}</a> <a href="/billing">{t("billing")}</a>{" "}
          <LanguageSwitcher current={lang} label={t("language")} />{" "}
          <button type="button">{t("signOut")}</button>
        </nav>
      </header>
      <h1>{t("welcome")}</h1>
      <p>{t("members", { count: users.length })}</p>
      <button type="button">{t("invite")}</button>
      <ul>
        {users.map((u) => (
          <li key={u.id}>
            {u.name} ({u.email})
          </li>
        ))}
      </ul>
      <footer>{t("help")}</footer>
    </main>
  );
}
TS
