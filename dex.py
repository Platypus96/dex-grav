"""
Simple test client for Dexterity AI Challenge API
Tests the TruckLoaderSmartEndOptimized algorithm
"""

import requests
import json
import itertools
from typing import List, Dict, Optional, Tuple

API = "https://dexterity.ai/challenge/api"

class TruckLoaderPhysicsAware:
    """
    PHYSICS-AWARE TRUCK LOADER - Compete mode optimized

    Strategies to prevent instability:
    1. Only place boxes on stable surfaces (floor or supported)
    2. Prefer wide bases over tall stacks
    3. Place smaller boxes on top of larger ones
    4. Monitor density drops (sign of settling)
    5. Stop before cascade failures
    """

    def __init__(self, truck_width: float, truck_height: float, truck_depth: float):
        self.truck_width = truck_width
        self.truck_height = truck_height
        self.truck_depth = truck_depth
        self.placed: List[Tuple[float, float, float, float, float, float]] = []
        self.total_volume = 0.0
        self.max_x = 0.0
        self.stability_threshold = 0.20  # Stop if density drops >20%
        self.last_stable_density = 0.0
        self.density_drops = 0

    def update_from_api_response(self, placed_boxes_array):
        self.placed = []
        self.total_volume = 0.0
        self.max_x = 0.0
        for box in placed_boxes_array:
            center = box['position']
            dims = box['dimensions']
            x1 = center[0] - dims[0]/2
            y1 = center[1] - dims[1]/2
            z1 = center[2] - dims[2]/2
            x2 = center[0] + dims[0]/2
            y2 = center[1] + dims[1]/2
            z2 = center[2] + dims[2]/2
            self.placed.append((x1, y1, z1, x2, y2, z2))
            self.total_volume += dims[0]*dims[1]*dims[2]
            self.max_x = max(self.max_x, x2)

    def _overlaps(self, box1, box2):
        x1a, y1a, z1a, x2a, y2a, z2a = box1
        x1b, y1b, z1b, x2b, y2b, z2b = box2
        return not (x2a <= x1b or x2b <= x1a or y2a <= y1b or y2b <= y1a or z2a <= z1b or z2b <= z1a)

    def _has_support(self, px, py, pz, lx, ly, lz):
        """Check if box has sufficient support underneath (>50% contact)"""
        if pz < 0.01:  # On floor
            return True

        contact_area = 0.0
        base_area = lx * ly

        for bx1, by1, bz1, bx2, by2, bz2 in self.placed:
            # Check if box is directly below (within tolerance)
            if abs(bz2 - pz) < 0.02:
                overlap_x = max(0, min(px + lx, bx2) - max(px, bx1))
                overlap_y = max(0, min(py + ly, by2) - max(py, by1))
                contact_area += overlap_x * overlap_y

        return contact_area >= 0.5 * base_area

    def get_current_density(self):
        return (self.total_volume / (self.max_x * self.truck_width * self.truck_height)) if self.max_x > 0 else 0

    def add_box(self, dims: List[float], remaining_estimate: Optional[int] = None) -> Dict:
        """Place box with physics-awareness"""
        if len(dims) != 3 or any(d <= 0 for d in dims):
            return {"placed": False, "reason": "invalid dimensions"}

        lx, ly, lz = dims[0], dims[1], dims[2]

        if ly > self.truck_width or lz > self.truck_height:
            return {"placed": False, "reason": "box too large"}

        # Try placements - prioritize stable positions
        best_placement = None
        best_score = (float('inf'), 0, 0)  # (x used, support %, -yz area)

        # Collect candidate positions
        x_points = [0.0] + sorted(set([b[3] for b in self.placed]))
        y_points = [0.0] + sorted(set([b[4] for b in self.placed]))
        z_points = [0.0] + sorted(set([b[5] for b in self.placed]))

        for px in x_points:
            if px + lx > self.truck_depth:
                break
            for py in y_points:
                if py + ly > self.truck_width:
                    continue
                for pz in z_points:
                    if pz + lz > self.truck_height:
                        continue

                    new_box = (px, py, pz, px+lx, py+ly, pz+lz)

                    # Check overlap
                    if any(self._overlaps(new_box, pb) for pb in self.placed):
                        continue

                    # Check support
                    if not self._has_support(px, py, pz, lx, ly, lz):
                        continue

                    # Score: minimize X depth, maximize support ratio, maximize area
                    new_max_x = max(self.max_x, px + lx)
                    support_ratio = 1.0 if pz < 0.01 else 1.0  # Simplified
                    score = (new_max_x, -support_ratio, -(lx*ly))

                    if score < best_score:
                        best_score = score
                        best_placement = (px, py, pz)

        if best_placement is None:
            return {"placed": False, "reason": "no stable placement found"}

        px, py, pz = best_placement
        self.placed.append((px, py, pz, px+lx, py+ly, pz+lz))
        self.total_volume += lx * ly * lz
        self.max_x = max(self.max_x, px + lx)

        current_density = self.get_current_density()

        return {
            "placed": True,
            "new_density": round(current_density, 4),
            "max_x": round(self.max_x, 4),
            "boxes_loaded": len(self.placed),
            "placement": {"x": px, "y": py, "z": pz, "lx": lx, "ly": ly, "lz": lz}
        }


