---
name: saas-ui-redesign
description: Redesign the Factory Inventory Management Vue 3 frontend into a modern SaaS-style interface with a left vertical navigation sidebar (replacing the top nav bar), consistent spacing via design tokens, and a polished professional look. Use only when explicitly invoked to redesign or modernize the client UI layout.
disable-model-invocation: true
---

# SaaS UI Redesign (Inventory Management Client)

Redesign this app's Vue 3 frontend (`client/`) from its current top-nav layout into a modern SaaS interface with a persistent **left vertical sidebar**, consistent spacing, and a polished, professional look — while preserving all existing functionality (routing, filters, i18n, auth/profile, modals).

## Mandatory Rules

- **Delegate every `.vue` create/edit to the `vue-expert` subagent** (per repo `CLAUDE.md`). This skill produces the plan and the design spec; `vue-expert` writes the components. Pass it the relevant sections below verbatim.
- **Preserve behavior**: routes in `client/src/main.js`, filters (`FilterBar.vue` + `useFilters`), i18n (`useI18n`, `t()` keys), auth/profile (`ProfileMenu`, `useAuth`), and all modals must keep working.
- **No emojis in UI** (per repo design system). Use inline SVG icons like the existing `FilterBar` reset button.
- **Keep i18n**: never hardcode nav labels — reuse existing `t('nav.*')` keys.
- **Verify in the browser** with Playwright MCP against `http://localhost:3000` (or the active Vite port) after changes.

## Current State (what you're replacing)

- `client/src/App.vue` — `<header class="top-nav">` with horizontal `.nav-tabs` `router-link`s, `LanguageSwitcher`, `ProfileMenu`. Layout is `.app { display: flex; flex-direction: column }`. Global (non-scoped) `<style>` here holds the whole design system.
- `client/src/components/FilterBar.vue` — sticky bar at `top: 70px` (pinned under the 70px top nav). Scoped styles.
- `client/src/main.js` — 6 routes: `/` (Overview/Dashboard), `/inventory`, `/orders`, `/spending` (Finance), `/demand`, `/reports`.
- Nav labels come from `t('nav.overview' | 'inventory' | 'orders' | 'finance' | 'demandForecast')` plus a literal `Reports`.

## Design Tokens (adopt these exact values)

Add these as CSS variables in the global `<style>` of `App.vue`, then reference them everywhere for consistent spacing/color. Values are derived from the existing design so the redesign stays on-brand.

```css
:root {
  /* Color */
  --bg-app: #f8fafc;
  --bg-surface: #ffffff;
  --bg-sidebar: #0f172a;        /* dark slate sidebar for SaaS look */
  --bg-sidebar-hover: #1e293b;
  --bg-sidebar-active: #1d4ed8;
  --border: #e2e8f0;
  --border-strong: #cbd5e1;
  --text-primary: #0f172a;
  --text-secondary: #64748b;
  --text-on-dark: #e2e8f0;
  --text-on-dark-muted: #94a3b8;
  --accent: #2563eb;
  --accent-soft: #eff6ff;

  /* Spacing scale (use ONLY these) */
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-5: 1.25rem;
  --space-6: 1.5rem;
  --space-8: 2rem;

  /* Radius / elevation */
  --radius: 10px;
  --radius-sm: 6px;
  --shadow-sm: 0 1px 3px 0 rgba(0,0,0,0.05);
  --shadow-md: 0 4px 12px rgba(0,0,0,0.06);

  /* Layout */
  --sidebar-width: 248px;
  --sidebar-width-collapsed: 72px;
  --topbar-height: 64px;
}
```

## Target Layout

```
+----------------------------------------------------+
| Sidebar |  Topbar (filters + language + profile)   |
|  (fixed |------------------------------------------|
|  left,  |                                          |
|  full   |         Routed view (main content)       |
|  height)|                                          |
+----------------------------------------------------+
```

