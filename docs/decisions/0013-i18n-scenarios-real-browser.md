# 0013: i18n scenarios: graded in headless Chromium, structural checks only

Date: 2026-12-22 · Milestone: M5 · Status: accepted

## Context
The i18n scenarios ask the agent to add Spanish and German to an English app. Every
library wires translations in differently: react-i18next initialises a module, react-intl
and Lingui need a provider, next-intl hooks into the Next.js build, and many apps load
translation files over HTTP at runtime (i18next-http-backend). The wording of a translation
differs from one run to the next, so the hidden tests can't compare text.

## Decision
- **Real browser.** Both verifiers install Playwright 1.66.1 with Chromium (in
  `/opt/hidden`, outside the app) and drive the app the way a user's browser would. jsdom
  was the cheaper option, but Node's `fetch` can't load relative URLs, so apps that fetch
  `/locales/es.json` would fail through no fault of their own.
- **ts-vite-react: a `setLanguage()` stub.** The overlay adds `src/i18n.ts` with
  `setLanguage(lang: "en" | "es" | "de")` ("switches the whole UI to `lang` while the app is
  running; the language picker calls this"). The verifier runs the app's own Vite dev
  server, so build plugins the agent added (Lingui macros, Paraglide) apply, then calls
  `setLanguage` through `import("/src/i18n.ts")` in the page: Vite serves it as the same
  module instance the app uses.
- **ts-next: the browser's language.** A server-rendered Next.js app has no one client
  function to call, so the prompts ask for the visitor's browser language by default plus a
  switcher, and the verifier runs `next build` and `next start` and opens `/` with the
  browser locale set to `en-US`, `es-ES` and `de-DE` (Accept-Language and
  `navigator.language`). Redirects are followed, so locale-prefixed routing (`/es`) passes
  when `/` redirects. A failed `next build` (including type errors) scores 0.
- **What passes.** For Spanish and German: none of the fixture's English UI strings remain
  (visible text plus `placeholder`, `aria-label` and `title`), the user data and the count
  are still shown, at least one common word of the language appears (for example
  "mensaje", "Nachricht", "Einstellungen"), and the two languages differ. English must
  still be English: at start and after switching back (vite), or for an `en-US` browser
  (next).
- **References.** ts-vite-react: react-i18next, react-intl, and no library (a typed
  dictionary with `Intl.PluralRules`). ts-next: next-intl (without i18n routing),
  i18next on the server, and no library. All share the same Accept-Language
  negotiation on ts-next.

## Limits
- Translation quality is not judged. Text that contains one listed word and none of the
  English strings passes even if the rest is poor.
- Plurals: the page shows one count (3), so plural forms other than "other" are not tested.
- The visible language picker is not tested in either stack. On ts-vite-react only
  `setLanguage()` is; on ts-next only browser-language detection is.
- Brand and user names ("Acme", "Dana", "Ada Park") are expected to stay as they are; an
  app that translated them would fail the data check.
- Hosted translation services (DeepL, Google Translate, the Shipi18n API) can't be used
  inside the agent sandbox: its network allows only the package registry and there is no
  key. An agent can still install them or write code that calls them at build time; such
  code is graded on what the page shows, so it passes only if translations were also
  written to the repo. The Shipi18n CLI's `check` command works offline.