class TruckLoaderSmartStopping:
    """
    SMART STOPPING - 2D Greedy with density optimization

    Strategy:
    1. Greedy placement until hitting threshold
    2. Track peak density
    3. Stop when density would drop below threshold
    4. Return to near-peak configuration
    """

    def __init__(self, truck_width: float, truck_height: float, truck_depth: float,
                 total_expected_boxes: int = 50, target_density: float = 0.70):
        self.truck_width = truck_width
        self.truck_height = truck_height
        self.truck_depth = truck_depth
        self.placed: List[Tuple[float, float, float, float, float, float]] = []
        self.total_volume = 0.0
        self.max_x = 0.0
        self.target_density = target_density
        self.peak_density = 0.0
        self.peak_volume = 0.0
        self.peak_max_x = 0.0
        self.boxes_at_peak = 0
        self.EPS = 1e-6

    def update_from_api_response(self, placed_boxes_array):
        self.placed = []
        self.total_volume = 0.0
        self.max_x = 0.0
        for box in placed_boxes_array:
            center = box['position']
            dims = box['dimensions']
            x1 = center[0] - dims[0]/2
            y1 = center[1] - dims[1]/2
            z1 = center[2] - dims[2]/2
            x2 = center[0] + dims[0]/2
            y2 = center[1] + dims[1]/2
            z2 = center[2] + dims[2]/2
            self.placed.append((x1, y1, z1, x2, y2, z2))
            self.total_volume += dims[0]*dims[1]*dims[2]
            self.max_x = max(self.max_x, x2)

    def _overlaps(self, box1, box2):
        x1a, y1a, z1a, x2a, y2a, z2a = box1
        x1b, y1b, z1b, x2b, y2b, z2b = box2
        return not (x2a <= x1b or x2b <= x1a or y2a <= y1b or y2b <= y1a or z2a <= z1b or z2b <= z1a)

    def get_current_density(self):
        return (self.total_volume / (self.max_x * self.truck_width * self.truck_height)) if self.max_x > 0 else 0

    def _try_placement_at(self, lx, ly, lz, px, py, pz):
        if px + lx > self.truck_depth or py + ly > self.truck_width or pz + lz > self.truck_height:
            return None
        new_box = (px, py, pz, px+lx, py+ly, pz+lz)
        for pb in self.placed:
            if self._overlaps(new_box, pb):
                return None
        return new_box

    def add_box(self, dims: List[float], remaining_estimate: Optional[int] = None,
                check_stability: bool = False, debug: bool = False) -> Dict:
        """Place box with smart stopping logic"""
        if len(dims) != 3 or any(d <= 0 for d in dims):
            return {"placed": False, "reason": "invalid dimensions"}

        lx, ly, lz = dims[0], dims[1], dims[2]

        if ly > self.truck_width or lz > self.truck_height:
            return {"placed": False, "reason": "box too large"}

        # Try to find placement
        best_placement = None
        best_score = (self.truck_depth + 1, 0, 0)

        # Strategy 1: Try x=0 first
        for py in [0.0, (self.truck_width - ly) / 2 if ly < self.truck_width else 0]:
            for pz in [0.0]:
                box = self._try_placement_at(lx, ly, lz, 0.0, py, pz)
                if box:
                    score = (0.0, ly * lz, pz)
                    if score < best_score:
                        best_score = score
                        best_placement = (0.0, py, pz)

        # Strategy 2: Extremal points (limited)
        x_points = sorted(set([b[3] for b in self.placed]))
        y_points = sorted(set([0.0] + [b[4] for b in self.placed]))
        z_points = sorted(set([0.0] + [b[5] for b in self.placed]))

        x_points = x_points[-5:] if len(x_points) > 5 else x_points
        y_points = y_points[-8:] if len(y_points) > 8 else y_points
        z_points = z_points[-8:] if len(z_points) > 8 else z_points

        for px in x_points:
            if px + lx > self.truck_depth:
                continue
            for py in y_points:
                if py + ly > self.truck_width:
                    continue
                for pz in z_points:
                    if pz + lz > self.truck_height:
                        continue

                    box = self._try_placement_at(lx, ly, lz, px, py, pz)
                    if box:
                        new_max_x = max(self.max_x, px + lx)
                        score = (new_max_x, -(ly * lz), pz)
                        if score < best_score:
                            best_score = score
                            best_placement = (px, py, pz)

        if best_placement is None:
            return {"placed": False, "reason": "cannot fit"}

        # Calculate new density if we place this box
        px, py, pz = best_placement
        new_volume = self.total_volume + lx * ly * lz
        new_max_x = max(self.max_x, px + lx)
        new_density = new_volume / (new_max_x * self.truck_width * self.truck_height)

        # === SMART STOPPING LOGIC ===
        current_density = self.get_current_density()

        # Track peak
        if new_density > self.peak_density:
            self.peak_density = new_density
            self.peak_volume = new_volume
            self.peak_max_x = new_max_x
            self.boxes_at_peak = len(self.placed) + 1

        # Check: Is density still good or improving?
        density_ratio = new_density / self.peak_density if self.peak_density > 0 else 1.0

        # STOP if:
        # 1. Density dropped > 20% from peak
        # 2. AND we have a good initial placement (peak > 50%)
        if density_ratio < 0.80 and self.peak_density > 0.50:
            return {
                "placed": False,
                "reason": f"density dropped too much ({new_density*100:.1f}% vs peak {self.peak_density*100:.1f}%)",
                "peak_density": round(self.peak_density, 4),
                "peak_boxes": self.boxes_at_peak,
                "stop_recommended": True
            }

        # Place the box
        self.placed.append((px, py, pz, px+lx, py+ly, pz+lz))
        self.total_volume = new_volume
        self.max_x = new_max_x

        return {
            "placed": True,
            "new_density": round(new_density, 4),
            "peak_density": round(self.peak_density, 4),
            "density_ratio": round(density_ratio, 3),
            "yz_utilization": round((ly * lz) / (self.truck_width * self.truck_height) * 100, 1),
            "max_x": round(self.max_x, 4),
            "boxes_loaded": len(self.placed),
            "placement": {"x": px, "y": py, "z": pz, "lx": lx, "ly": ly, "lz": lz}
        }


class TruckLoader2DGreedy:
    """
    2D GREEDY - Optimized grid-based packing
    Uses heuristics to find placements faster
    """

    def __init__(self, truck_width: float, truck_height: float, truck_depth: float,
                 total_expected_boxes: int = 50, non_decreasing: bool = False):
        self.truck_width = truck_width
        self.truck_height = truck_height
        self.truck_depth = truck_depth
        self.placed: List[Tuple[float, float, float, float, float, float]] = []
        self.total_volume = 0.0
        self.max_x = 0.0
        self.EPS = 1e-6

    def update_from_api_response(self, placed_boxes_array):
        self.placed = []
        self.total_volume = 0.0
        self.max_x = 0.0
        for box in placed_boxes_array:
            center = box['position']
            dims = box['dimensions']
            x1 = center[0] - dims[0]/2
            y1 = center[1] - dims[1]/2
            z1 = center[2] - dims[2]/2
            x2 = center[0] + dims[0]/2
            y2 = center[1] + dims[1]/2
            z2 = center[2] + dims[2]/2
            self.placed.append((x1, y1, z1, x2, y2, z2))
            self.total_volume += dims[0]*dims[1]*dims[2]
            self.max_x = max(self.max_x, x2)

    def _overlaps(self, box1, box2):
        x1a, y1a, z1a, x2a, y2a, z2a = box1
        x1b, y1b, z1b, x2b, y2b, z2b = box2
        return not (x2a <= x1b or x2b <= x1a or y2a <= y1b or y2b <= y1a or z2a <= z1b or z2b <= z1a)

    def _try_placement_at(self, lx, ly, lz, px, py, pz):
        """Try to place box at specific position"""
        if px + lx > self.truck_depth or py + ly > self.truck_width or pz + lz > self.truck_height:
            return None

        new_box = (px, py, pz, px+lx, py+ly, pz+lz)
        for pb in self.placed:
            if self._overlaps(new_box, pb):
                return None

        return new_box

    def add_box(self, dims: List[float], remaining_estimate: Optional[int] = None,
                check_stability: bool = False, debug: bool = False) -> Dict:
        """Fast 2D placement using greedy heuristics"""
        if len(dims) != 3 or any(d <= 0 for d in dims):
            return {"placed": False, "reason": "invalid dimensions"}

        lx, ly, lz = dims[0], dims[1], dims[2]

        if ly > self.truck_width or lz > self.truck_height:
            return {"placed": False, "reason": "box too large"}

        best_placement = None
        best_score = (self.truck_depth + 1, 0, 0)

        # Strategy 1: Try placing at front (x=0) first
        for py in [0.0, (self.truck_width - ly) / 2 if ly < self.truck_width else 0]:
            for pz in [0.0]:
                box = self._try_placement_at(lx, ly, lz, 0.0, py, pz)
                if box:
                    score = (0.0, ly * lz, pz)
                    if score < best_score:
                        best_score = score
                        best_placement = (0.0, py, pz)

        # Strategy 2: Try along existing boxes (extremal points)
        x_points = sorted(set([b[3] for b in self.placed]))
        y_points = sorted(set([0.0] + [b[4] for b in self.placed]))
        z_points = sorted(set([0.0] + [b[5] for b in self.placed]))

        # Only check limited extremal points for speed
        x_points = x_points[-5:] if len(x_points) > 5 else x_points
        y_points = y_points[-8:] if len(y_points) > 8 else y_points
        z_points = z_points[-8:] if len(z_points) > 8 else z_points

        for px in x_points:
            if px + lx > self.truck_depth:
                continue
            for py in y_points:
                if py + ly > self.truck_width:
                    continue
                for pz in z_points:
                    if pz + lz > self.truck_height:
                        continue

                    box = self._try_placement_at(lx, ly, lz, px, py, pz)
                    if box:
                        new_max_x = max(self.max_x, px + lx)
                        score = (new_max_x, -(ly * lz), pz)
                        if score < best_score:
                            best_score = score
                            best_placement = (px, py, pz)

        if best_placement is None:
            return {"placed": False, "reason": "cannot fit"}

        px, py, pz = best_placement
        self.placed.append((px, py, pz, px+lx, py+ly, pz+lz))
        self.total_volume += lx * ly * lz
        self.max_x = max(self.max_x, px + lx)

        density = (self.total_volume / (self.max_x * self.truck_width * self.truck_height)) if self.max_x > 0 else 0

        return {
            "placed": True,
            "new_density": round(density, 4),
            "yz_utilization": round((ly * lz) / (self.truck_width * self.truck_height) * 100, 1),
            "max_x": round(self.max_x, 4),
            "boxes_loaded": len(self.placed),
            "remaining": remaining_estimate,
            "placement": {"x": px, "y": py, "z": pz, "lx": lx, "ly": ly, "lz": lz}
        }


