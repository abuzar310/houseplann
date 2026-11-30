# What was wrong with the first 3D model (checked 2026-11-30)

The first model (`main`, mid-2026) was traced from pictures of the two plan PDFs ("pixel-calibrated") as a grid
of touching rectangles. The remake reads the PDFs' own vector lines instead: every one of the 41 dimensions written on
the drawings matches the new geometry within 0.1 inch (`plan/dimension-check.txt`, made by `tools/check_dims.py`).
`tools/overlay_old.py` draws the old rooms over the real walls.

## Sizes and layout
| Room | Drawing | Old model |
|---|---|---|
| Kitchen | 10'-0" x 11'-3" | 12' x 17'-6" (75" too deep) |
| Dining | 10'-0" x 13'-7½" | 9' x 17'-6" |
| Every rear room (bedrooms, toilets) | 16'-0" deep | 17'-0" |
| Bedroom 2 | 11'-6" wide | 12' |
| Bedroom 2 toilet | 5'-0" x 7'-6" | 6' x 6' |
| Bedroom 2 wardrobe | 8'-1½" deep | 11' |
| Pebble court | 5'-0" deep | 3' |
| Parking | 11'-6" x 18'-11" | 12' x 16'-6" |
| First-floor corridor | 5'-3" wide, running across the house | a 6' x 12' box |
| Balcony | 20'-9" x 8'-6", at the front right corner | 27' wide, in the middle of the front |
| Gym | 5'-0" wide | 6' |

- Missing rooms and parts: the small room beside the kitchen (5'-0" deep), the first-floor corridor and the 5'-3"
  walkway over the living room, the front strip on the first floor, the three seat steps in the cubical sitting,
  the entrance steps.
- Walls sat on the room edges, so every room lost 2¼" to 4½" on each side. Now walls are where the drawing puts them,
  9" outside and 4½" inside.

## Things the old model got wrong or made up
- Compass: the drawing's north points right, so the road side is east and the left side is south. The old model
  called the left side "west" and lit the house from the wrong side.
- Double height: the old model opened the whole living room up to the roof and put a floor over the foyer. The
  drawings mark the foyer as double height, and the living room's two sides (or its middle: the two sheets differ).
- Doors and windows: the drawing has no window marks at all and shows doors only as gaps. The old model's windows
  were invented and its doors placed by eye. The remake takes every door gap from the drawing.
- The plan view rendered blank, the inside was grey boxes, and there were no real materials or light.
