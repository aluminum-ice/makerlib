# 0018: Bowden tube sockets, filament paths and a printer-chamber environment

- **Status:** Implemented
- **Implemented:** v0.32.0
- **Supersedes:** –

## 1. Problem

makerlib has nothing for parts that filament runs through: a splitter, a feeder's guide, a mount
for a tube fitting. A design has to size a push-fit collet's pocket, the tube's bore and the
channel by hand, and the usual mistakes are invisible until a print jams:

- **A pocket sized for another fitting.** A pocket made for a different collet leaves the ECAS04
  collet sitting short or loose, so the tube doesn't line up with the channel.
- **A step facing the filament.** The tip catches on a channel that steps down to the tube's bore,
  on a tube end that stands proud of the channel, and on an edge where two halves don't line up.
- **A merge where one branch's filament crosses the other's channel at an angle.**

The material reports (0011) also have no environment for a part inside a 3D printer's heated
chamber. The H2 series heats its chamber to 65 °C, which softens PLA and comes within 3 °C of
PETG's softening temperature.

## 2. Evidence

A rebuild of a two-into-one PTFE tube splitter shows all three mistakes: 江海's 铁氟龙管2进1出,
MakerWorld 486001, CC BY-NC 4.0. It is two 5 mm halves held by four M3 screws. Measured from the
designer's STEP files:

- **The pockets.** They are 8.2 mm across and 4.2 mm deep, with a 9.0 mm ring groove 2.1 to 3.1 mm
  down. An ECAS04 collet has its flange's underside 5.28 mm above its bottom end. In that pocket it
  bottoms out with the flange 1.1 mm proud. Its 8.47 mm barb then sits 1.3 to 1.8 mm down, above
  the groove, pressed into the 8.2 bore. In a part split through the axis, that pushes the halves
  apart.
- **The outlet.** The joined channel narrows to 2.2 mm, then meets a 4.2 mm bore whose floor is
  the tube's stop. A 4 × 2 mm tube's 2.0 bore is narrower than that 2.2 hole, so the tube's end
  stands 0.1 mm into the path all round. It is up to 0.2 mm on one side, because the tube can sit
  0.1 off centre in the 4.2 bore. Filament from each inlet leaves the last bend pressed against
  opposite sides of the channel. So only one inlet's filament meets the side where the tube's end
  stands proud: the owner reports catching from one inlet only.
- **The halves.** They are located only by M3 screws in 3.2 mm holes: they can shift 0.2 mm.

The owner prints the splitter to feed TPU and a second filament to one extruder of a Bambu H2C. It
sits inside the chamber, under the glass top.

## 3. Design

### 3.1 `makerlib.bowden`

**`COLLETS`** holds the collets for 4 mm tube, measured from the collet's bottom end. **ECAS04** is
measured from a CAD model of it (body, seal retainer, plunger, grab ring), not a datasheet: its
`src` says so. Its numbers:

- the sleeve below the flange: 8.0 mm across;
- a one-way barb: a ramp from 8.0 at 2.35 mm out to 8.47 at 2.88 mm, then a step back to 8.0;
- the flange's underside at 5.28 mm, 10.45 mm across and 1.42 mm thick;
- the plunger's top at 8.5 mm.

**`TubeSocket(collet="ECAS04", tube_id=2.0, flow="in", tube_len=3.0, fit="press", tube_fit="press",
split=True, stop_d=None)`** is the hole a collet and its tube go in. Its face (where the flange
sits) is at z = 0, and it goes down, as LocLine's does. From the face down:

- **The pocket:** body_d + fit across. It is flange_z + 0.05 deep, so the flange seats before the
  collet bottoms out.
- **The barb's groove** (split only): barb_d + fit across, from the barb's step less 0.05 down to
  its ramp's foot plus 0.05. When the halves close round the barb, it holds the collet both ways. A
  one-piece part (`split=False`) gets a plain bore, and the barb bites into it as a press fit.
- **A 45° lead-in** from the pocket's floor into the tube's bore. It leaves the collet's foot 0.5 mm
  of floor.