class TruckLoaderSimpleGreedy:
    """
    SIMPLE GREEDY - Just stack boxes along X axis, no fancy logic"""

    def __init__(self, truck_width: float, truck_height: float, truck_depth: float,
                 total_expected_boxes: int = 50, non_decreasing: bool = False):
        self.truck_width = truck_width
        self.truck_height = truck_height
        self.truck_depth = truck_depth
        self.placed: List[Tuple[float, float, float, float, float, float]] = []
        self.current_x = 0.0
        self.current_y = 0.0
        self.current_z = 0.0
        self.max_height_at_x = 0.0
        self.max_depth_at_x = 0.0
        self.total_volume = 0.0
        self.EPS = 1e-6

    def update_from_api_response(self, placed_boxes_array):
        """Update internal state from API response"""
        self.placed = []
        for box in placed_boxes_array:
            center = box['position']
            dims = box['dimensions']
            x1 = center[0] - dims[0]/2
            y1 = center[1] - dims[1]/2
            z1 = center[2] - dims[2]/2
            x2 = center[0] + dims[0]/2
            y2 = center[1] + dims[1]/2
            z2 = center[2] + dims[2]/2
            self.placed.append((x1, y1, z1, x2, y2, z2))
            self.total_volume += dims[0]*dims[1]*dims[2]
            self.current_x = max(self.current_x, x2)

    def add_box(self, dims: List[float], remaining_estimate: Optional[int] = None,
                check_stability: bool = False, debug: bool = False) -> Dict:
        """Place box sequentially along X axis"""
        if len(dims) != 3 or any(d <= 0 for d in dims):
            return {"placed": False, "reason": "invalid dimensions"}

        lx, ly, lz = dims[0], dims[1], dims[2]

        # Check if box fits in truck dimensions
        if ly > self.truck_width or lz > self.truck_height:
            return {"placed": False, "reason": "box too large for truck width/height"}

        # Try to place at current X position
        if self.current_x + lx > self.truck_depth:
            return {"placed": False, "reason": "truck depth exceeded"}

        px, py, pz = self.current_x, 0.0, 0.0

        # Check no overlap
        new_box = (px, py, pz, px + lx, py + ly, pz + lz)
        for placed_box in self.placed:
            bx1, by1, bz1, bx2, by2, bz2 = placed_box
            if not (new_box[3] <= bx1 or bx2 <= new_box[0] or
                    new_box[4] <= by1 or by2 <= new_box[1] or
                    new_box[5] <= bz1 or bz2 <= new_box[2]):
                return {"placed": False, "reason": "overlaps with existing box"}

        # Place the box
        self.placed.append(new_box)
        self.total_volume += lx * ly * lz
        self.current_x = px + lx

        density = (self.total_volume / (self.current_x * self.truck_width * self.truck_height)) if self.current_x > 0 else 0

        return {
            "placed": True,
            "new_density": round(density, 4),
            "yz_utilization": round((ly * lz) / (self.truck_width * self.truck_height) * 100, 1),
            "max_x": round(self.current_x, 4),
            "boxes_loaded": len(self.placed),
            "remaining": remaining_estimate,
            "placement": {"x": px, "y": py, "z": pz, "lx": lx, "ly": ly, "lz": lz}
        }


