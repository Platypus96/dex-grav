"""
Pure-Python physics stability predictor.

Since PyBullet requires Visual C++ Build Tools, this module provides
an analytical stability checker that doesn't need any C dependencies.

It checks:
1. Support area — does the box have enough base area supported underneath?
2. Center of mass — is the box's center of mass above its support polygon?
3. Cantilever detection — reject boxes that overhang too much

This works well because the Dexterity API uses axis-aligned boxes and
gravity only acts along Z. We don't need a full rigid-body sim.
"""

import math
from typing import List, Dict, Tuple, Optional


class StabilityChecker:
    """
    Analytical stability checker for box stacking.

    Checks if a proposed box placement will be physically stable
    based on support area analysis. No external dependencies needed.
    """

    def __init__(self, support_threshold: float = 0.50):
        """
        Args:
            support_threshold: minimum fraction of base area that must be
                              supported (0.0 to 1.0). Default 50%.
        """
        self.support_threshold = support_threshold

    def check_stability(self, placed_boxes: List[Dict],
                        new_center: List[float],
                        new_dims: Tuple[float, float, float],
                        new_mass: float = 1.0) -> Dict:
        """
        Check if a proposed placement is stable.

        Args:
            placed_boxes: list of already placed boxes from API
            new_center: [x, y, z] center of proposed box
            new_dims: (lx, ly, lz) dimensions in placed orientation
            new_mass: weight of the box (unused for now)

        Returns:
            Dict with 'stable' bool and diagnostic info
        """
        lx, ly, lz = new_dims
        cx, cy, cz = new_center

        # Corner coordinates
        x1 = cx - lx / 2.0
        y1 = cy - ly / 2.0
        z1 = cz - lz / 2.0

        # If on the floor, always stable
        if z1 < 0.01:
            return {
                'stable': True,
                'support_fraction': 1.0,
                'support_type': 'floor',
                'settled_position': new_center,
                'max_displacement': 0.0,
            }

        # Calculate support from boxes underneath
        base_area = lx * ly
        if base_area < 1e-9:
            return {'stable': False, 'support_fraction': 0.0,
                    'support_type': 'zero_area', 'settled_position': new_center,
                    'max_displacement': 0.0}

        supported_area = 0.0
        support_boxes = []

        for box in placed_boxes:
            bc = box['position']
            bd = box['dimensions']

            bx1 = bc[0] - bd[0] / 2.0
            by1 = bc[1] - bd[1] / 2.0
            bz2 = bc[2] + bd[2] / 2.0  # top of the placed box
            bx2 = bc[0] + bd[0] / 2.0
            by2 = bc[1] + bd[1] / 2.0

            # Check if top of this box aligns with bottom of new box
            if abs(bz2 - z1) < 0.02:  # 2cm tolerance
                # Calculate XY overlap
                overlap_x = max(0, min(x1 + lx, bx2) - max(x1, bx1))
                overlap_y = max(0, min(y1 + ly, by2) - max(y1, by1))
                overlap_area = overlap_x * overlap_y

                if overlap_area > 0:
                    supported_area += overlap_area
                    support_boxes.append(box)

        support_fraction = supported_area / base_area

        # Check center-of-mass stability
        # The box's center of mass (in XY) should be above the support polygon
        com_stable = self._check_com_stability(
            x1, y1, lx, ly, support_boxes, z1
        )

        stable = (support_fraction >= self.support_threshold) and com_stable

        return {
            'stable': stable,
            'support_fraction': round(support_fraction, 3),
            'com_stable': com_stable,
            'support_type': 'boxes',
            'num_support_boxes': len(support_boxes),
            'settled_position': new_center,
            'max_displacement': 0.0,
        }

    def _check_com_stability(self, x1: float, y1: float,
                              lx: float, ly: float,
                              support_boxes: List[Dict],
                              z_bottom: float) -> bool:
        """
        Check if the center of mass of the box is above its support region.

        For axis-aligned boxes, the COM is at the center. We check if the
        center falls within the convex hull of the support area.

        Simplified: check if the box center (in XY) has support directly
        underneath within a reasonable distance.
        """
        if not support_boxes:
            return z_bottom < 0.01  # Only stable on floor

        cx = x1 + lx / 2.0
        cy = y1 + ly / 2.0

        # Check if the center point has any support underneath
        for box in support_boxes:
            bc = box['position']
            bd = box['dimensions']
            bx1 = bc[0] - bd[0] / 2.0
            by1 = bc[1] - bd[1] / 2.0
            bx2 = bc[0] + bd[0] / 2.0
            by2 = bc[1] + bd[1] / 2.0

            if bx1 <= cx <= bx2 and by1 <= cy <= by2:
                return True

        # Center is not directly above any support box — check if it's close
        # Allow some cantilever (up to 30% overhang)
        for box in support_boxes:
            bc = box['position']
            bd = box['dimensions']
            bx1 = bc[0] - bd[0] / 2.0
            by1 = bc[1] - bd[1] / 2.0
            bx2 = bc[0] + bd[0] / 2.0
            by2 = bc[1] + bd[1] / 2.0

            # Distance from center to nearest edge of support box
            dx = max(bx1 - cx, 0, cx - bx2)
            dy = max(by1 - cy, 0, cy - by2)

            # Allow overhang up to 30% of the box's smallest dimension
            max_overhang = 0.30 * min(lx, ly)
            if math.sqrt(dx * dx + dy * dy) < max_overhang:
                return True

        return False

    def cleanup(self):
        """No-op for compatibility with PhysicsSimulator interface."""
        pass
