"""
Dexterity Foresight Packing Challenge - Main Agent

This agent uses:
1. Heightmap-based placement (fast, accurate)
2. Analytical stability checking (prevents unstable collapses)
3. All 6 box rotations (maximizes packing options)
4. Smart stopping (stops at peak density to maximize score)

Usage:
    python agent.py          # dev mode (default)
    python agent.py dev      # dev mode (explicit)
    python agent.py compete  # compete mode (USE SPARINGLY!)
"""

import sys
import os
import requests
from dotenv import load_dotenv
from typing import Optional

from config import (
    API_BASE_URL,
    TRUCK_DEPTH, TRUCK_WIDTH, TRUCK_HEIGHT,
    DENSITY_STOP_THRESHOLD, MIN_PEAK_FOR_STOP,
)
from packer.heightmap import HeightmapPacker
from physics.simulator import StabilityChecker

# Load API key from .env
load_dotenv()
API_KEY = os.getenv("API_KEY")

if not API_KEY:
    print("ERROR: No API_KEY found in .env file")
    print("Create a .env file with: API_KEY=your_key_here")
    sys.exit(1)


def run_game(mode: str = "dev"):
    """
    Run a complete game.

    Args:
        mode: "dev" (no physics, unlimited) or "compete" (physics, scored)
    """
    print("=" * 70)
    print(f"  DEXPACKER AGENT - {mode.upper()} MODE")
    print("=" * 70)

    if mode == "compete":
        print()
        print("  WARNING: COMPETE MODE - This game is SCORED and PERMANENT!")
        print("  WARNING: Make sure you've verified in dev mode first.")
        print()
        confirm = input("  Type 'yes' to continue: ").strip().lower()
        if confirm != 'yes':
            print("  Aborted.")
            return

    # -- Start game --
    resp = requests.post(f"{API_BASE_URL}/start", json={
        "api_key": API_KEY,
        "mode": mode,
    })
    game = resp.json()

    if "error" in game:
        print(f"  ERROR: {game.get('message', game.get('error'))}")
        return

    game_id = game['game_id']
    truck = game['truck']
    total_boxes = game['boxes_remaining']

    print(f"  Game ID: {game_id}")
    print(f"  Truck:   {truck['depth']}m x {truck['width']}m x {truck['height']}m")
    print(f"  Boxes:   {total_boxes}")
    print("=" * 70)
    print()

    # -- Initialize packer & stability checker --
    packer = HeightmapPacker(
        truck_depth=truck['depth'],
        truck_width=truck['width'],
        truck_height=truck['height'],
    )

    stability = StabilityChecker(support_threshold=0.50)

    # Use stability checking in compete mode
    use_stability = (mode == "compete")

    box = game['current_box']
    placed = 0
    skipped = 0
    api_placed_boxes = []
    stopped_early = False
    final_density = 0.0

    try:
        while box:
            remaining = game.get('boxes_remaining', 0)

            # -- Find placement --
            result = packer.find_placement(
                box['dimensions'],
                check_stability=True,
            )

            if result is None:
                print(f"  [{placed + 1:4d}] X No placement found - stopping")
                stopped_early = True
                break

            # -- Check density stopping logic --
            current_density = packer.get_density()
            new_density = result['new_density']

            if (packer.peak_density > MIN_PEAK_FOR_STOP and
                    new_density < packer.peak_density * DENSITY_STOP_THRESHOLD):
                print(f"\n  [STOP] Density would drop to {new_density*100:.1f}% "
                      f"(peak was {packer.peak_density*100:.1f}%)")
                stopped_early = True
                break

            # -- Stability check (compete mode only) --
            if use_stability and api_placed_boxes:
                stab_result = stability.check_stability(
                    placed_boxes=api_placed_boxes,
                    new_center=result['center'],
                    new_dims=result['dims'],
                    new_mass=box.get('weight', 1.0),
                )
                if not stab_result['stable']:
                    skipped += 1
                    if skipped <= 5:
                        print(f"  [{placed + 1:4d}] ! Stability rejected "
                              f"(support: {stab_result['support_fraction']*100:.0f}%) - trying fallback")
                    fallback = _find_safe_fallback(packer, box['dimensions'])
                    if fallback:
                        result = fallback

            # -- Send placement to API --
            place_payload = {
                "game_id": game_id,
                "box_id": box['id'],
                "position": result['center'],
                "orientation_wxyz": result['quat'],
            }

            # -- Try placement (with retry on failure) --
            place_response = _try_place(place_payload, packer, box['dimensions'])

            if place_response is None:
                print(f"  [{placed + 1:4d}] X Placement failed - stopping")
                stopped_early = True
                break

            game = place_response

            # -- Update state from API response --
            if 'placed_boxes' in game:
                api_placed_boxes = game['placed_boxes']
                packer.rebuild_from_placed_boxes(api_placed_boxes)
            else:
                # If API didn't return placed_boxes, use our own tracking
                packer.commit_placement(result)

            placed += 1
            api_density = game.get('density', new_density)
            final_density = api_density

            # -- Progress output --
            if placed <= 20 or placed % 25 == 0 or placed == total_boxes:
                lx, ly, lz = result['dims']
                print(f"  [{placed:4d}/{total_boxes}] "
                      f"density={api_density*100:5.1f}% "
                      f"peak={packer.peak_density*100:5.1f}% "
                      f"max_x={packer.max_x:.3f}m "
                      f"box=({lx:.2f}x{ly:.2f}x{lz:.2f})")

            # -- Check game status --
            game_status = game.get('game_status', 'in_progress')
            if game_status == 'completed':
                term_reason = game.get('termination_reason', 'unknown')
                final_density = game.get('density', final_density)
                print(f"\n  Game ended: {term_reason}")
                if term_reason == 'unstable':
                    print(f"  ! Stack collapsed! (3+ boxes displaced >10cm)")
                break

            # -- Next box --
            box = game.get('current_box')
            if box is None:
                print(f"\n  All boxes placed!")
                break

    except KeyboardInterrupt:
        print(f"\n\n  Interrupted by user")
        stopped_early = True

    except Exception as e:
        print(f"\n  ERROR: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # -- Stop game if we're ending early --
        if stopped_early and game.get('game_status') != 'completed':
            print(f"  Calling /stop...")
            try:
                stop_resp = requests.post(f"{API_BASE_URL}/stop", json={
                    "game_id": game_id,
                    "api_key": API_KEY,
                })
                stop_data = stop_resp.json()
                if 'density' in stop_data:
                    final_density = stop_data['density']
                    print(f"  Stopped. Final density: {final_density*100:.2f}%")
            except Exception as e:
                print(f"  Stop failed: {e}")

        # -- Summary --
        print()
        print("=" * 70)
        print(f"  SUMMARY")
        print(f"  {'-' * 66}")
        print(f"  Boxes placed:   {placed}/{total_boxes} ({placed*100/max(total_boxes,1):.1f}%)")
        print(f"  Final density:  {final_density*100:.2f}%")
        print(f"  Peak density:   {packer.peak_density*100:.2f}% (at {packer.boxes_at_peak} boxes)")
        print(f"  Max X used:     {packer.max_x:.3f}m / {packer.truck_depth:.1f}m "
              f"({packer.max_x/max(packer.truck_depth, 0.01)*100:.1f}%)")
        print(f"  Volume packed:  {packer.total_volume:.3f}m3")
        if stopped_early:
            print(f"  Status:         STOPPED EARLY (to preserve density)")
        print("=" * 70)

        stability.cleanup()


def _try_place(payload: dict, packer: HeightmapPacker,
               original_dims: list) -> Optional[dict]:
    """
    Try to place a box via the API. If the first attempt fails (400 error),
    try a fallback: identity quaternion at current max_x on the floor.

    Returns the successful API response dict, or None if all attempts fail.
    """
    from packer.rotations import corner_to_center

    # Attempt 1: use the optimized placement
    try:
        resp = requests.post(f"{API_BASE_URL}/place", json=payload, timeout=30)
        data = resp.json()
    except Exception as e:
        print(f"  Network error: {e}")
        data = {"detail": str(e)}

    # Check if successful
    if data.get('status') == 'ok' or ('placed_boxes' in data):
        return data

    # Attempt 2: fallback with identity quaternion at safe floor position
    error_msg = data.get('detail', data.get('error', data.get('message', 'unknown')))
    lx, ly, lz = original_dims
    px = packer.max_x
    py = 0.0
    pz = 0.0

    if px + lx > packer.truck_depth:
        print(f"  Place failed ({error_msg}), no room for fallback")
        return None

    fallback_center = corner_to_center(px, py, pz, lx, ly, lz)
    payload_retry = dict(payload)
    payload_retry['position'] = fallback_center
    payload_retry['orientation_wxyz'] = [1.0, 0.0, 0.0, 0.0]

    try:
        resp2 = requests.post(f"{API_BASE_URL}/place", json=payload_retry, timeout=30)
        data2 = resp2.json()
    except Exception as e:
        print(f"  Fallback also failed: {e}")
        return None

    if data2.get('status') == 'ok' or ('placed_boxes' in data2):
        return data2

    error2 = data2.get('detail', data2.get('error', 'unknown'))
    print(f"  Place failed: {error_msg} | Fallback failed: {error2}")
    return None


def _find_safe_fallback(packer: HeightmapPacker,
                        dims: list) -> Optional[dict]:
    """
    Find a very conservative placement (floor level, against a wall)
    as a fallback when stability check rejects the optimal position.
    """
    from packer.rotations import get_fitting_orientations, corner_to_center

    orientations = get_fitting_orientations(
        dims, packer.truck_width, packer.truck_height, packer.truck_depth
    )

    for (lx, ly, lz), quat in orientations:
        # Try to place at current max_x on the floor
        px = packer.max_x
        py = 0.0
        pz = 0.0

        if px + lx > packer.truck_depth:
            continue
        if ly > packer.truck_width or lz > packer.truck_height:
            continue

        return {
            'corner': (px, py, pz),
            'dims': (lx, ly, lz),
            'quat': quat,
            'new_max_x': px + lx,
            'center': corner_to_center(px, py, pz, lx, ly, lz),
            'box_volume': lx * ly * lz,
            'new_density': (packer.total_volume + lx*ly*lz) /
                           ((px + lx) * packer.truck_width * packer.truck_height),
        }

    return None


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "dev"

    if mode not in ("dev", "compete"):
        print(f"Invalid mode: {mode}")
        print("Usage: python agent.py [dev|compete]")
        sys.exit(1)

    run_game(mode)