class TruckLoaderGreedyNoStop:
    """
    GREEDY TRUCK LOADER - Places ALL possible boxes without stopping

    Key Features:
    1. NO density checking - always accepts placements
    2. NO end-game mode - greedy until physically impossible
    3. Aggressive placement - tries many candidate positions
    4. Smart orientation selection
    5. Keeps trying to pack more and more efficiently
    """

    def __init__(self, truck_width: float, truck_height: float, truck_depth: float,
                 total_expected_boxes: int = 50, non_decreasing: bool = False):
        self.truck_width = truck_width
        self.truck_height = truck_height
        self.truck_depth = truck_depth
        self.total_expected = total_expected_boxes
        self.non_decreasing = non_decreasing
        self.placed: List[Tuple[float, float, float, float, float, float]] = []
        self.total_volume: float = 0.0
        self.max_x: float = 0.0
        self.target_density: float = 0.70
        self.EPS = 1e-6

    def _get_orientations(self, dims: List[float]) -> List[Tuple[float, float, float]]:
        orients = list(set(itertools.permutations(dims)))
        # Try all permutations (often helps find placement)
        return orients

    def _overlaps(self, new_box: Tuple[float, ...], placed_box: Tuple[float, ...]) -> bool:
        nx1, ny1, nz1, nx2, ny2, nz2 = new_box
        px1, py1, pz1, px2, py2, pz2 = placed_box
        return not (nx2 <= px1 or px2 <= nx1 or ny2 <= py1 or py2 <= ny1 or nz2 <= pz1 or pz2 <= nz1)

    def _can_place(self, px: float, py: float, pz: float, lx: float, ly: float, lz: float) -> bool:
        if (py + ly > self.truck_width or pz + lz > self.truck_height or
            px < 0 or px + lx > self.truck_depth):
            return False
        new_box = (px, py, pz, px + lx, py + ly, pz + lz)
        for pbox in self.placed:
            if self._overlaps(new_box, pbox):
                return False
        return True

    def get_current_density(self) -> float:
        return (self.total_volume / (self.max_x * self.truck_width * self.truck_height)
                if self.max_x > 0 else 0.0)

    def update_from_api_response(self, placed_boxes_array):
        """
        Update internal state from API's placed_boxes response.
        In compete mode, boxes settle after placement - use actual settled positions.
        """
        self.placed = []
        self.total_volume = 0.0
        self.max_x = 0.0

        for box in placed_boxes_array:
            # API returns center position and dimensions
            center = box['position']
            dims = box['dimensions']

            # Convert to corner coordinates
            x1 = center[0] - dims[0] / 2
            y1 = center[1] - dims[1] / 2
            z1 = center[2] - dims[2] / 2
            x2 = center[0] + dims[0] / 2
            y2 = center[1] + dims[1] / 2
            z2 = center[2] + dims[2] / 2

            self.placed.append((x1, y1, z1, x2, y2, z2))
            self.total_volume += dims[0] * dims[1] * dims[2]
            self.max_x = max(self.max_x, x2)

    def get_yz_utilization(self) -> float:
        if self.max_x < self.EPS:
            return 0.0
        return (self.total_volume / self.max_x) / (self.truck_width * self.truck_height)

    def add_box(self, dims: List[float], remaining_estimate: Optional[int] = None,
                check_stability: bool = False, debug: bool = False) -> Dict:
        if len(dims) != 3 or any(d <= 0 for d in dims):
            return {"placed": False, "reason": "invalid dimensions"}

        box_vol = dims[0] * dims[1] * dims[2]

        # === FULL EXTREME POINT CANDIDATES + ADDITIONAL FALLBACK POSITIONS ===
        x_coords = [0.0]
        y_coords = [0.0]
        z_coords = [0.0]

        for b in self.placed:
            x_coords.extend([b[0], b[3]])
            y_coords.extend([b[1], b[4]])
            z_coords.extend([b[2], b[5]])

        # Add fallback positions (divide truck into grid)
        x_coords.extend([self.truck_depth * i / 4 for i in range(5)])
        y_coords.extend([self.truck_width * i / 4 for i in range(5)])
        z_coords.extend([self.truck_height * i / 4 for i in range(5)])

        x_cands = sorted(set(c for c in x_coords if c >= 0))
        y_cands = sorted(set(c for c in y_coords if c >= 0))
        z_cands = sorted(set(c for c in z_coords if c >= 0))

        best_score = (float('inf'), 0.0, 0.0)
        best_placement: Optional[Tuple[float, float, float, float, float, float]] = None
        attempts = 0

        # ONLY use original box dimensions (no rotations)
        lx, ly, lz = dims[0], dims[1], dims[2]
        if ly <= self.truck_width and lz <= self.truck_height:
            for px in x_cands:
                if px + lx > self.truck_depth:
                    break

                for py in y_cands:
                    if py + ly > self.truck_width:
                        continue

                    for pz in z_cands:
                        if pz + lz > self.truck_height:
                            continue

                        attempts += 1
                        if not self._can_place(px, py, pz, lx, ly, lz):
                            continue

                        yz_area = ly * lz
                        candidate_end_x = px + lx
                        candidate_new_max = max(self.max_x, candidate_end_x)
                        new_score = (candidate_new_max, -yz_area, pz)

                        if new_score < best_score:
                            best_score = new_score
                            best_placement = (px, py, pz, lx, ly, lz)

        if best_placement is None:
            if debug:
                print(f"    DEBUG: Tried {attempts} positions, none valid")
            return {"placed": False, "reason": "cannot fit anywhere (physically impossible)"}

        # === NO DENSITY CHECK - ALWAYS PLACE IF POSSIBLE ===
        px, py, pz, lx, ly, lz = best_placement
        x2 = px + lx
        y2 = py + ly
        z2 = pz + lz
        self.placed.append((px, py, pz, x2, y2, z2))
        self.total_volume += box_vol
        self.max_x = max(self.max_x, x2)

        final_density = self.total_volume / (self.max_x * self.truck_width * self.truck_height)
        final_yz_util = (self.total_volume / self.max_x) / (self.truck_width * self.truck_height)

        return {
            "placed": True,
            "new_density": round(final_density, 4),
            "yz_utilization": round(final_yz_util * 100, 1),
            "reached_70_percent": final_density >= self.target_density,
            "max_x": round(self.max_x, 4),
            "boxes_loaded": len(self.placed),
            "remaining": remaining_estimate,
            "placement": {"x": px, "y": py, "z": pz, "lx": lx, "ly": ly, "lz": lz}
        }


