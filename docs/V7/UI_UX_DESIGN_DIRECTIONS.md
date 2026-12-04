# CREED V7 — Three Visual Directions & Selected Identity

**Goal:** Give CREED an unmistakable, refined personal-system identity on macOS—neither a ChatGPT/Claude sidebar clone nor a generic neon/blue-black AI dashboard.

---

## Direction 1: "Obsidian Telemetry" (Precision Personal OS) — SELECTED

### Design Rationale
Evolves CREED's signature obsidian/graphite + controlled crimson identity into a calm, architectural macOS instrument. Instead of sci-fi clutter or generic rounded cards, it uses matte stepped charcoal surfaces, crisp 1px structural hairlines, generous negative space, native SF Pro typography for human prose, and SF Mono reserved strictly for live status/telemetry.

### Visual Tokens
- **Surfaces:** `#090A0C` (canvas) → `#101216` (rail/panels) → `#161920` (elevated interactive) → `#1E222B` (hover)
- **Ink:** `#F1F3F5` (primary) · `#A3AAB6` (secondary) · `#767E8C` (muted — AAA/AA contrast compliant)
- **Accent:** `#E03E3E` (controlled crimson — active focus, intelligence core pulse, primary action only)
- **Semantic:** `#10B981` (verified/listening) · `#F59E0B` (approval/caution) · `#38BDF8` (executing tool/info)
- **Typography:** SF Pro Display / SF Pro Text (`13.5px–22px`) for reading & UI; SF Mono (`10.5px–11px`) only for status badges, keyboard hints, and metrics.

### Layout Concept (macOS Left Navigation Rail + Focused Canvas)
```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ ● ● ●   CREED  ·  Personal Intelligence         [Local: qwen2.5:7b]  [⌘K]   │
├──────────────┬───────────────────────────────────────────────────────────────┤
│              │                                                               │
│  ◉ Home   ⌘1 │                 ╭───────────────────────────╮                 │
│  ◎ Chat   ⌘2 │                 │   7-STATE INTELLIGENCE    │                 │
│  ◫ Work   ⌘3 │                 │    DOT-LATTICE + HALO     │                 │
│  ⚡ Auto  ⌘4 │                 │      READY · LOCAL        │                 │
│  ⚙ Set    ⌘5 │                 ╰───────────────────────────╯                 │
│              │                                                               │
│  ──────────  │   [ Ask CREED anything, attach a PDF, or plan revision... ▶ ] │
│  Model       │                                                               │
│  qwen2.5:7b  │   ┌─ TODAY'S BRIEFING ──────┐  ┌─ QUICK ACTIONS ───────────┐  │
│  Local · OK  │   │ • 2 tasks due today     │  │ • Summarize a chapter PDF │  │
│              │   │ • 1 pending approval    │  │ • Plan 3-day revision     │  │
│              │   │ • Recent: Physics Ch.4  │  │ • Inspect code project    │  │
│              │   └─────────────────────────┘  └───────────────────────────┘  │
└──────────────┴───────────────────────────────────────────────────────────────┘
```

### Central Intelligence Core (7 Distinct Functional States)
1. **Idle:** Calm slow-breathing neutral silver-graphite lattice with subtle crimson horizon ring.
2. **Listening:** Expanding concentric emerald-white acoustic rings driven by mic level.
3. **Thinking:** Tightly orbiting crimson-ember harmonic wave with inner reasoning pulse.
4. **Executing:** Directional cyan-crimson orbital ticks indicating active tool execution.
5. **Waiting for Approval:** Steady amber double-bracket halo signaling paused human decision.
6. **Responding:** Smooth luminous white-crimson stream cadence synchronized to output.
7. **Error:** Brief muted red fracture ring with clear recovery message beneath.

---

## Direction 2: "Porcelain Studio" (Warm Daylight Academic Notebook)

### Design Rationale
Inspired by physical notebooks, Dieter Rams instruments, and Apple's daylight editorial craft. Uses warm alabaster paper (`#F5F3EE`), deep ink (`#171717`), muted sage/forest accent (`#2A6F4E`), and a top segmented navigation pill bar.

### Layout Concept
```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ ● ● ●   CREED        [ Home | Chat | Workspace | Automations | Settings ]    │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│                       (  Organic Ink-Ripple Core  )                          │
│                   "What are we working on today, Kartik?"                    │
│              [ Type a request or drop a chapter PDF here...  ▶ ]             │
│                                                                              │
│        Recent Notes          │        Study Plan          │     Tasks        │
└──────────────────────────────┴────────────────────────────┴──────────────────┘
```
- **Strengths:** Extremely calm for daylight reading; zero "AI dashboard" cliché.
- **Trade-offs:** Clashes with dark-only personal app preference and late-night study ergonomics; loses CREED's established obsidian/crimson visual heritage.

---

## Direction 3: "Phosphor Grid" (Swiss Monochrome Technical Workbench)

### Design Rationale
Pure `#000000` canvas, razor-sharp `1px` white/gray grid lines, zero border-radius, amber phosphor (`#F59E0B`) active highlights, and split command-first panes modeled after high-precision laboratory instruments.

### Layout Concept
```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ CREED // V7.0    | HOME | CHAT | WORKSPACE | AUTOMATIONS | SETTINGS | [⌘K]   │
├──────────────────┼───────────────────────────────────────────────────────────┤
│ STATUS: IDLE     │  >>> ASK CREED OR RUN COMMAND __________________________  │
│ MODEL:  MLX/7B   ├───────────────────────────────────────────────────────────┤
│ TASKS:  02       │  [ GEOMETRIC WIREFRAME OSCILLOSCOPE CORE ]                │
│ APPR:   00       │                                                           │
└──────────────────┴───────────────────────────────────────────────────────────┘
```
- **Strengths:** Ultra-crisp, unmistakably non-ChatGPT, very high information density.
- **Trade-offs:** Feels intimidating and overly technical for everyday student reading, long-form study summaries, and approachable daily use.

---

## Selection Decision: Direction 1 ("Obsidian Telemetry")

**Why Direction 1 wins for CREED V7:**
1. **Unmistakable Identity:** Preserves and elevates CREED's obsidian + controlled crimson signature instead of looking like ChatGPT (neutral gray chat list), Claude (warm beige chat), or a generic neon dashboard.
2. **macOS Native Feel:** A slim 196px left navigation rail with `⌘1`–`⌘5` shortcuts, native menu bar, and clean breathing room matches modern macOS desktop ergonomics while staying unmistakably CREED.
3. **Built for Long Student Sessions:** Dark matte surfaces (`#090A0C` / `#101216`) with high-contrast SF Pro typography (`#F1F3F5`) reduce eye strain during night study sessions while keeping the 7-state Intelligence Core alive, meaningful, and lightweight on Apple Silicon.
4. **Zero Functionality Loss:** Cleanly houses every working V6 capability inside 5 intuitive destinations (`Home`, `Chat`, `Workspace`, `Automations`, `Settings`) with clear sub-navigation where needed.
