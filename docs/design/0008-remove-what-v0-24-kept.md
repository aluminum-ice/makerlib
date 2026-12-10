# 0008: v0.25.0 removes what v0.24 kept for one release

- **Status:** Implemented
- **Implemented:** v0.25.0
- **Supersedes:** –

## 1. Problem

v0.24 changed several constructions and one strain model, and kept the old ones reachable for one
release (0005), along with a build-record key deprecated since v0.22. They are due to go in v0.25.0.

## 2. Design

v0.25.0 removes:

- **The public off switches**, and the parameters themselves:
  - `fast=` from `shapes.profiled_extrude`, `profiled_cutter`, `sweep_outline`, `edge_ring`,
    `fillet_ring`, `round_ring` and `chamfer_ring`; `clips.round_clip`; `cords.cord_tunnel`;
    `hose.LocLine.socket_body`; `joints.edge_band` and `LipJoint`'s `fast` field;
    `flexures.FlexTab.cutter`; `storage.cell_tray`; `tambour.Tambour.shutter`;
  - `merge2d=` from `features.vent_slots`, `features.arc_scale` and `joints.groove_ring`.

  These are everything whose docstring says "kept for one release" or "kept for 0.24 only". Where
  makerlib itself still needs an old construction (the rings' sweeps, a hose socket that can't
  close), it stays as private code.
- **The build record's flex `margin` key**, a copy of `headroom` deprecated in v0.22.
- **`SnapPeg`'s grace:** with `arm=None`, a peg whose strain measured to the barb is over its limit
  but measured to the tip is within it is refused, no longer kept at the tip's number with a
  warning. `arm="tip"` still selects the old model explicitly.

  *Added in implementation:* `SnapPeg`'s own default (d 5, h 9, barb 0.3, `"snug"`) is such a peg:
  2.3 % measured to the barb. A default that's refused is no default, so the default `h` becomes 12,
  the length the Pi 5 rack moved to in v0.24 (1.2 %).
- **The v0.22.1 strain-warning shims:** `flex.StrainWarning`, `flex.graced` and `check_block`'s
  ignored `was=` argument.

The import paths that moved in v0.22 and v0.23 stay: 0005 keeps old import paths as re-exports, with
no end date.

## 3. Output

No STL changes for a design that doesn't pass `fast=False` or `merge2d=False`: those were never the
default in v0.24. None of the designs in the designs repository pass them.

## 4. Testing

The tests that called each off switch and compared it with v0.23's output are removed; every other
test is unchanged and passes. A call with `fast=` or `merge2d=` fails with a `TypeError`.

## 5. Migration

- A design that passed `fast=False` or `merge2d=False`: drop the argument (its STL changes as
  v0.24's did).
- Code that reads a build record's flex `margin`: read `headroom`.
- A `SnapPeg` that relied on the grace: make the peg longer or the barb smaller, or pass
  `arm="tip"`. A `SnapPeg` built with the default height is now 12 mm tall, not 9: pass `h=9` (and
  `arm="tip"`) to keep the old peg.
- Code that imports `StrainWarning` or `graced`: remove it.