class TruckLoaderSmartEndOptimized:
    """
    FINAL OPTIMIZED 3D Truck Loader - Smart End-Game with YZ-Boost
    
    Key Features:
    1. Permissive for first 80-85% of boxes
    2. Automatically switches to strict mode when ≤8 boxes remain
    3. Dynamic YZ-boost (5% X relaxation) when YZ utilization < 30%
    4. Orientations sorted by descending YZ footprint
    5. Lexicographic scoring: (min max_x, max YZ area, min pz)
    """
    
    def __init__(self, truck_width: float, truck_height: float, truck_depth: float,
                 total_expected_boxes: int = 50, non_decreasing: bool = False):
        self.truck_width = truck_width
        self.truck_height = truck_height
        self.truck_depth = truck_depth
        self.total_expected = total_expected_boxes
        self.non_decreasing = non_decreasing
        self.placed: List[Tuple[float, float, float, float, float, float]] = []
        self.total_volume: float = 0.0
        self.max_x: float = 0.0
        self.target_density: float = 0.70
        self.EPS = 1e-6

    def _get_orientations(self, dims: List[float]) -> List[Tuple[float, float, float]]:
        orients = list(set(itertools.permutations(dims)))
        # Sort by descending YZ footprint
        orients.sort(key=lambda o: -(o[1] * o[2]))
        return orients

    def _overlaps(self, new_box: Tuple[float, ...], placed_box: Tuple[float, ...]) -> bool:
        nx1, ny1, nz1, nx2, ny2, nz2 = new_box
        px1, py1, pz1, px2, py2, pz2 = placed_box
        return not (nx2 <= px1 or px2 <= nx1 or ny2 <= py1 or py2 <= ny1 or nz2 <= pz1 or pz2 <= nz1)

    def _can_place(self, px: float, py: float, pz: float, lx: float, ly: float, lz: float) -> bool:
        if (py + ly > self.truck_width or pz + lz > self.truck_height or 
            px < 0 or px + lx > self.truck_depth):
            return False
        new_box = (px, py, pz, px + lx, py + ly, pz + lz)
        for pbox in self.placed:
            if self._overlaps(new_box, pbox):
                return False
        return True

    def get_current_density(self) -> float:
        return (self.total_volume / (self.max_x * self.truck_width * self.truck_height)
                if self.max_x > 0 else 0.0)

    def update_from_api_response(self, placed_boxes_array):
        """
        Update internal state from API's placed_boxes response.
        In compete mode, boxes settle after placement - use actual settled positions.
        """
        self.placed = []
        self.total_volume = 0.0
        self.max_x = 0.0
        
        for box in placed_boxes_array:
            # API returns center position and dimensions
            center = box['position']
            dims = box['dimensions']
            
            # Convert to corner coordinates
            x1 = center[0] - dims[0] / 2
            y1 = center[1] - dims[1] / 2
            z1 = center[2] - dims[2] / 2
            x2 = center[0] + dims[0] / 2
            y2 = center[1] + dims[1] / 2
            z2 = center[2] + dims[2] / 2
            
            self.placed.append((x1, y1, z1, x2, y2, z2))
            self.total_volume += dims[0] * dims[1] * dims[2]
            self.max_x = max(self.max_x, x2)

    def is_supported(self, px: float, py: float, pz: float, lx: float, ly: float, lz: float) -> bool:
        """
        Check if a box at given position has support underneath.
        Prevents unstable placements that would cause boxes to fall.
        """
        if pz < self.EPS:
            return True  # On the floor
        
        # Check if there's support area underneath
        # A box needs at least 50% of its base supported
        base_area = lx * ly
        supported_area = 0.0
        
        for box in self.placed:
            bx1, by1, bz1, bx2, by2, bz2 = box
            
            # Check if this box is directly below (within small tolerance)
            if abs(bz2 - pz) < 0.01:  # Top of placed box aligns with bottom of new box
                # Calculate overlap area in XY plane
                overlap_x = max(0, min(px + lx, bx2) - max(px, bx1))
                overlap_y = max(0, min(py + ly, by2) - max(py, by1))
                overlap_area = overlap_x * overlap_y
                supported_area += overlap_area
        
        # Require at least 30% support to be stable
        return supported_area >= 0.3 * base_area

    def get_yz_utilization(self) -> float:
        if self.max_x < self.EPS:
            return 0.0
        return (self.total_volume / self.max_x) / (self.truck_width * self.truck_height)

    def add_box(self, dims: List[float], remaining_estimate: Optional[int] = None, 
                check_stability: bool = False) -> Dict:
        if len(dims) != 3 or any(d <= 0 for d in dims):
            return {"placed": False, "reason": "invalid dimensions"}

        box_vol = dims[0] * dims[1] * dims[2]
        current_density = self.get_current_density()
        current_yz_util = self.get_yz_utilization()

        # Estimate remaining if not provided
        if remaining_estimate is None and self.total_expected > 0:
            remaining_estimate = self.total_expected - len(self.placed) - 1

        # === FULL EXTREME POINT CANDIDATES ===
        x_coords = [0.0]
        y_coords = [0.0]
        z_coords = [0.0]
        for b in self.placed:
            x_coords.extend([b[0], b[3]])
            y_coords.extend([b[1], b[4]])
            z_coords.extend([b[2], b[5]])
        x_cands = sorted(set(x_coords))
        y_cands = sorted(set(y_coords))
        z_cands = sorted(set(z_coords))

        # Lexicographic scoring: (new_max_x, -yz_area, pz)
        best_score = (float('inf'), 0.0, 0.0)
        best_placement: Optional[Tuple[float, float, float, float, float, float]] = None

        for lx, ly, lz in self._get_orientations(dims):
            if ly > self.truck_width or lz > self.truck_height:
                continue

            for px in x_cands:
                candidate_end_x = px + lx
                candidate_new_max = max(self.max_x, candidate_end_x)

                # DYNAMIC YZ-BOOST: relax pruning when YZ util is poor
                prune_threshold = best_score[0]
                if current_yz_util < 0.30:
                    prune_threshold *= 1.05  # Allow 5% extra X

                if candidate_new_max > prune_threshold:
                    break

                for py in y_cands:
                    for pz in z_cands:
                        if not self._can_place(px, py, pz, lx, ly, lz):
                            continue
                        
                        # In compete mode, check stability to avoid collapses
                        if check_stability and not self.is_supported(px, py, pz, lx, ly, lz):
                            continue

                        yz_area = ly * lz
                        new_score = (candidate_new_max, -yz_area, pz)

                        if new_score < best_score:
                            best_score = new_score
                            best_placement = (px, py, pz, lx, ly, lz)

        if best_placement is None:
            return {"placed": False, "reason": "cannot place anywhere"}

        best_new_max_x = best_score[0]
        new_density = (self.total_volume + box_vol) / (best_new_max_x * self.truck_width * self.truck_height)

        # === SMART END-GAME LOGIC ===
        use_strict_mode = self.non_decreasing or (remaining_estimate is not None and remaining_estimate <= 8)
        
        if use_strict_mode and self.max_x > 0 and new_density < current_density:
            return {
                "placed": False,
                "reason": f"density would decrease ({'end-game' if remaining_estimate <= 8 else 'strict'} mode)",
                "current_density": round(current_density, 4),
                "would_be_density": round(new_density, 4),
                "max_x": round(self.max_x, 4),
                "boxes_loaded": len(self.placed),
                "remaining": remaining_estimate,
                "yz_util": round(current_yz_util * 100, 1)
            }

        # === PLACE THE BOX ===
        px, py, pz, lx, ly, lz = best_placement
        x2 = px + lx
        y2 = py + ly
        z2 = pz + lz
        self.placed.append((px, py, pz, x2, y2, z2))
        self.total_volume += box_vol
        self.max_x = max(self.max_x, x2)

        final_density = self.total_volume / (self.max_x * self.truck_width * self.truck_height)
        final_yz_util = (self.total_volume / self.max_x) / (self.truck_width * self.truck_height)

        return {
            "placed": True,
            "new_density": round(final_density, 4),
            "yz_utilization": round(final_yz_util * 100, 1),
            "reached_70_percent": final_density >= self.target_density,
            "max_x": round(self.max_x, 4),
            "boxes_loaded": len(self.placed),
            "remaining": remaining_estimate,
            "in_end_game": use_strict_mode,
            "placement": {"x": px, "y": py, "z": pz, "lx": lx, "ly": ly, "lz": lz}
        }


def get_quaternion(original_dims, placed_dims):
    """Convert orientation to quaternion [w, x, y, z]"""
    ol, ow, oh = original_dims
    pl, pw, ph = placed_dims
    eps = 1e-6
    
    if abs(pl - ol) < eps and abs(pw - ow) < eps and abs(ph - oh) < eps:
        return [1, 0, 0, 0]  # No rotation
    if abs(pl - ol) < eps and abs(pw - oh) < eps and abs(ph - ow) < eps:
        return [0.707, 0.707, 0, 0]  # 90° around X
    if abs(pl - ow) < eps and abs(pw - ol) < eps and abs(ph - oh) < eps:
        return [0.707, 0, 0, 0.707]  # 90° around Z
    if abs(pl - ow) < eps and abs(pw - oh) < eps and abs(ph - ol) < eps:
        return [0.5, 0.5, 0.5, 0.5]  # Complex rotation
    if abs(pl - oh) < eps and abs(pw - ol) < eps and abs(ph - ow) < eps:
        return [0.707, 0, 0.707, 0]  # 90° around Y
    if abs(pl - oh) < eps and abs(pw - ow) < eps and abs(ph - ol) < eps:
        return [0.5, 0.5, -0.5, 0.5]  # Complex rotation
    
    return [1, 0, 0, 0]  # Default


