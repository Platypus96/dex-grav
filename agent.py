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
import json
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

    if "error" in game or "detail" in game:
        err = game.get('detail', game.get('error', game))
        if isinstance(err, dict):
            print(f"  ERROR: {err.get('message', err.get('error', err))}")
        else:
            print(f"  ERROR: {err}")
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

    stability = StabilityChecker(support_threshold=0.60)

    # Use analytical stability checking in compete mode
    use_stability = (mode == "compete")

    box = game['current_box']
    placed = 0
    skipped = 0
    consecutive_skips = 0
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
                    consecutive_skips += 1
                    if skipped <= 10:
                        print(f"  [{placed + 1:4d}] ! Stability rejected "
                              f"(support: {stab_result['support_fraction']*100:.0f}%, "
                              f"com: {stab_result.get('com_stable', '?')}) - trying floor")
                    
                    # Try placing on the floor instead of advancing max_x
                    floor_result = packer.find_placement(
                        box['dimensions'],
                        check_stability=False,  # Floor placements are inherently stable
                    )
                    if floor_result:
                        # Only use if it lands on the floor (z ~= 0)
                        corner_z = floor_result['corner'][2]
                        if corner_z < 0.02:
                            result = floor_result
                        else:
                            # If even the best unchecked placement is off-ground, just use it
                            result = floor_result
                    
                    if consecutive_skips >= 20:
                        print(f"\n  [STOP] Too many consecutive stability rejections")
                        stopped_early = True
                        break
                else:
                    consecutive_skips = 0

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
            
            # -- Dump JSON state for Frontend visualizer --
            try:
                _dump_dashboard(game, packer, api_placed_boxes, api_density, placed, total_boxes, game_id)
            except Exception as e:
                print(f"  Warning: failed to write dashboard.json: {e}")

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


def _dump_dashboard(game, packer, api_placed_boxes, api_density, placed, total_boxes, game_id):
    """Write dashboard.json for the 3D web frontend visualizer."""
    boxes_to_dump = []
    
    if api_placed_boxes:
        for b in api_placed_boxes:
            boxes_to_dump.append({
                "position": b['position'],
                "dimensions": b['dimensions'],
                "orientation_wxyz": b.get('orientation_wxyz', [1, 0, 0, 0]),
            })
    else:
        for b in packer.placed_boxes:
            lx = b[3] - b[0]
            ly = b[4] - b[1]
            lz = b[5] - b[2]
            cx = b[0] + lx/2
            cy = b[1] + ly/2
            cz = b[2] + lz/2
            boxes_to_dump.append({
                "position": [cx, cy, cz],
                "dimensions": [lx, ly, lz],
                "orientation_wxyz": [1, 0, 0, 0],
            })
    
    with open('dashboard.json', 'w') as f:
        json.dump({
            "truck": {
                "depth": packer.truck_depth,
                "width": packer.truck_width,
                "height": packer.truck_height,
            },
            "boxes": boxes_to_dump,
            "density": api_density,
            "placed": placed,
            "total": total_boxes,
            "game_id": game_id,
        }, f)


def _try_place(payload: dict, packer: HeightmapPacker,
               original_dims: list) -> Optional[dict]:
    """
    Try to place a box via the API. If it fails, retry by dropping it from
    slightly higher (Z+1cm, Z+2cm, etc.) to avoid physics clipping.
    If all Z-retries fail, fallback to the floor.
    """
    from packer.rotations import corner_to_center

    error_msg = "unknown error"
    
    # Attempt 1: Try the exact placement, then Z+1cm, Z+2cm, Z+3cm
    for z_offset in [0.0, 0.01, 0.02, 0.03]:
        retry_payload = dict(payload)
        retry_payload['position'] = [
            payload['position'][0],
            payload['position'][1],
            payload['position'][2] + z_offset
        ]
        
        try:
            resp = requests.post(f"{API_BASE_URL}/place", json=retry_payload, timeout=30)
            data = resp.json()
        except Exception as e:
            print(f"  Network error: {e}")
            break

        if data.get('status') == 'ok' or ('placed_boxes' in data):
            if z_offset > 0.0:
                print(f"  [Auto-Correction] Lifted box by {z_offset*100:.0f}cm to prevent clipping.")
            return data

        error_msg = data.get('detail', data.get('error', data.get('message', 'unknown')))
        if isinstance(error_msg, dict):
            error_msg = error_msg.get('message', error_msg.get('error', str(error_msg)))
            
        # If it's an out-of-bounds error, lifting it higher won't help.
        if "out of bounds" in str(error_msg).lower() or "outside truck" in str(error_msg).lower():
            break

    # Attempt 2: fallback with identity quaternion at safe floor position (max_x)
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
        print(f"  [Fallback] Relegated to floor placement due to: {error_msg}")
        return data2

    error2 = data2.get('detail', data2.get('error', 'unknown'))
    print(f"  Place failed: {error_msg} | Fallback failed: {error2}")
    return None


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "dev"

    if mode not in ("dev", "compete"):
        print(f"Invalid mode: {mode}")
        print("Usage: python agent.py [dev|compete]")
        sys.exit(1)

    run_game(mode)
