"""
2D Heightmap-based placement engine for 3D truck packing.

Maintains a 2D grid (Y × X) where each cell stores the highest Z-value
(the "height" of the stack at that position). This dramatically speeds up
finding valid placements compared to checking all extremal points.

Key design decisions:
- Grid resolution: 1cm (configurable via config.py)
- Scoring: minimize max_x first, then maximize YZ area, then minimize Z
- Support checking: requires 50%+ of the box base to rest on a flat surface
"""

import numpy as np
from typing import List, Dict, Optional, Tuple

from config import (
    TRUCK_DEPTH, TRUCK_WIDTH, TRUCK_HEIGHT,
    HEIGHTMAP_RESOLUTION,
    SUPPORT_MIN_FRACTION,
)
from packer.rotations import get_fitting_orientations, corner_to_center


class HeightmapPacker:
    """
    Fast 3D packing using a 2D heightmap.

    The heightmap tracks the highest Z coordinate at each (x, y) grid cell.
    To place a box, we find a rectangle on the heightmap where the box can
    rest stably, and the resulting max_x is minimized.
    """

    def __init__(self, truck_depth: float = TRUCK_DEPTH,
                 truck_width: float = TRUCK_WIDTH,
                 truck_height: float = TRUCK_HEIGHT,
                 resolution: float = HEIGHTMAP_RESOLUTION):
        self.truck_depth = truck_depth
        self.truck_width = truck_width
        self.truck_height = truck_height
        self.resolution = resolution

        # Grid dimensions
        self.nx = int(truck_depth / resolution)  # X (depth) cells
        self.ny = int(truck_width / resolution)  # Y (width) cells

        # The heightmap: ny rows × nx cols, stores max Z at each (x, y)
        self.heightmap = np.zeros((self.ny, self.nx), dtype=np.float32)

        # Track placed boxes as (x1, y1, z1, x2, y2, z2) for API sync
        self.placed_boxes: List[Tuple[float, float, float, float, float, float]] = []
        self.total_volume = 0.0
        self.max_x = 0.0

        # Density tracking for smart stopping
        self.peak_density = 0.0
        self.boxes_at_peak = 0

    def _pos_to_grid(self, pos: float, axis: str) -> int:
        """Convert a world position to grid index."""
        return int(pos / self.resolution)

    def _grid_to_pos(self, idx: int) -> float:
        """Convert a grid index back to world position."""
        return idx * self.resolution

    def _get_support_z(self, gx: int, gy: int, gcx: int, gcy: int) -> float:
        """
        Get the Z level where a box of grid size (gcx, gcy) can rest
        at grid position (gx, gy).

        Returns the maximum heightmap value within the footprint.
        The box must sit on top of whatever is highest underneath it.
        """
        region = self.heightmap[gy:gy + gcy, gx:gx + gcx]
        return float(np.max(region))

    def _check_support_quality(self, gx: int, gy: int, gcx: int, gcy: int,
                                support_z: float) -> float:
        """
        Check what fraction of the box's base is supported at support_z.

        A cell "supports" the box if its heightmap value equals support_z
        (meaning there's something directly under it at that height).
        Floor (z=0) always provides full support.
        """
        if support_z < 1e-6:
            return 1.0  # On the floor — fully supported

        region = self.heightmap[gy:gy + gcy, gx:gx + gcx]
        total_cells = gcx * gcy
        if total_cells == 0:
            return 0.0

        # Increased tolerance to 3cm to allow stacking on gravity-settled boxes
        supported_cells = np.sum(np.abs(region - support_z) < 0.03)
        return float(supported_cells) / float(total_cells)

    def _update_heightmap(self, gx: int, gy: int, gcx: int, gcy: int, z_top: float):
        """Set the heightmap to z_top for the footprint of a placed box."""
        self.heightmap[gy:gy + gcy, gx:gx + gcx] = np.maximum(
            self.heightmap[gy:gy + gcy, gx:gx + gcx], z_top
        )

    def get_density(self) -> float:
        """Current packing density."""
        if self.max_x < 1e-6:
            return 0.0
        return self.total_volume / (self.max_x * self.truck_width * self.truck_height)

    def rebuild_from_placed_boxes(self, placed_boxes_api: List[Dict]):
        """
        Rebuild internal state from the API's placed_boxes response.
        This is critical in compete mode where physics settles boxes
        to different positions than where we placed them.
        """
        self.heightmap[:] = 0.0
        self.placed_boxes.clear()
        self.total_volume = 0.0
        self.max_x = 0.0

        for box in placed_boxes_api:
            center = box['position']
            dims = box['dimensions']

            hx, hy, hz = dims[0] / 2.0, dims[1] / 2.0, dims[2] / 2.0

            # Reconstruct rotated dims using quaternion orientation
            if 'orientation_wxyz' in box:
                qw, qx, qy, qz = box['orientation_wxyz']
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
                hx, hy, hz = rhx, rhy, rhz

            x1 = center[0] - hx
            y1 = center[1] - hy
            z1 = center[2] - hz
            x2 = center[0] + hx
            y2 = center[1] + hy
            z2 = center[2] + hz

            self.placed_boxes.append((x1, y1, z1, x2, y2, z2))
            self.total_volume += dims[0] * dims[1] * dims[2]
            self.max_x = max(self.max_x, x2)

            # Update heightmap
            gx1 = max(0, int(x1 / self.resolution))
            gy1 = max(0, int(y1 / self.resolution))
            gx2 = min(self.nx, int(x2 / self.resolution) + 1)
            gy2 = min(self.ny, int(y2 / self.resolution) + 1)

            if gx2 > gx1 and gy2 > gy1:
                self.heightmap[gy1:gy2, gx1:gx2] = np.maximum(
                    self.heightmap[gy1:gy2, gx1:gx2], z2
                )
        
        # After rebuilding fully, check density
        current_density = self.get_density()
        if current_density > self.peak_density:
            self.peak_density = current_density
            self.boxes_at_peak = len(self.placed_boxes)

    def find_placement(self, dims: List[float],
                       check_stability: bool = True) -> Optional[Dict]:
        """
        Find the best placement for a box with given dimensions.

        Tries all 6 orientations at every valid grid position and picks
        the one that minimizes px+lx (keeps the pack front tight).

        Args:
            dims: [length, width, height] from the API
            check_stability: whether to require support underneath

        Returns:
            Dict with placement info, or None if no valid placement exists.
        """
        orientations = get_fitting_orientations(
            dims, self.truck_width, self.truck_height, self.truck_depth
        )

        if not orientations:
            return None

        best_score = (float('inf'), 0.0, float('inf'))  # (px+lx, -yz_area, z)
        best_result = None

        # Step size for scanning — use larger steps for speed, smaller for accuracy
        step = max(1, int(0.02 / self.resolution))

        for (lx, ly, lz), quat in orientations:
            gcx = max(1, int(lx / self.resolution))
            gcy = max(1, int(ly / self.resolution))

            max_gx = self.nx - gcx
            max_gy = self.ny - gcy

            if max_gx < 0 or max_gy < 0:
                continue

            for gx in range(0, max_gx + 1, step):
                px = self._grid_to_pos(gx)

                for gy in range(0, max_gy + 1, step):
                    py = self._grid_to_pos(gy)
                    
                    # Strict boundary checks to avoid 400 errors
                    if px + lx > self.truck_depth + 1e-5:
                        continue
                    if py + ly > self.truck_width + 1e-5:
                        continue

                    support_z = self._get_support_z(gx, gy, gcx, gcy)
                    pz = support_z

                    if pz + lz > self.truck_height + 0.001:
                        continue

                    if check_stability:
                        support_frac = self._check_support_quality(
                            gx, gy, gcx, gcy, support_z
                        )
                        if support_frac < SUPPORT_MIN_FRACTION:
                            continue

                    # Score: pack as deep (small X) as possible
                    local_x_reach = px + lx
                    yz_area = ly * lz
                    score = (local_x_reach, -yz_area, pz)

                    if score < best_score:
                        best_score = score
                        new_global_max_x = max(self.max_x, local_x_reach)
                        best_result = {
                            'corner': (px, py, pz),
                            'dims': (lx, ly, lz),
                            'quat': quat,
                            'new_max_x': new_global_max_x,
                            'score': score,
                        }

        if best_result is None:
            return None

        px, py, pz = best_result['corner']
        lx, ly, lz = best_result['dims']
        box_vol = lx * ly * lz
        new_volume = self.total_volume + box_vol
        new_max_x = best_result['new_max_x']
        
        # Guard against zero max_x edge case
        actual_max_x = max(new_max_x, 1e-6)
        new_density = new_volume / (actual_max_x * self.truck_width * self.truck_height)

        best_result['new_density'] = new_density
        best_result['center'] = corner_to_center(px, py, pz, lx, ly, lz)
        best_result['box_volume'] = box_vol

        return best_result

    def commit_placement(self, result: Dict):
        """
        Commit a placement to internal state.
        Call this after the API confirms the placement successfully.
        """
        px, py, pz = result['corner']
        lx, ly, lz = result['dims']
        x2, y2, z2 = px + lx, py + ly, pz + lz

        self.placed_boxes.append((px, py, pz, x2, y2, z2))
        self.total_volume += result['box_volume']
        self.max_x = max(self.max_x, x2)

        # Update heightmap
        gx = max(0, int(px / self.resolution))
        gy = max(0, int(py / self.resolution))
        gx2 = min(self.nx, int(x2 / self.resolution) + 1)
        gy2 = min(self.ny, int(y2 / self.resolution) + 1)
        if gx2 > gx and gy2 > gy:
            self._update_heightmap(gx, gy, gx2 - gx, gy2 - gy, z2)

        # Track peak density
        density = self.get_density()
        if density > self.peak_density:
            self.peak_density = density
            self.boxes_at_peak = len(self.placed_boxes)