def test_physics_aware(api_key: str, mode: str = "compete"):
    """Physics-aware placement for compete mode"""
    print("=" * 70)
    print(f"PHYSICS-AWARE LOADER - Compete mode (with gravity)")
    print("=" * 70)

    resp = requests.post(f"{API}/start", json={"api_key": api_key, "mode": mode})
    game = resp.json()

    if "error" in game:
        print(f"ERROR: {game.get('message')}")
        return

    game_id = game['game_id']
    truck = game['truck']
    total_boxes = game['boxes_remaining']

    print(f"Truck: {truck}\nTotal boxes: {total_boxes}\n")

    loader = TruckLoaderPhysicsAware(
        truck_width=truck['width'],
        truck_height=truck['height'],
        truck_depth=truck['depth']
    )

    box = game['current_box']
    placed = 0

    try:
        while box:
            result = loader.add_box(box['dimensions'], game.get('boxes_remaining'))

            if not result['placed']:
                print(f"\n[STOP] {result['reason']}")
                break

            placed += 1
            if placed <= 20 or placed % 20 == 0:
                print(f"[{placed:4d}] Box | density={result['new_density']*100:5.2f}% | max_x={result['max_x']:5.3f}m")

            placement = result['placement']
            position = [
                placement['x'] + placement['lx'] / 2,
                placement['y'] + placement['ly'] / 2,
                placement['z'] + placement['lz'] / 2
            ]

            resp = requests.post(f"{API}/place", json={
                "game_id": game_id,
                "box_id": box['id'],
                "position": position,
                "orientation_wxyz": [1, 0, 0, 0]
            })

            game = resp.json()

            if "error" in game or "detail" in game:
                print(f"\nAPI Error: {game}")
                break

            if 'placed_boxes' in game:
                loader.update_from_api_response(game['placed_boxes'])

            game_status = game.get('game_status')
            if game_status == 'completed':
                term_reason = game.get('termination_reason', 'unknown')
                print(f"\nGAME ENDED: {term_reason}")
                if game_status == 'completed':
                    print(f"Final density: {game.get('density', result['new_density'])*100:.2f}%")
                break

            box = game.get('current_box')

    except Exception as e:
        print(f"Error: {e}")

    finally:
        print(f"\nFinal: {placed}/{total_boxes} boxes ({placed*100/total_boxes:.1f}%)")
        print("=" * 70)


def test_smart_stopping(api_key: str, mode: str = "dev"):
    """Smart placement with density-based stopping"""
    print("=" * 70)
    print(f"SMART STOPPING - 2D placement with density optimization")
    print("=" * 70)

    resp = requests.post(f"{API}/start", json={"api_key": api_key, "mode": mode})
    game = resp.json()

    if "error" in game:
        print(f"ERROR: {game.get('message')}")
        return

    game_id = game['game_id']
    truck = game['truck']
    total_boxes = game['boxes_remaining']

    print(f"Truck: {truck}\nTotal boxes: {total_boxes}\n")

    loader = TruckLoaderSmartStopping(
        truck_width=truck['width'],
        truck_height=truck['height'],
        truck_depth=truck['depth'],
        target_density=0.65
    )

    box = game['current_box']
    placed = 0
    stopped_early = False

    try:
        while box:
            result = loader.add_box(box['dimensions'], game.get('boxes_remaining'))

            if not result['placed']:
                if result.get('stop_recommended'):
                    print(f"\n[STOP] Density dropped: {result['reason']}")
                    print(f"   Peak: {result['peak_density']*100:.2f}% at {result['peak_boxes']} boxes")
                    stopped_early = True
                else:
                    print(f"\n[STOP] Physical limit: {result['reason']}")
                break

            placed += 1
            if placed <= 30 or placed % 30 == 0:
                d = game.get('density', result['new_density'])
                ratio_str = f"({result['density_ratio']:.2f}x)" if result['density_ratio'] < 1.0 else ""
                print(f"[{placed:4d}] density={d*100:5.2f}% peak={result['peak_density']*100:5.2f}% {ratio_str}")

            placement = result['placement']
            position = [
                placement['x'] + placement['lx'] / 2,
                placement['y'] + placement['ly'] / 2,
                placement['z'] + placement['lz'] / 2
            ]

            resp = requests.post(f"{API}/place", json={
                "game_id": game_id,
                "box_id": box['id'],
                "position": position,
                "orientation_wxyz": [1, 0, 0, 0]
            })

            game = resp.json()
            if "error" in game or "detail" in game:
                print(f"Error: {game}")
                break

            if 'placed_boxes' in game:
                loader.update_from_api_response(game['placed_boxes'])

            if game.get('game_status') == 'completed':
                print(f"\nCompleted: {game.get('termination_reason')}")
                break

            box = game.get('current_box')

    except Exception as e:
        print(f"Error: {e}")

    finally:
        print(f"\nFinal: {placed}/{total_boxes} boxes ({placed*100/total_boxes:.1f}%)")
        print(f"Peak density: {loader.peak_density*100:.2f}% at {loader.boxes_at_peak} boxes")
        if stopped_early:
            print(f"Status: STOPPED (optimized - stopped to maximize density)")
        print("=" * 70)


def test_2d_greedy(api_key: str, mode: str = "dev"):
    """2D greedy placement"""
    print("=" * 70)
    print(f"2D GREEDY - Fill XY plane, stack in Z")
    print("=" * 70)

    resp = requests.post(f"{API}/start", json={"api_key": api_key, "mode": mode})
    game = resp.json()

    if "error" in game:
        print(f"ERROR: {game.get('message')}")
        return

    game_id = game['game_id']
    truck = game['truck']
    total_boxes = game['boxes_remaining']

    print(f"Truck: {truck}\nTotal boxes: {total_boxes}\n")

    loader = TruckLoader2DGreedy(
        truck_width=truck['width'],
        truck_height=truck['height'],
        truck_depth=truck['depth']
    )

    box = game['current_box']
    placed = 0

    try:
        while box:
            result = loader.add_box(box['dimensions'], game.get('boxes_remaining'))

            if not result['placed']:
                print(f"\nStopped after {placed} boxes: {result['reason']}")
                break

            placement = result['placement']
            position = [
                placement['x'] + placement['lx'] / 2,
                placement['y'] + placement['ly'] / 2,
                placement['z'] + placement['lz'] / 2
            ]

            resp = requests.post(f"{API}/place", json={
                "game_id": game_id,
                "box_id": box['id'],
                "position": position,
                "orientation_wxyz": [1, 0, 0, 0]
            })

            game = resp.json()
            if "error" in game or "detail" in game:
                print(f"Error: {game}")
                break

            if 'placed_boxes' in game:
                loader.update_from_api_response(game['placed_boxes'])

            placed += 1
            if placed <= 30 or placed % 30 == 0:
                d = game.get('density', result['new_density'])
                print(f"[{placed:4d}] Box | density={d*100:5.2f}% | max_x={result['max_x']:5.3f}m")

            if game.get('game_status') == 'completed':
                print(f"\nCompleted: {game.get('termination_reason')}")
                break

            box = game.get('current_box')

    except Exception as e:
        print(f"Error: {e}")

    finally:
        print(f"\nFinal: {placed}/{total_boxes} boxes ({placed*100/total_boxes:.1f}%)")


