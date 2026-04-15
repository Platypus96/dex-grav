# PRD: Dexterity Foresight Packing Challenge Agent

## Problem Statement

You're competing in the [Dexterity Foresight API Challenge](https://dexterity.ai/challenge/) — a $50K prize for the best 3D truck-packing agent. The challenge requires:

- **Online bin packing**: boxes arrive one-at-a-time, no re-ordering, no lookahead
- **Physics simulation**: in compete mode, boxes settle under gravity; 3+ boxes displaced >10cm = `unstable` game over
- **Target**: ≥70% IQM packing density across 50 games
- **Truck dimensions**: 2.0m (depth/X) × 2.6m (width/Y) × 2.75m (height/Z)

### Current State (Your `dex.py`)

Your current code has **6 different loader classes** in a single 1584-line file, achieving **~8% density** (15/915 boxes before collapse). The core issues:

| Problem | Impact |
|---------|--------|
| No physics prediction — places boxes assuming they stay put | Boxes settle under gravity, your internal state diverges from reality |
| Limited candidate positions (extremal points only) | Misses valid placements, leaves gaps |
| Support check is too basic (flat overlap only) | Doesn't account for center-of-mass or cantilever instability |
| No box rotation optimization | Only uses identity quaternion or random permutations |
| No heightmap for fast placement | O(n³) search over all candidate points per box |

---

## Research Summary: Existing Tools & Libraries

### 🔧 3D Bin Packing Libraries

