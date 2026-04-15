# 🎨 Design System — Dexterity Packing Challenge

> **Purpose**: Reference document for all UI/UX decisions when building web dashboards, visualizations, or frontends for this project.  
> **Theme**: Dark-mode-first, data-dense, physics/spatial aesthetic — inspired by mission control dashboards and 3D tooling interfaces.

---

## 1. Design Philosophy

| Principle | Description |
|-----------|-------------|
| **Data-Dense** | Every pixel earns its place. Show metrics, 3D state, and logs simultaneously |
| **Dark-First** | Eyes-friendly for long packing sessions. Light mode optional, never primary |
| **Spatial Clarity** | The UI should feel like controlling a robotic system — precise, technical, confident |
| **Progressive Disclosure** | Show summary first, drill into detail on demand |
| **Real-Time Feel** | Animations and transitions suggest a live, responsive system |

---

## 2. Color Tokens

### Core Palette

```css
:root {
  /* ── Backgrounds ── */
  --bg-primary:        #0a0e14;     /* Main canvas — near-black with blue undertone */
  --bg-secondary:      #111827;     /* Cards, panels, sidebars */
  --bg-tertiary:       #1a2233;     /* Elevated surfaces, modals */
  --bg-surface:        #1e293b;     /* Input fields, code blocks */
  --bg-hover:          #243044;     /* Hover states on interactive surfaces */

  /* ── Text ── */
  --text-primary:      #f1f5f9;     /* High-emphasis text (headings, values) */
  --text-secondary:    #94a3b8;     /* Medium-emphasis (labels, descriptions) */
  --text-muted:        #64748b;     /* Low-emphasis (timestamps, meta) */
  --text-disabled:     #475569;     /* Disabled states */

  /* ── Accent: Cyan (Primary Action) ── */
  --accent-cyan:       #22d3ee;     /* Primary interactive elements */
  --accent-cyan-hover: #06b6d4;     /* Hover state */
  --accent-cyan-muted: rgba(34, 211, 238, 0.12);  /* Background tint */
  --accent-cyan-glow:  rgba(34, 211, 238, 0.25);  /* Box-shadow glow */

  /* ── Semantic: Status Colors ── */
  --status-success:    #34d399;     /* Placed successfully, stable */
  --status-warning:    #fbbf24;     /* Density dropping, caution */
  --status-danger:     #f87171;     /* Unstable, collision, game over */
  --status-info:       #60a5fa;     /* Informational, dev mode */

  /* ── Data Visualization ── */
  --viz-density-low:   #ef4444;     /* <30% density — red */
  --viz-density-mid:   #f59e0b;     /* 30-60% density — amber */
  --viz-density-good:  #22c55e;     /* 60-70% density — green */
  --viz-density-great: #22d3ee;     /* >70% density — cyan */
  --viz-box-placed:    #6366f1;     /* Placed box fill */
  --viz-box-current:   #f59e0b;     /* Current box highlight */
  --viz-box-ghost:     rgba(99, 102, 241, 0.3);  /* Preview/ghost placement */
  --viz-truck-wire:    rgba(148, 163, 184, 0.2); /* Truck wireframe */

  /* ── Borders & Dividers ── */
  --border-subtle:     rgba(255, 255, 255, 0.06);  /* Card borders */
  --border-default:    rgba(255, 255, 255, 0.10);  /* Default borders */
  --border-strong:     rgba(255, 255, 255, 0.16);  /* Focused/active borders */
  --border-accent:     rgba(34, 211, 238, 0.30);   /* Accent borders */
}
```

### Usage Rules

