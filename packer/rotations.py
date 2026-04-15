"""
Box rotation utilities for the Dexterity Packing Challenge.

Enumerates all 6 distinct axis-aligned orientations for a box and maps
each (original_dims, placed_dims) pair to the correct quaternion [w, x, y, z].

The API uses center-based positions and quaternion orientations.
Coordinate system:
  X = depth (loading direction, 0 → 2.0m)
  Y = width (left → right, 0 → 2.6m)
  Z = height (floor → ceiling, 0 → 2.75m)
"""

from typing import List, Tuple
import math

# Pre-computed quaternions for the 6 axis-aligned box orientations.
# Each maps a permutation of (l, w, h) to a quaternion [w, x, y, z].
#
# Original box dimensions from API: [length, width, height] → placed as (X, Y, Z)
# Identity: (l, w, h)  → [1, 0, 0, 0]
# The 6 permutations correspond to which original axis goes to which truck axis.

SQRT2_INV = 1.0 / math.sqrt(2.0)  # ≈ 0.7071


def get_orientations(dims: List[float]) -> List[Tuple[Tuple[float, float, float], List[float]]]:
    """
    Given original box dimensions [l, w, h], return all distinct axis-aligned
    orientations as (placed_dims, quaternion) pairs.

    Each orientation is a permutation of dimensions that determines which
    original axis maps to X (depth), Y (width), Z (height) in the truck.

    Returns:
        List of ((lx, ly, lz), [qw, qx, qy, qz]) tuples.
        Duplicates are removed (e.g., a cube has only 1 unique orientation).
    """
    l, w, h = dims[0], dims[1], dims[2]

    # All 6 permutations of (l, w, h) with their corresponding quaternions
    candidates = [
        # (placed_x, placed_y, placed_z), quaternion [w, x, y, z]
        ((l, w, h), [1.0, 0.0, 0.0, 0.0]),            # Identity
        ((l, h, w), [SQRT2_INV, SQRT2_INV, 0.0, 0.0]), # 90° around X: swap Y↔Z
        ((w, l, h), [SQRT2_INV, 0.0, 0.0, SQRT2_INV]), # 90° around Z: swap X↔Y
        ((w, h, l), [0.5, 0.5, 0.5, 0.5]),             # Composite rotation
        ((h, l, w), [SQRT2_INV, 0.0, SQRT2_INV, 0.0]), # 90° around Y: swap X↔Z
        ((h, w, l), [0.5, 0.5, -0.5, 0.5]),            # Composite rotation
    ]

    # Remove duplicate orientations (e.g., for cubes or boxes with two equal sides)
    seen = set()
    unique = []
    for placed_dims, quat in candidates:
        # Round to avoid floating point issues
        key = (round(placed_dims[0], 6), round(placed_dims[1], 6), round(placed_dims[2], 6))
        if key not in seen:
            seen.add(key)
            unique.append((placed_dims, quat))

    return unique


def get_fitting_orientations(
    dims: List[float],
    truck_width: float,
    truck_height: float,
    truck_depth: float
) -> List[Tuple[Tuple[float, float, float], List[float]]]:
    """
    Return only the orientations that physically fit within the truck.

    Filters out orientations where:
    - placed_x (depth) > truck_depth
    - placed_y (width) > truck_width
    - placed_z (height) > truck_height
    """
    all_orients = get_orientations(dims)
    fitting = []
    for placed_dims, quat in all_orients:
        lx, ly, lz = placed_dims
        if lx <= truck_depth and ly <= truck_width and lz <= truck_height:
            fitting.append((placed_dims, quat))
    return fitting


def corner_to_center(corner_x: float, corner_y: float, corner_z: float,
                     lx: float, ly: float, lz: float) -> List[float]:
    """Convert corner-based (min x, min y, min z) position to center position for the API."""
    return [
        corner_x + lx / 2.0,
        corner_y + ly / 2.0,
        corner_z + lz / 2.0,
    ]