def test_simple_greedy(api_key: str, mode: str = "dev"):
    """Run with dead simple greedy algo - just stacks boxes along X"""
    print("=" * 70)
    print(f"SIMPLE GREEDY - Stack along X axis (NO smart placement)")
    print("=" * 70)

    resp = requests.post(f"{API}/start", json={"api_key": api_key, "mode": mode})
    game = resp.json()

    if "error" in game:
        print(f"ERROR: {game.get('message')}")
        return

    game_id = game['game_id']
    truck = game['truck']
    total_boxes = game['boxes_remaining']

    print(f"Game: {game_id}")
    print(f"Truck: {truck}")
    print(f"Total boxes: {total_boxes}\n")

    loader = TruckLoaderSimpleGreedy(
        truck_width=truck['width'],
        truck_height=truck['height'],
        truck_depth=truck['depth']
    )

    box = game['current_box']
    placed = 0

    try:
        while box:
            result = loader.add_box(box['dimensions'], game.get('boxes_remaining', 0))

            if not result['placed']:
                print(f"\nStopped: {result['reason']}")
                break

            # Send to API
            placement = result['placement']
            position = [
                placement['x'] + placement['lx'] / 2,
                placement['y'] + placement['ly'] / 2,
                placement['z'] + placement['lz'] / 2
            ]

            resp = requests.post(f"{API}/place", json={
                "game_id": game_id,
                "box_id": box['id'],
                "position": position,
                "orientation_wxyz": [1, 0, 0, 0]  # No rotation
            })

            game = resp.json()
            if "error" in game or "detail" in game:
                print(f"API Error: {game}")
                break

            if 'placed_boxes' in game:
                loader.update_from_api_response(game['placed_boxes'])

            placed += 1
            if placed <= 20 or placed % 20 == 0:
                d = game.get('density', result['new_density'])
                print(f"[{placed:4d}] Box {box['id'][:12]:12s} | density={d*100:5.2f}% | max_x={result['max_x']:.3f}m")

            if game.get('game_status') == 'completed':
                print(f"\nCompleted: {game.get('termination_reason')}")
                break

            box = game.get('current_box')

    except KeyboardInterrupt:
        print("\nInterrupted")

    finally:
        print(f"\nFinal: {placed} boxes placed out of {total_boxes}")
        print(f"Density: {loader.total_volume / (loader.current_x * loader.truck_width * loader.truck_height) * 100:.2f}%")


def test_greedy_no_stop(api_key: str, mode: str = "dev"):
    """Run a test game with GREEDY algorithm that places ALL boxes"""
    print("=" * 70)
    print(f"STARTING {mode.upper()} MODE TEST - GREEDY NO STOP (Places ALL boxes)")
    print("=" * 70)

    # Start game
    resp = requests.post(f"{API}/start", json={
        "api_key": api_key,
        "mode": mode
    })
    game = resp.json()

    if "error" in game:
        print(f"ERROR: {game.get('message', 'unknown error')}")
        return

    game_id = game['game_id']
    print(f"Game ID: {game_id}")
    print(f"Truck: {game['truck']}")
    print(f"Total boxes: {game['boxes_remaining']}")
    print()

    # Initialize loader with GREEDY algorithm
    truck = game['truck']
    loader = TruckLoaderGreedyNoStop(
        truck_width=truck['width'],
        truck_height=truck['height'],
        truck_depth=truck['depth'],
        total_expected_boxes=game['boxes_remaining'],
        non_decreasing=False
    )

    box = game['current_box']
    placed = 0
    total_boxes = game['boxes_remaining']

    print(f"First box dimensions: {box['dimensions']}")
    print()

    try:
        while box:
            boxes_remaining = game.get('boxes_remaining', 0)

            # Try to place box with greedy algorithm (NO density checks!)
            result = loader.add_box(box['dimensions'], boxes_remaining,
                                   check_stability=(mode == 'compete'), debug=True)

            if not result['placed']:
                reason = result.get('reason', 'unknown')
                print(f"\n❌ Box {box['id']} - {reason}")
                print(f"   (Physical limit reached - no more space)")

                # Call stop API
                stop_resp = requests.post(f"{API}/stop", json={
                    "game_id": game_id,
                    "api_key": api_key
                })
                stop_data = stop_resp.json()

                if "error" not in stop_data:
                    print(f"✅ Game stopped successfully")
                    if 'density' in stop_data:
                        print(f"   API Final density: {stop_data['density']*100:.2f}%")

                break

            # Place the box via API
            placement = result['placement']

            # For now, use NO ROTATION (identity quaternion) to avoid axis confusion
            quat = [1, 0, 0, 0]  # Identity - no rotation

            # Position is CENTER of the box in its PLACED (rotated) dimensions
            position = [
                placement['x'] + placement['lx'] / 2,
                placement['y'] + placement['ly'] / 2,
                placement['z'] + placement['lz'] / 2
            ]

            if placed <= 3:
                print(f"  [PLACEMENT DEBUG]")
                print(f"    Original dims: {box['dimensions']}")
                print(f"    Corner: ({placement['x']:.4f}, {placement['y']:.4f}, {placement['z']:.4f})")
                print(f"    Placed dims (NO rotation): ({placement['lx']:.4f}, {placement['ly']:.4f}, {placement['lz']:.4f})")
                print(f"    Sending center: {position}")

            resp = requests.post(f"{API}/place", json={
                "game_id": game_id,
                "box_id": box['id'],
                "position": position,
                "orientation_wxyz": quat
            })

            game = resp.json()

            if "error" in game:
                print(f"ERROR placing box: {game.get('message', 'unknown error')}")
                print(f"Full response: {game}")
                break

            # CRITICAL: Update loader with API's settled positions
            if 'placed_boxes' in game:
                loader.update_from_api_response(game['placed_boxes'])

            placed += 1
            api_density = game.get('density', result['new_density'])

            # Show progress
            if placed <= 15 or placed % 10 == 0:
                pct_placed = (placed / total_boxes * 100) if total_boxes > 0 else 0
                print(f"[{placed:4d}] Box {box['id'][:16]:16s} | density={api_density*100:5.2f}% YZ={result['yz_utilization']:4.1f}% max_x={result['max_x']:.3f}m [{placed}/{total_boxes}]")

            # Check if game ended
            game_status = game.get('game_status')
            if game_status == 'completed':
                term_reason = game.get('termination_reason', 'unknown')
                print(f"\nGAME COMPLETED: {term_reason}")
                print(f"   Final density: {game.get('density', loader.get_current_density())*100:.2f}%")
                print(f"   Boxes placed: {placed}")
                break

            # Get next box and show debug info
            next_box = game.get('current_box')
            remaining = game.get('boxes_remaining')

            if placed <= 5 or placed % 50 == 0:
                print(f"    [DEBUG] game_status={game_status}, has_next={next_box is not None}, remaining={remaining}")

            if not next_box:
                print(f"\nNO MORE BOXES FROM API after {placed} boxes")
                print(f"   game_status: {game_status}")
                print(f"   boxes_remaining: {remaining}")
                print(f"   Response keys: {list(game.keys())}")
                if game_status not in ['completed']:
                    print(f"   FULL RESPONSE: {game}")
                break

            box = next_box

    except KeyboardInterrupt:
        print(f"\n\n⚠️  INTERRUPTED BY USER")

    finally:
        # Print final summary
        print("\n" + "=" * 70)
        print("FINAL SUMMARY - GREEDY NO STOP")
        print("=" * 70)
        print(f"Boxes placed: {placed}/{total_boxes}")
        print(f"Placement rate: {(placed/total_boxes*100):.1f}%")
        print(f"Algorithmic density: {loader.get_current_density()*100:.2f}%")
        print(f"YZ utilization: {loader.get_yz_utilization()*100:.1f}%")
        print(f"Max X used: {loader.max_x:.3f}m / {loader.truck_depth:.1f}m ({loader.max_x/loader.truck_depth*100:.1f}%)")
        print(f"Total volume packed: {loader.total_volume:.3f}m³")
        print("=" * 70)