- **Never** use pure black (`#000`) as a background — use `--bg-primary` (#0a0e14)
- **Never** use pure white (`#fff`) for text — use `--text-primary` (#f1f5f9)
- Accent cyan is **reserved for interactive elements** and key metrics only — overuse dilutes impact
- Status colors follow traffic-light convention: green = good, amber = warning, red = bad

---

## 3. Typography

### Font Stack

```css
:root {
  /* Primary: geometric sans for UI */
  --font-sans:   'Inter', 'Outfit', system-ui, -apple-system, sans-serif;
  
  /* Monospace: for data, metrics, code, IDs */
  --font-mono:   'JetBrains Mono', 'Fira Code', 'SF Mono', 'Consolas', monospace;
  
  /* Display: for hero headings only */
  --font-display: 'Space Grotesk', 'Inter', sans-serif;
}
```

### Type Scale

| Token | Size | Weight | Line Height | Use Case |
|-------|------|--------|-------------|----------|
| `--text-display` | 3rem (48px) | 800 | 1.05 | Hero headings, main title |
| `--text-h1` | 2rem (32px) | 700 | 1.2 | Page headings |
| `--text-h2` | 1.5rem (24px) | 700 | 1.3 | Section headings |
| `--text-h3` | 1.125rem (18px) | 600 | 1.4 | Card headings |
| `--text-body` | 0.9375rem (15px) | 400 | 1.6 | Body text |
| `--text-small` | 0.8125rem (13px) | 400 | 1.5 | Secondary info, labels |
| `--text-xs` | 0.6875rem (11px) | 600 | 1.4 | Badges, overlines, tracking-wider uppercase |
| `--text-metric` | 2rem (32px) | 800 | 1.0 | Big number metrics (density %, box count) |
| `--text-mono-sm` | 0.75rem (12px) | 400 | 1.5 | Log output, box IDs |

### Rules
- **Use `--font-mono` for**: density values, box IDs, coordinates, game IDs, API responses, any numeric data
- **Use `--font-sans` for**: labels, descriptions, navigation, buttons
- **Uppercase + letter-spacing (0.1em)** for: overline labels, category tags, section identifiers
- Never go below 11px for any text

```css
/* Google Fonts import */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&family=Space+Grotesk:wght@600;700;800&display=swap');
```

---

## 4. Spacing & Layout

### Spacing Scale (8px base)

```css
:root {
  --space-1:  0.25rem;   /*  4px */
  --space-2:  0.5rem;    /*  8px */
  --space-3:  0.75rem;   /* 12px */
  --space-4:  1rem;      /* 16px */
  --space-5:  1.5rem;    /* 24px */
  --space-6:  2rem;      /* 32px */
  --space-8:  3rem;      /* 48px */
  --space-10: 4rem;      /* 64px */
  --space-12: 5rem;      /* 80px */
}
```

### Layout Patterns

```
┌──────────────────────────────────────────────────────┐
│  Header Bar (fixed, 56px)                            │
├──────────┬───────────────────────────┬────────────────┤
│ Sidebar  │   3D Viewport             │  Stats Panel   │
│ (240px)  │   (flex: 1)               │  (320px)       │
│          │                           │                │
│ - Games  │   ┌─────────────────────┐ │  Density: 72%  │
│ - Config │   │  Truck 3D View      │ │  Boxes:  145   │
│ - Logs   │   │  (Three.js/Plotly)  │ │  Max X:  1.8m  │
│          │   │                     │ │  Status: ✓     │
│          │   └─────────────────────┘ │                │
│          │                           │  [Stop Game]   │
├──────────┴───────────────────────────┴────────────────┤
│  Log Console (collapsible, 200px)                     │
└──────────────────────────────────────────────────────┘
```

### Grid Rules
- Use **CSS Grid** for page layout (sidebar + main + panel)
- Use **Flexbox** for component internals
- Max content width: `1400px` for dashboards, `900px` for documentation
- Minimum supported width: `1024px` (this is a desktop tool, not mobile)

---

## 5. Component Specifications

### 5.1 Metric Cards

The primary way to display KPIs (density, box count, max_x, etc.)

```
┌─────────────────────────┐
│ PACKING DENSITY          │  ← overline label (--text-xs, uppercase, --text-muted)
│ 72.4%                    │  ← value (--text-metric, --font-mono, --accent-cyan)
│ ▲ +3.2% from last game   │  ← delta (--text-small, --status-success)
└─────────────────────────┘
```

```css
.metric-card {
  background: var(--bg-secondary);
  border: 1px solid var(--border-subtle);
  border-radius: 12px;
  padding: var(--space-5);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
.metric-card:hover {
  border-color: var(--border-accent);
  box-shadow: 0 0 20px var(--accent-cyan-muted);
}
.metric-card__label {
  font: 600 var(--text-xs) var(--font-sans);
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.1em;
  margin-bottom: var(--space-2);
}
.metric-card__value {
  font: 800 2rem var(--font-mono);
  color: var(--text-primary);
  line-height: 1;
}
.metric-card__value--accent {
  color: var(--accent-cyan);
}
```

### 5.2 Buttons

```css
/* ── Primary (Cyan) ── */
.btn-primary {
  background: var(--accent-cyan);
  color: #0a0e14;
  font: 600 0.875rem var(--font-sans);
  padding: 0.625rem 1.5rem;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}
.btn-primary:hover {
  background: var(--accent-cyan-hover);
  box-shadow: 0 0 16px var(--accent-cyan-glow);
  transform: translateY(-1px);
}

/* ── Secondary (Ghost) ── */
.btn-secondary {
  background: transparent;
  color: var(--text-primary);
  font: 600 0.875rem var(--font-sans);
  padding: 0.625rem 1.5rem;
  border: 1px solid var(--border-default);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}
.btn-secondary:hover {
  border-color: var(--border-strong);
  background: var(--bg-hover);
}

/* ── Danger ── */
.btn-danger {
  background: rgba(248, 113, 113, 0.12);
  color: var(--status-danger);
  border: 1px solid rgba(248, 113, 113, 0.3);
  /* same padding/font as primary */
}
.btn-danger:hover {
  background: rgba(248, 113, 113, 0.2);
}
```

### 5.3 Data Tables (Game History, Box Logs)

```css
.data-table {
  width: 100%;
  border-collapse: collapse;
  font: 400 0.8125rem var(--font-mono);
}
.data-table thead th {
  font: 600 0.6875rem var(--font-sans);
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.08em;
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--border-default);
  text-align: left;
}
.data-table tbody td {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--border-subtle);
  color: var(--text-secondary);
}
.data-table tbody tr:hover {
  background: var(--bg-hover);
}
```

### 5.4 Console/Log Panel

```css
.console {
  background: #0d1117;
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  padding: var(--space-3);
  font: 400 0.75rem/1.6 var(--font-mono);
  color: var(--text-secondary);
  overflow-y: auto;
  max-height: 300px;
}
.console__line--success { color: var(--status-success); }
.console__line--warning { color: var(--status-warning); }
.console__line--error   { color: var(--status-danger); }
.console__line--info    { color: var(--status-info); }
.console__timestamp {
  color: var(--text-muted);
  margin-right: var(--space-2);
}
```

### 5.5 Status Badges

```css
.badge {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  font: 600 0.6875rem var(--font-sans);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  padding: 0.25rem 0.75rem;
  border-radius: 6px;
}
.badge--success {
  background: rgba(52, 211, 153, 0.12);
  color: var(--status-success);
  border: 1px solid rgba(52, 211, 153, 0.25);
}
.badge--warning {
  background: rgba(251, 191, 36, 0.12);
  color: var(--status-warning);
  border: 1px solid rgba(251, 191, 36, 0.25);
}
.badge--danger {
  background: rgba(248, 113, 113, 0.12);
  color: var(--status-danger);
  border: 1px solid rgba(248, 113, 113, 0.25);
}
.badge--info {
  background: rgba(96, 165, 250, 0.12);
  color: var(--status-info);
  border: 1px solid rgba(96, 165, 250, 0.25);
}
```

### 5.6 Progress / Density Bar

```css
.density-bar {
  height: 8px;
  background: var(--bg-surface);
  border-radius: 4px;
  overflow: hidden;
  position: relative;
}
.density-bar__fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.6s cubic-bezier(0.22, 1, 0.36, 1);
  /* Color set dynamically based on value */
}
.density-bar__fill--low   { background: var(--viz-density-low); }
.density-bar__fill--mid   { background: var(--viz-density-mid); }
.density-bar__fill--good  { background: var(--viz-density-good); }
.density-bar__fill--great { 
  background: linear-gradient(90deg, var(--viz-density-good), var(--accent-cyan));
  box-shadow: 0 0 12px var(--accent-cyan-glow);
}
```

---

## 6. Effects & Micro-Interactions

### Glassmorphism (for floating panels)

```css
.glass-panel {
  background: rgba(17, 24, 39, 0.75);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid var(--border-subtle);
  border-radius: 16px;
}
```

### Glow Effect (for active/important elements)

```css
.glow-cyan {
  box-shadow: 
    0 0 8px var(--accent-cyan-muted),
    0 0 24px var(--accent-cyan-glow),
    inset 0 0 8px var(--accent-cyan-muted);
}
```

### Transitions

```css
/* Standard transition for all interactive elements */
--transition-fast:   150ms cubic-bezier(0.4, 0, 0.2, 1);
--transition-normal: 250ms cubic-bezier(0.4, 0, 0.2, 1);
--transition-smooth: 400ms cubic-bezier(0.22, 1, 0.36, 1);

/* Use --transition-smooth for: density bar fills, layout changes, panels opening */
/* Use --transition-normal for: hover states, border changes, color changes */
/* Use --transition-fast for: active/pressed states, tooltips */
```

### Keyframes

```css
/* Pulse for live indicators */
@keyframes pulse-dot {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(0.85); }
}

/* Fade in for new elements */
@keyframes fade-up {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}

/* Glow pulse for important metrics */
@keyframes glow-pulse {
  0%, 100% { box-shadow: 0 0 8px var(--accent-cyan-muted); }
  50%      { box-shadow: 0 0 20px var(--accent-cyan-glow); }
}

/* Skeleton loading shimmer */
@keyframes shimmer {
  0%   { background-position: -200% 0; }
  100% { background-position: 200% 0; }
}
.skeleton {
  background: linear-gradient(90deg, var(--bg-surface) 25%, var(--bg-hover) 50%, var(--bg-surface) 75%);
  background-size: 200% 100%;
  animation: shimmer 1.5s ease-in-out infinite;
  border-radius: 6px;
}
```

---

## 7. 3D Viewport Styling

When embedding a 3D truck visualization (Three.js, Plotly, or similar):

```css
.viewport-3d {
  background: #080c12;
  border: 1px solid var(--border-subtle);
  border-radius: 12px;
  overflow: hidden;
  position: relative;
}

/* Overlay controls (camera reset, zoom, etc.) */
.viewport-3d__controls {
  position: absolute;
  top: var(--space-3);
  right: var(--space-3);
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.viewport-3d__btn {
  width: 36px;
  height: 36px;
  background: rgba(17, 24, 39, 0.8);
  backdrop-filter: blur(8px);
  border: 1px solid var(--border-default);
  border-radius: 8px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all var(--transition-normal);
}
.viewport-3d__btn:hover {
  color: var(--text-primary);
  border-color: var(--accent-cyan);
  background: rgba(34, 211, 238, 0.08);
}
```

### 3D Color Rules
| Element | Color | Opacity |
|---------|-------|---------|
| Truck walls (wireframe) | `#94a3b8` | 0.15 |
| Truck floor | `#1e293b` | 0.4 |
| Placed boxes | `#6366f1` (indigo) | 0.85 |
| Current box (being placed) | `#f59e0b` (amber) | 0.9 + pulse animation |
| Ghost/preview placement | `#6366f1` | 0.25 |
| Support contact areas | `#22c55e` | 0.3 |
| Unstable boxes (moved >5cm) | `#f87171` | 0.9 + glow |
| Grid lines (floor) | `#334155` | 0.3 |

---

## 8. Responsive Breakpoints

```css
/* Desktop-first (this is a power tool, not a mobile app) */
--bp-wide:    1440px;   /* Full layout with spacious panels */
--bp-desktop: 1280px;   /* Standard desktop — default target */
--bp-compact: 1024px;   /* Collapsed sidebar, stacked panels */
--bp-tablet:   768px;   /* Hide sidebar, single column */

@media (max-width: 1024px) {
  /* Stack stats panel below viewport */
  /* Collapse sidebar to icons only */
}
@media (max-width: 768px) {
  /* Single column, tab-based navigation */
  /* 3D viewport full-width */
}
```

---

## 9. Iconography

Use **Lucide Icons** (`lucide.dev`) — consistent, clean, MIT licensed.

```html
<script src="https://unpkg.com/lucide@latest/dist/umd/lucide.min.js"></script>
```

Key icons for this project:
| Concept | Icon Name |
|---------|-----------|
| Start game | `play` |
| Stop game | `square` |
| Box/Package | `package` |
| Truck | `truck` |
| Density metric | `bar-chart-3` |
| Settings | `settings` |
| Refresh/Retry | `refresh-cw` |
| Status OK | `check-circle` |
| Warning | `alert-triangle` |
| Error | `x-circle` |
| Leaderboard | `trophy` |
| Clock/Timer | `clock` |

---

## 10. Shadows & Elevation

```css
:root {
  --shadow-sm:   0 1px 2px rgba(0,0,0,0.3), 0 1px 3px rgba(0,0,0,0.2);
  --shadow-md:   0 4px 6px rgba(0,0,0,0.3), 0 2px 4px rgba(0,0,0,0.2);
  --shadow-lg:   0 10px 15px rgba(0,0,0,0.3), 0 4px 6px rgba(0,0,0,0.2);
  --shadow-xl:   0 20px 25px rgba(0,0,0,0.4), 0 8px 10px rgba(0,0,0,0.3);
  --shadow-glow: 0 0 20px var(--accent-cyan-glow);
}
```

| Level | Use Case | Token |
|-------|----------|-------|
| 0 | Flat on surface | No shadow |
| 1 | Cards, panels | `--shadow-sm` |
| 2 | Dropdowns, popovers | `--shadow-md` |
| 3 | Modals, floating panels | `--shadow-lg` |
| 4 | Tooltips, toasts | `--shadow-xl` |

---

## 11. Do's and Don'ts

### ✅ DO
- Use CSS custom properties for all colors — never hardcode hex values inline
- Use `--font-mono` for ANY numeric value, coordinate, or measurement
- Add `transition` to every interactive element (buttons, cards, links)
- Use semantic status colors consistently (green=good, amber=caution, red=bad)
- Use glassmorphism for floating overlays on the 3D viewport
- Keep the 3D viewport as the visual centerpiece
- Add loading skeletons while fetching API data
- Use `gap` in flex/grid instead of margin hacks

### ❌ DON'T
- Don't use rounded corners > 16px (except full-round pills/avatars)
- Don't use colored backgrounds for cards — use `--bg-secondary` with colored borders
- Don't use more than 2 font families on the same page
- Don't animate layout (width/height) — animate `transform` and `opacity` only
- Don't use opacity < 0.5 for any essential text
- Don't put borders on both sides of adjacent elements (double borders)
- Don't use generic browser alert/confirm dialogs — use styled modals
- Don't use pure CSS gradients as backgrounds — keep backgrounds flat/solid

---

## 12. Sample Implementation Snippet

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>DexPacker Dashboard</title>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    
    body {
      font-family: var(--font-sans);
      background: var(--bg-primary);
      color: var(--text-primary);
      min-height: 100vh;
    }

    /* ... paste all CSS custom properties from Section 2-6 above ... */

    .dashboard {
      display: grid;
      grid-template-columns: 240px 1fr 320px;
      grid-template-rows: 56px 1fr 200px;
      height: 100vh;
      gap: 1px;
      background: var(--border-subtle);
    }

    .header {
      grid-column: 1 / -1;
      background: var(--bg-secondary);
      display: flex;
      align-items: center;
      padding: 0 var(--space-5);
      gap: var(--space-4);
    }

    .sidebar    { background: var(--bg-secondary); padding: var(--space-4); overflow-y: auto; }
    .viewport   { background: #080c12; position: relative; }
    .stats      { background: var(--bg-secondary); padding: var(--space-4); overflow-y: auto; }
    .console    { grid-column: 1 / -1; }
  </style>
</head>
<body>
  <div class="dashboard">
    <header class="header">
      <h1 style="font: 700 1.125rem var(--font-sans);">DexPacker</h1>
      <div class="badge badge--success">● Live</div>
    </header>
    <aside class="sidebar"><!-- nav --></aside>
    <main class="viewport"><!-- 3D view --></main>
    <section class="stats">
      <div class="metric-card">
        <div class="metric-card__label">Packing Density</div>
        <div class="metric-card__value metric-card__value--accent">72.4%</div>
      </div>
    </section>
    <div class="console"><!-- logs --></div>
  </div>
</body>
</html>
```

---

*Generated for the Dexterity Foresight Packing Challenge project. Reference this document for all future UI work.*