- **The tube's bore:** tube_od + tube_fit across, `tube_len` long (at least 2).
- **The stop**, with a hole through it:
  - `flow="in"` (filament leaves the tube into the part): tube_id + STEP (0.3);
  - `flow="out"` (filament leaves the part into the tube): tube_id − NECK_UNDER (0.1).
  Either way the bore only widens in the direction the filament runs, or narrows into something
  that is already narrower.

It refuses these, with a message:

- a `tube_id` outside 1.75 to 3.5;
- a `tube_len` under 2;
- an "out" hole wider than the tube's bore;
- an "in" hole narrower than it;
- any hole under 1.85.

`.cutter(through)`, `.depth` (to the stop), `.pocket_d`, `.pocket_depth`, `.groove`, `.widest`,
and `.interface()` (type "bowden-socket").

**`filament_channel(path, d, s0, s1, sides=48)`** sweeps a circle of diameter d along a
`TrackPath` as one polyhedron (sweep_path's points profile). It is centred on z = 0, the plane a
two-half part is split on, so each half holds half the channel and the layer lines run along it.

**`merge_paths(angle=15, r=40, lead=0)`** gives two centrelines, left and right. Each comes in
straight, `angle` off the outlet's axis, then turns onto the axis round one arc of radius r,
arriving at (0, 0) heading +y. Two channels of diameter d along them overlap from where each
centreline is d / 2 off the axis. The joined channel is 2 d across there, and d at (0, 0). Each
arm's outer wall runs on unbroken into the outlet's, so the filament's tip slides along it.

```python
inlet, outlet = TubeSocket(flow="in"), TubeSocket(flow="out")
left, right = merge_paths(15, 40)
cut = filament_channel(left, 2.3) + filament_channel(right, 2.3) + ...
```

### 3.2 A "printer chamber" environment

`plastics.ENVIRONMENTS` gains **"printer chamber"**:

| | Value | Sources |
| --- | --- | --- |
| Max | 65 °C | ENV-PC1: Bambu Lab's H2C launch post lists "Active chamber heating: 65°C" |
| Min | room temperature | |
| Wet | no | |
| Sun | no | |

Some H2C printers have reached 70 °C. Bambu support called that a defect and recommends 65 °C. The
source's note records it, and the table keeps 65.

With the existing rules, the flags are:

- PLA (55 °C) and TPU 95A (50 °C): heat;
- PETG (68 °C): near softening, a caution (0014);
- ABS, ASA, nylon and PC: nothing.

Nylon's softening note already says its glass transition is 49 to 66 °C. Its report repeats it.

## 4. Output

No STL changes: nothing existing uses the new module or environment.

## 6. Alternatives

- **A recipe-level pocket in the splitter.** It would be the same numbers, written once more in the
  next design that holds a collet.
- **Parallel inlets with an S-bend**, as the original has: 13 degrees in, then 13 out. That is
  26 degrees of bending for the filament, against 15 for one arc. The tubes bend the rest of the
  way outside, in PTFE, where friction is lower.
- **A heat-only flag for chambers**, with no new environment: a report that says "indoors" for a
  part at 65 °C would mislead.

## 7. Non-goals

- **Friction.** No coefficient for filament on printed plastic is modelled. What these blocks
  control is geometry: no faces that look back up the path, gentle bends and tight channels.
- **Other collets.** PC4-M6 and PC4-M10 threaded fittings, and Bambu's pneumatic coupler, are left
  until a design measures one.
- **Tubes other than 4 mm across.**

## 8. Testing

`tests/test_bowden.py` covers:

- **ECAS04 socket sizes:** both flows, and 2.5 mm tube.
- **Refusals.**
- **The collet in a split socket:** an ECAS04, turned from COLLETS with its flange on the face,
  meets the block nowhere. With `split=False`, only the barb's ring (about 1 mm³) overlaps.
- **The tube:** a 4.0 tube passes to the stop and no further.
- **`merge_paths`:** both arms end at (0, 0) heading +y, and start where the docstring says.
- **Channels:** a straight channel's volume, and two merged channels no wider than 2 d across the
  axis.

`tests/test_plastics.py` checks the printer chamber's flags. `make lint` checks
`docs/materials.md`.

## 9. Migration

None.
