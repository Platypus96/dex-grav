"""
Configuration constants for the Dexterity Packing Challenge agent.
"""

# ── Truck Dimensions (meters) ──
TRUCK_DEPTH  = 2.0    # X-axis (loading direction)
TRUCK_WIDTH  = 2.6    # Y-axis
TRUCK_HEIGHT = 2.75   # Z-axis

# ── Heightmap ──
HEIGHTMAP_RESOLUTION = 0.01   # 1cm grid cells
HEIGHTMAP_COLS = int(TRUCK_DEPTH / HEIGHTMAP_RESOLUTION)   # X cells (200)
HEIGHTMAP_ROWS = int(TRUCK_WIDTH / HEIGHTMAP_RESOLUTION)   # Y cells (260)

# ── Physics Simulation ──
PHYSICS_TIMESTEP   = 1.0 / 240.0
PHYSICS_SETTLE_STEPS = 480      # 2 seconds of sim time
PHYSICS_GRAVITY    = -9.81
PHYSICS_DISPLACEMENT_THRESHOLD = 0.05   # 5cm — reject if any box moves more than this
PHYSICS_SOLVER_ITERATIONS = 100

# ── Placement Strategy ──
SUPPORT_MIN_FRACTION = 0.95   # Need 95% of base area supported to prevent ANY torque tilting
DENSITY_STOP_THRESHOLD = 0.80  # Stop if density drops to 80% of peak
MIN_PEAK_FOR_STOP = 0.50       # Only apply stopping logic if peak > 50%

# ── API ──
API_BASE_URL = "https://dexterity.ai/challenge/api"
