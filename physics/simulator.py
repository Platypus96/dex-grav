"""
Analytical stability checker for the Dexterity Packing Challenge.

In compete mode, boxes settle under gravity so their positions and orientations
shift slightly from where we placed them. This checker accounts for that by:
1. Using generous Z-tolerance (5cm) when matching support surfaces
2. Accepting ANY box whose top face is near the new box's bottom (not just exact match)
3. Using center-of-mass stability as a secondary check
"""

import math
from typing import List, Dict, Tuple, Optional


def _rotated_half_extents(dims, quat_wxyz):
    """Compute AABB half-extents for a box rotated by quaternion [w,x,y,z]."""
    hx, hy, hz = dims[0] / 2.0, dims[1] / 2.0, dims[2] / 2.0
    qw, qx, qy, qz = quat_wxyz
    
    # Rotation matrix from quaternion
    rm00 = 1.0 - 2.0*qy*qy - 2.0*qz*qz
    rm01 = 2.0*qx*qy - 2.0*qz*qw
    rm02 = 2.0*qx*qz + 2.0*qy*qw
    rm10 = 2.0*qx*qy + 2.0*qz*qw
    rm11 = 1.0 - 2.0*qx*qx - 2.0*qz*qz
    rm12 = 2.0*qy*qz - 2.0*qx*qw
    rm20 = 2.0*qx*qz - 2.0*qy*qw
    rm21 = 2.0*qy*qz + 2.0*qx*qw
    rm22 = 1.0 - 2.0*qx*qx - 2.0*qy*qy
    
    rhx = abs(rm00*hx) + abs(rm01*hy) + abs(rm02*hz)
    rhy = abs(rm10*hx) + abs(rm11*hy) + abs(rm12*hz)
    rhz = abs(rm20*hx) + abs(rm21*hy) + abs(rm22*hz)
    return rhx, rhy, rhz


class StabilityChecker:
    """
    Analytical stability checker that works with gravity-settled boxes.
    """
    
    def __init__(self, support_threshold: float = 0.40):
        self.support_threshold = support_threshold

    def check_stability(self, placed_boxes: List[Dict],
                        new_center: List[float],
                        new_dims: Tuple[float, float, float],
                        new_mass: float = 1.0) -> Dict:
        """
        Check if a proposed placement is stable given the current stack state.
        
        Uses a generous 5cm Z-tolerance to handle gravity settling, and
        checks that the center of mass is above the support polygon.
        """
        lx, ly, lz = new_dims
        cx, cy, cz = new_center
        x1 = cx - lx / 2.0
        y1 = cy - ly / 2.0
        z1 = cz - lz / 2.0  # bottom of new box

        # On the floor — always stable
        if z1 < 0.02:
            return {'stable': True, 'support_fraction': 1.0}

        base_area = lx * ly
        if base_area < 1e-9:
            return {'stable': False, 'support_fraction': 0.0}

        supported_area = 0.0
        support_boxes = []

        for box in placed_boxes:
            bc = box['position']
            bd = box['dimensions']
            
            # Compute AABB of the placed box accounting for its rotation
            if 'orientation_wxyz' in box:
                bhx, bhy, bhz = _rotated_half_extents(bd, box['orientation_wxyz'])
            else:
                bhx, bhy, bhz = bd[0]/2.0, bd[1]/2.0, bd[2]/2.0
            
            bx1 = bc[0] - bhx
            by1 = bc[1] - bhy
            bz2 = bc[2] + bhz  # top of placed box
            bx2 = bc[0] + bhx
            by2 = bc[1] + bhy

            # Check if the top of this placed box is near the bottom of the new box
            # Use 5cm tolerance to handle gravity settling
            if abs(bz2 - z1) < 0.05:
                # Calculate XY overlap area
                overlap_x = max(0, min(x1 + lx, bx2) - max(x1, bx1))
                overlap_y = max(0, min(y1 + ly, by2) - max(y1, by1))
                overlap_area = overlap_x * overlap_y

                if overlap_area > 0:
                    supported_area += overlap_area
                    support_boxes.append({
                        'bx1': bx1, 'bx2': bx2,
                        'by1': by1, 'by2': by2
                    })

        support_fraction = min(supported_area / base_area, 1.0)
        
        # Check COM is above support polygon
        com_stable = False
        if support_boxes:
            # Direct: is center above any support box?
            for b in support_boxes:
                if b['bx1'] <= cx <= b['bx2'] and b['by1'] <= cy <= b['by2']:
                    com_stable = True
                    break
            # Allow 25% overhang if COM is close to support
            if not com_stable:
                for b in support_boxes:
                    dx = max(b['bx1'] - cx, 0, cx - b['bx2'])
                    dy = max(b['by1'] - cy, 0, cy - b['by2'])
                    if math.sqrt(dx*dx + dy*dy) < 0.25 * min(lx, ly):
                        com_stable = True
                        break
        else:
            com_stable = (z1 < 0.02)

        stable = (support_fraction >= self.support_threshold) and com_stable

        return {
            'stable': stable,
            'support_fraction': round(support_fraction, 3),
            'com_stable': com_stable,
        }

    def cleanup(self):
        """No-op for compatibility."""
        pass