- **Sidebar** (`--sidebar-width`, fixed, full viewport height, `--bg-sidebar`): logo/company block at top, vertical nav list of `router-link`s below, optional footer. Each item = icon + label, `--space-3` vertical padding, `--radius-sm`, hover `--bg-sidebar-hover`, active `--bg-sidebar-active`. Use `t('nav.*')` labels.
- **Topbar** (`--topbar-height`, sticky, `--bg-surface`): holds `FilterBar` content, `LanguageSwitcher`, and `ProfileMenu` on the right. Replaces the old top nav's utility area.
- **Content region**: `margin-left: var(--sidebar-width)`; inner padding `var(--space-6) var(--space-8)`; keep the existing `max-width: 1600px` centered container feel.

## Workflow

Copy this checklist and track progress:

```
- [ ] 1. Read current App.vue, FilterBar.vue, main.js, and one view (Dashboard.vue)
- [ ] 2. Confirm route -> nav-label -> icon mapping (6 items)
- [ ] 3. Delegate to vue-expert: create Sidebar.vue
- [ ] 4. Delegate to vue-expert: restructure App.vue (sidebar + topbar shell + tokens)
- [ ] 5. Delegate to vue-expert: reposition FilterBar into the topbar (fix sticky offset)
- [ ] 6. Sweep views for spacing consistency using the spacing scale
- [ ] 7. Verify in browser with Playwright MCP; check every route + responsive
- [ ] 8. Run code-reviewer on the changed .vue files
```

**Step 3 — Sidebar component.** Have `vue-expert` create `client/src/components/Sidebar.vue`:
- Vertical `router-link` list for all 6 routes, active state via `$route.path`.
- Each link: inline SVG icon + `t('nav.*')` label (Reports may stay literal until an i18n key exists).
- Company/logo block reusing `t('nav.companyName')` / `t('nav.subtitle')`.
- Scoped styles referencing the design tokens; dark slate background.

**Step 4 — App shell.** Have `vue-expert` rewrite `App.vue`:
- `.app { display: flex; flex-direction: row; min-height: 100vh }`.
- Render `<Sidebar />` first, then a right column containing the topbar and `<main class="main-content"><router-view /></main>`.
- Move `LanguageSwitcher` and `ProfileMenu` into the topbar.
- Add the `:root` design tokens; refactor existing global styles (cards, stats, tables, badges) to reference the spacing/color variables — do not restyle them beyond spacing/token adoption.
- Keep the `ProfileDetailsModal` / `TasksModal` markup and handlers intact.

**Step 5 — FilterBar.** Have `vue-expert` update `FilterBar.vue`:
- It now lives inside the topbar, not under a 70px nav. Remove/replace `position: sticky; top: 70px` so it aligns with `--topbar-height` (or make the whole topbar sticky and let FilterBar be static within it).
- Keep all filter selects, `useFilters` bindings, and the reset button unchanged.

**Step 6 — Spacing sweep.** In view files (`client/src/views/*.vue`), replace ad-hoc margins/paddings with the spacing scale so gutters between page header, stat grids, and cards are consistent. Don't change data logic or computed properties.

## Consistency Rules (enforce during review)

- Use only the `--space-*` scale for margins/padding/gaps; no stray values like `13px` or `0.9rem`.
- One radius system: `--radius` for cards/panels, `--radius-sm` for controls/nav items.
- Sidebar active item and page accents both use the blue accent family; don't introduce new hues.
- `v-for` nav lists use a stable key (route path), never the array index.
- Every interactive element has a visible hover and focus state.

## Verification

After `vue-expert` finishes, verify with Playwright MCP (servers already run on `:3000` frontend, `:8001` API):
- Navigate to `/`, `/inventory`, `/orders`, `/spending`, `/demand`, `/reports`; confirm the active sidebar item highlights and content loads.
- Confirm filters still drive data, language switch works, and profile/tasks modals open.
- Screenshot at desktop and a narrow width to confirm the sidebar + content layout holds.
- Then run the `code-reviewer` subagent on the changed `.vue` files.