| Library | What It Does | Useful For Us? |
|---------|-------------|----------------|
| **[py3dbp](https://github.com/enzoruiz/3DBinPacking)** | Simple heuristic 3D bin packing (offline). `pip install py3dbp` | ⚠️ Partially — offline only, no physics, no online mode. Could study its placement logic |
| **[Google OR-Tools](https://developers.google.com/optimization)** | Constraint programming & MIP solver | ❌ Overkill — designed for offline optimization, not online per-box decisions |
| **Custom Extreme Point implementations** | GitHub repos implementing EP-based heuristics from academic papers | ✅ Yes — the EP algorithm is exactly what we need for candidate position generation |

### 🎮 Physics Engines (for predicting box settling)

| Library | What It Does | Useful For Us? |
|---------|-------------|----------------|
| **[PyBullet](https://pybullet.org/)** | Full rigid body physics simulation. `pip install pybullet` | ✅ **Critical** — can predict where boxes settle before committing to the API |
| **[Pymunk](http://www.pymunk.org/)** | 2D physics (Chipmunk wrapper) | ❌ 2D only |
| **[MuJoCo](https://mujoco.org/)** | High-fidelity physics (DeepMind) | ⚠️ More complex than needed for box stacking |

### 📊 Visualization

| Library | What It Does | Useful For Us? |
|---------|-------------|----------------|
| **[Plotly](https://plotly.com/python/)** | Interactive 3D scatter/mesh plots | ✅ Great for debugging truck layouts |
| **[Matplotlib 3D](https://matplotlib.org/)** | Basic 3D plotting | ✅ Quick visualization |
| **[Open3D](http://www.open3d.org/)** | 3D geometry processing & vis | ⚠️ Heavy dependency for just visualization |

### 🔍 Open Source Solutions for This Challenge

| Finding | Status |
|---------|--------|
| Dexterity official solution | ❌ Not provided — "build your own" is the rule |
| GitHub repos for this challenge | ❌ None found — challenge is still active |
| General 3D online packing papers | ✅ Academic literature on Extreme Point heuristics (Crainic et al.) |

### 🤖 MCPs / CLIs / APIs

| Tool | Relevance |
|------|-----------|
| Dexterity REST API | ✅ Already using it — `/start`, `/place`, `/stop`, `/status` |
| No MCP servers found for bin packing | — |
| No specialized CLIs found | — |

---

## Proposed Phased Approach

### Phase 1: Quick Win — Heightmap Packer + PyBullet Predictor ⚡

**Goal**: Get from 8% → 50%+ density by fixing the two biggest problems

> [!IMPORTANT]
> This is the "quick win" phase focused on maximum density improvement with minimal complexity

#### What We Build

```
dex_grav/
├── agent.py              # [NEW] Main game loop (clean, single entry point)  
├── packer/
│   ├── __init__.py       # [NEW]
│   ├── heightmap.py      # [NEW] 2D heightmap-based placement engine
│   └── rotations.py      # [NEW] All 6 valid box orientations + quaternion mapping
├── physics/
│   ├── __init__.py       # [NEW]
│   └── simulator.py      # [NEW] PyBullet-based settling predictor
├── config.py             # [NEW] Truck dims, thresholds, constants
├── requirements.txt      # [NEW] requests, pybullet, numpy, python-dotenv
├── .env                  # [EXISTS] API_KEY=dk_...
└── dex.py                # [KEEP] Original file for reference
```

#### Key Components

**1. Heightmap Packer (`packer/heightmap.py`)**
- Maintains a 2D heightmap grid (discretized Y×X at ~1cm resolution) tracking the highest Z occupied at each (x, y) cell
- For each incoming box, tries all 6 orientations
- For each orientation, scans the heightmap for the position that:
  - Minimizes `max_x` (keeps pack front tight)
  - Maximizes YZ cross-section utilization
  - Has the box resting on a flat surface (all heightmap cells under the box at the same Z)
- This is dramatically faster than your current O(n³) extremal point search

**2. Box Rotations (`packer/rotations.py`)**
- Enumerate all 6 distinct axis-aligned orientations for a box
- Map each `(original_dims, placed_dims)` → quaternion `[w, x, y, z]`
- Filter out orientations that don't fit in the truck

**3. PyBullet Simulator (`physics/simulator.py`)**
- Before sending a placement to the Dexterity API, simulate it locally:
  1. Recreate current truck state (all placed boxes from API response)
  2. Add the new box at proposed position
  3. Step physics for ~500 frames
  4. Check: did any box move >5cm? If yes, reject this placement
- This prevents the `unstable` game-over that killed you at box 15

**4. Agent (`agent.py`)**
- Loads API key from `.env` file via `python-dotenv`
- Clean game loop:
  1. Start game (default: `dev` mode)
  2. For each box: try all 6 rotations × heightmap positions
  3. Pre-validate each candidate with PyBullet
  4. Pick the best stable placement
  5. Send to API, update state from `placed_boxes`
  6. Smart stop: if density starts dropping, call `/stop`

> [!CAUTION]
> **Compete mode is precious** (50 games/day, scores are permanent). ALL development and testing happens in `dev` mode. Compete mode runs ONLY ONCE at the very end after full dev-mode verification.

---

### Phase 2: Optimization — Better Placement Strategy (After Phase 1 works)

- Wall-building heuristic: pack boxes into complete cross-section "walls" (Y×Z slices)
- Lookahead: peek at box dimensions to plan better (we know `boxes_remaining`)
- Weight-aware stacking: heavier boxes on bottom
- Density-tracking stop logic: stop at peak density rather than waiting for collapse

### Phase 3: Advanced — ML/Search-Based (If time permits)

- Monte Carlo Tree Search over placement options
- Reinforcement Learning with the PyBullet sim as the environment
- Offline training → online inference

---

## Open Questions

> [!IMPORTANT]
> Please confirm these before I proceed:

1. **PyBullet dependency**: This requires `pip install pybullet` which includes a C build. Are you OK installing this? (It's ~80MB and is pure pip-installable on Windows)

2. **Python version**: What Python version are you running? (PyBullet needs 3.7+)

3. **API key security**: Your API key is currently hardcoded in the CLI args. Want me to add `.env` file support?

4. **Scope of Phase 1**: Should I:
   - **(A)** Build the complete Phase 1 (heightmap + PyBullet + rotations + agent) — more work but immediately testable
   - **(B)** Start with just heightmap + rotations (no physics), test on `dev` mode first, then add PyBullet

5. **Keep dex.py?**: Your existing file has 6 different algorithms. Should I keep it as-is for reference, or refactor pieces into the new structure?

---

## Verification Plan

### Automated Tests (Dev Mode — unlimited runs)
- Run in `dev` mode (no physics, no rate limit) to validate placement logic
- Compare density output before/after changes
- Unit test the heightmap placement with known box sequences

### Dev Mode Verification — repeat until satisfied
- Run `python agent.py dev` — should see density >50% on first try
- Run multiple dev games to validate consistency
- Tune heightmap resolution, support thresholds, stopping logic
- Compare against your current 8.20% baseline
- **Target**: consistent 65%+ density in dev mode before even thinking about compete

### Compete Mode — ONE run only, at the very end
- Run `python agent.py compete` — single final run after all dev testing passes
- This is permanent and scored on the leaderboard

> API key is loaded automatically from `.env` (no CLI arg needed)