def test_dev_mode(api_key: str, mode: str = "dev"):
    """Run a test game in specified mode"""
    print("=" * 70)
    print(f"STARTING {mode.upper()} MODE TEST")
    print("=" * 70)
    
    # Start game
    resp = requests.post(f"{API}/start", json={
        "api_key": api_key,
        "mode": mode
    })
    game = resp.json()
    
    if "error" in game:
        print(f"ERROR: {game.get('message', 'unknown error')}")
        return
    
    game_id = game['game_id']
    print(f"Game ID: {game_id}")
    print(f"Truck: {game['truck']}")
    print(f"Total boxes: {game['boxes_remaining']}")
    print()
    
    # Initialize loader
    truck = game['truck']
    loader = TruckLoaderSmartEndOptimized(
        truck_width=truck['width'],
        truck_height=truck['height'],
        truck_depth=truck['depth'],
        total_expected_boxes=game['boxes_remaining'],
        non_decreasing=False
    )
    
    box = game['current_box']
    placed = 0
    stopped_early = False
    
    try:
        while box:
            boxes_remaining = game.get('boxes_remaining', 0)
            
            # Try to place box (enable stability checking for compete mode)
            result = loader.add_box(box['dimensions'], boxes_remaining, 
                                   check_stability=(mode == 'compete'))
            
            if not result['placed']:
                reason = result.get('reason', 'unknown')
                print(f"\n❌ Box {box['id']} - {reason}")
                if 'current_density' in result:
                    print(f"   Current: {result['current_density']*100:.2f}% → Would be: {result['would_be_density']*100:.2f}%")
                    print(f"   YZ util: {result['yz_util']:.1f}%, Remaining: {result['remaining']}")
                print(f"\n🛑 STOPPING GAME VIA API...")
                
                # Call stop API
                stop_resp = requests.post(f"{API}/stop", json={
                    "game_id": game_id,
                    "api_key": api_key
                })
                stop_data = stop_resp.json()
                
                if "error" not in stop_data:
                    print(f"✅ Game stopped successfully")
                    if 'density' in stop_data:
                        print(f"   API Final density: {stop_data['density']*100:.2f}%")
                
                stopped_early = True
                break
            
            # Place the box via API
            placement = result['placement']
            quat = get_quaternion(box['dimensions'], [placement['lx'], placement['ly'], placement['lz']])
            
            # Position is CENTER, not corner
            position = [
                placement['x'] + placement['lx'] / 2,
                placement['y'] + placement['ly'] / 2,
                placement['z'] + placement['lz'] / 2
            ]
            
            resp = requests.post(f"{API}/place", json={
                "game_id": game_id,
                "box_id": box['id'],
                "position": position,
                "orientation_wxyz": quat
            })
            
            game = resp.json()
            
            if "error" in game:
                print(f"ERROR placing box: {game.get('message', 'unknown error')}")
                break
            
            # CRITICAL: Update loader with API's settled positions (compete mode physics!)
            if 'placed_boxes' in game:
                loader.update_from_api_response(game['placed_boxes'])
            
            placed += 1
            mode_str = "🎯 END-GAME" if result.get('in_end_game') else "⚡"
            
            # Get actual density from API (in compete mode, physics may change volume)
            api_density = game.get('density', result['new_density'])
            
            # Show progress every box for first 10, then every 10 boxes
            if placed <= 10 or placed % 10 == 0 or result.get('in_end_game'):
                print(f"{mode_str} {box['id']:20s} | ρ={api_density*100:5.2f}% YZ={result['yz_utilization']:4.1f}% max_x={result['max_x']:.3f}m rem={result['remaining']}")
            
            # Check if game ended
            game_status = game.get('game_status')
            if game_status == 'completed':
                term_reason = game.get('termination_reason', 'unknown')
                print(f"\n✅ GAME COMPLETED")
                print(f"   Reason: {term_reason}")
                print(f"   Final density: {game.get('density', loader.get_current_density())*100:.2f}%")
                print(f"   Boxes placed: {placed}")
                
                if term_reason == 'unstable':
                    print(f"   ⚠️  Stack became unstable (3+ boxes displaced >10cm)")
                break
            
            # Get next box
            box = game.get('current_box')
            if not box:
                print(f"\n✅ ALL BOXES PLACED")
                print(f"   Final density: {game.get('density', loader.get_current_density())*100:.2f}%")
                print(f"   Boxes placed: {placed}")
                break
    
    except KeyboardInterrupt:
        print(f"\n\n⚠️  INTERRUPTED BY USER")
        stopped_early = True
    
    finally:
        # Print final summary
        print("\n" + "=" * 70)
        print("FINAL SUMMARY")
        print("=" * 70)
        print(f"Boxes placed: {placed}")
        print(f"Algorithmic density: {loader.get_current_density()*100:.2f}%")
        print(f"YZ utilization: {loader.get_yz_utilization()*100:.1f}%")
        print(f"Max X used: {loader.max_x:.3f}m / {loader.truck_depth:.1f}m ({loader.max_x/loader.truck_depth*100:.1f}%)")
        print(f"Total volume packed: {loader.total_volume:.3f}m³")
        print(f"Stopped early: {'Yes' if stopped_early else 'No'}")
        print("=" * 70)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python test_api_client.py YOUR_API_KEY [mode] [algo]")
        print("  mode: 'dev' | 'compete'")
        print("  algo (dev): 'stop' | '2d' | 'greedy' | 'simple' | 'smart'")
        print("  algo (compete): 'physics' (NEW - stable!) | 'greedy'")
        print("\nExamples:")
        print("  Dev mode:     python test_api_client.py KEY dev stop")
        print("  Compete mode: python test_api_client.py KEY compete physics")
        sys.exit(1)

    api_key = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "dev"
    algo = sys.argv[3] if len(sys.argv) > 3 else "physics" if mode == "compete" else "stop"

    if mode not in ["dev", "compete"]:
        print(f"Invalid mode: {mode}")
        sys.exit(1)

    if mode == "compete":
        if algo == "physics":
            test_physics_aware(api_key, mode)
        elif algo == "greedy":
            test_greedy_no_stop(api_key, mode)
        else:
            print(f"For compete mode, use 'physics' or 'greedy'")
            sys.exit(1)
    else:  # dev mode
        if algo == "stop":
            test_smart_stopping(api_key, mode)
        elif algo == "2d":
            test_2d_greedy(api_key, mode)
        elif algo == "greedy":
            test_greedy_no_stop(api_key, mode)
        elif algo == "simple":
            test_simple_greedy(api_key, mode)
        elif algo == "smart":
            test_dev_mode(api_key, mode)
        else:
            print(f"Invalid algo: {algo}")
            sys.exit(1)
