"""
makerlib: reusable building blocks for parametric 3D-printed parts (Python + solid2 -> OpenSCAD).

    from makerlib import *

Modules
  fit       clearances (EPS, clearance(), hole(), slot(), pocket(), fit profiles; FIT_NAMES, "press" to "pip"),
            strain limits by material (strain_limit, materials: once / repeated, along / across the layers),
            modulus (by material, profile-settable), fit_value (a fit name or mm)
  plastics  material reports (docs/design/0011): report(record), each part's flexing features in every printed,
            moulded and filled plastic, service-environment flags and a recommendation; python -m makerlib.plastics
  sources   where every material number comes from (makerlib.sources.SOURCES, by slug); docs/materials.md
  flex      beam strain formulas (cantilever, tapered_cantilever, cantilever_sections, gusset_cantilever,
            fixed_beam, c_ring, film_bend, deflection_for, ring_ovalize, ring_stretch, clamped_plate, torsion
            (torque=), pulled_ring, cantilever_load, cantilever_on_arm, path_spring: any
            spring drawn as a path), the
            Flexing base every flexing block shares, and the strain check they use (check_strain for a recipe's
            own, check_load for a part that carries a load, by its stress: over the limit is refused; build records list each block's headroom and parts)
  shapes    rounded_rect, rounded_box, round_corners, prism, views, flatted_circle, rounded_cuboid,
            sweep_outline, edge_ring (round, chamfer or fillet a ring's edge, inside or out; one polyhedron in a
            recipe; round_corners rounds any outline), arc_slot, teardrop, fluted_circle, lathe,
            arc_points, ridged_circle, chamfered_cylinder (edge specs at either end), stadium_2d, profiled_extrude,
            profiled_cutter (square= with a step or 45° end), hole_fillet, loft (twisted, scaled solids from any
            outline), notched_circle, regular_polygon_points, hex_profile, ...
  paths     TrackPath (lines and arcs by arc length, angles, offsets), outline_path, sweep_path (part of a path,
            seamless; a points profile makes one polyhedron), stroke_2d (round-capped stroke)
  tambour   Tambour: a slatted shutter and its channel, bend and strain checks, lead slat, a handle of
            your own, hard stop
  screws    screw_hole (countersunk, button, socket or hex heads; pin-hex/pin-Torx security; slot_to= a slot), nut_trap,
            bolt_length, head_fits, head_pocket (the pocket a head gets) and the screw table
  seals     ORingGland (face/piston/rod O-ring grooves with a hard stop), FlatGasket, foam_force, oring/pick_ring (AS568, ISO 3601-1)
  cords     cord sizes, cord_hole, cord_tunnel, bail
  layout    place, corners, grid, line, polar, mirror_copy, row (n items with walls between), hex_grid, orient
            (turn a part modelled along +z to another axis)
  patterns  hole_pattern presets (Pi B, Pi Zero, 2.5in drive, fans, Bambu H2 exhaust), standoffs, perforation
            (hex/round/slot hole fields with count and open area, keepout_mode; Perforation.plate), bottle-cage
            bolts, wrap_pattern (printable textures and surface's line patterns wrapped on a body; inner= opt-in), radial_solid, kumiko
            (asanoha and triangle lattices with even bars, fit to the field)
  surface   pattern_fill: lines engraved, raised or sunk between on a flat face (wave fans, tumbling blocks,
            pinwheel, herringbone, hemp leaf, hexagons, ...: LINE_PATTERNS, or a LinePattern of your own)
  features  port_cutout, window, tube_window, rounded_cutout, vent_slots (2D-first), bore
            (teardrop too), recess, label, label_2d, ring_slot, arc_scale (2D-first),
            pull_handle, support_wedge, PegKnob,
            pole_bore, pole_interface
  storage   profile_tray (bins and drawers from their end view), DrawerFit (a drawer and its cavity),
            cell_tray (corner_r=), Nesting (cups that stack), vase_body
  magnets   magnet_pocket and the disc magnet table
  threads   Thread: threaded rod and hole, single or multi-start, trapezoid/round/sine/polygon profiles,
            rest_angles, tooth width, backlash, scaled bores, partial lugs, report() (no BOSL2)
  bayonet   Bayonet: a lid that drops on, twists and locks: lugs, sloped tracks that draw it down, a stop, a click
  knurl     knurl (exact diamond/helical/straight V-groove polyhedron), knurl_aligned, knurl_offsets
  devices   sizes of the things designs hold (AirTags, Flipper Zero, its Wi-Fi devboard, the Raspberry Pi 4B),
            an AirTag's estimated outline and pocket, and battery cells (CELLS, cell: the largest
            AAA to D, CR2, CR123A, 14500 to 26650, protected or not)
  hose      LocLine (Loc-Line hose socket), twisted_vanes (flow straighteners and swirl fins)
  bowden    TubeSocket (a push-fit collet's socket for PTFE tube: pocket, barb groove for split parts, tube
            bore, stop; COLLETS: ECAS04), filament_channel, merge_paths (two branches arriving along the
            outlet's axis)
  gears     Gear (an involute gear, a ring gear's opening or a rack; helical, herringbone; mesh(): how far
            apart a pair goes, and whether it runs)
  webbing   webbing_slot (open J or closed strap slot), webbing_plate (MOLLE bases, translators), WEBBING, PALS
  acoustics pipe_frequency, pipe_length (whistles, flutes, chimes), note_frequency, nearest_note, cents
  joints    PanelGroove, WallScrews, LipJoint (optional snap bead, rounded or placed, vertical gap, swapped lip),
            SplitLip (stretches split by masks()), edge_band, TongueGroove, Dovetail, mate (each makes both sides
            of the joint)
  slidekey  SlideKey (T-rail and T-slot, lead-ins, detent; still importable from joints)
  flexures  SnapHook, FlexTab, FlexStrip, DetentBeam, inset_slot, SpringClip, SeamClip, SnapPeg (snap tabs,
            flexure buttons, belt clips, seam clips, snap pegs; each checks its bending strain; still importable
            from clips, SnapPeg from joints), LivingHinge (a fold line printed flat; HINGE_MATERIALS), FinGrip
            (leaning fins that grip round things, inside a bore or outside a plug), FoldedSpring (a flat
            spring that pushes along its own length)
  clips     u_clip (round or square), RoundClip (gap direction, lead-in lip, eccentric outside, fillets)
  latches   ClipLatch (an over-centre clip latch, a C clip or open hook, its lugs and pins)
  hinges    SnapPivot (a tapered peg and its slotted socket, for pinless hinges and latches),
            lug_profile, hinge_pin, pin_hole (pinned hinges and latches with printed pins), KnuckleHinge (knuckles
            on a pin or screw; still importable from latches), TiltJoint (a tilting bracket: a tongue in a fork,
            locked by a bolt in an arc slot), PipJoint (a print-in-place pivot, "pip" fit)
  slices    slice_z, arrange, cut: print a part in layers, keep one side of a plane
  interfaces  check_mate: do two parts' interface records agree?
  printcheck  what a build warns of: a screw head's pocket printed face down with nothing under its ceiling's edge, and
            sheets of no thickness (not a top-level name: from makerlib.printcheck import print_warnings)
  recipe    Recipe: CLI flags, --schema, --stl, build.json provenance; facets, current_fn (how many sides
            OpenSCAD gives a circle at the part's $fn)
"""
__version__ = "0.35.0-beta.1"

from .fit import (EPS, OVERSHOOT, clearance, hole, slot, pocket, fits, load_profile, strain_limit, materials, material_name,
                  USES, LAYERS, FIT_NAMES, HINGE_MATERIALS, modulus, strength, friction, warm, fatigue_margin, growth, GROWS_ON, fit_value)
from . import flex
from .flex import (cantilever, deflection_for, tapered_cantilever, cantilever_sections, gusset_cantilever,
                   fixed_beam, c_ring, film_bend, ring_ovalize, ring_stretch, clamped_plate, torsion, torsion_torque,
                   Flexing, check_strain, cantilever_on_arm, cantilever_load, pulled_ring, path_spring, path_spring_shape,
                   bend_stress, fillet_factor, check_load, cantilever_force, hold, wedge_stays)
from .shapes import (rounded_rect, rounded_box, round_corners, stadium_2d, shell, slab,
                     chamfer_corners_2d, gusset, tube, prism, views, flatted_circle, corner_radii, CORNERS,
                     rounded_cuboid, sweep_outline, arc_slot, fluted_circle,
                     arc_points, lathe, teardrop, ridged_circle, ridged_points, chamfered_cylinder,
                     profiled_extrude, profiled_cutter, hole_fillet, SQUARE_ENDS, loft, notched_points,
                     notched_circle, regular_polygon_points, edge_ring, EDGE_FACES, EDGE_SIDES, hex_profile)
from .paths import TrackPath, outline_path, sweep_path, stroke_2d
from .tambour import Tambour
from .screws import (screw_interface, screw_hole, nut_trap, screw, shank_d, bolt_length, head_fits, SCREWS, BOLT_LENGTHS,
                     head_size, head_pocket)
from .layout import place, corners, grid, line, polar, mirror_copy, row, Row, hex_grid, HexGrid
from .patterns import (hole_pattern, custom_pattern, standoffs, HolePattern, PRESETS, perforation, Perforation, HOLE_KINDS,
                       KEEPOUT_MODES, wrap_pattern, WRAP_MOTIFS, BOTTLE_CAGE_SPACING, radial_solid, kumiko,
                       KUMIKO_PATTERNS)
from .surface import pattern_fill, PatternFill, line_pattern, LinePattern, LINE_PATTERNS
from .features import (port_cutout, port_size, window, tube_window, rounded_cutout, vent_slots, bore, recess, label, ring_slot,
                       arc_scale, pull_handle, support_wedge, PORTS,
                       LABEL_FONT, LABEL_STYLES, PegKnob, label_2d)
from .storage import (profile_tray, DrawerFit, FIT_SIDES, cell_tray, Nesting, vase_body)
from .threads import Thread, ThreadClick, thread_depth, THREAD_ANGLES, THREAD_ENDS, THREAD_PROFILES, BORE_MODES
from .bayonet import Bayonet
from .seals import ORing, ORingGland, FlatGasket, foam_force, oring, pick_ring, stretch_thinning, AS568, ISO3601_G, GLAND_KINDS, PRESSURES
from .cords import CORDS, cord_d, bundle_d, cord_hole_d, cord_hole, cord_tunnel, bail, cord_interface
from .knurl import knurl, knurl_aligned, knurl_offsets, knurl_lead, KNURL_KINDS
from .devices import (AIRTAGS, airtag, FLIPPER_ZERO, FLIPPER_WIFI_DEVBOARD, RASPBERRY_PI_4B, DEVICES, device,
                      airtag_profile, airtag_pocket, CELLS, cell)
from .hose import LocLine, LOCLINE, twisted_vanes
from .bowden import TubeSocket, COLLETS, filament_channel, merge_paths
from .gears import Gear
from .webbing import webbing_slot, webbing_plate, tangent_core, WEBBING, PALS
from .acoustics import pipe_frequency, pipe_length, note_frequency, nearest_note, cents, speed_of_sound
from .magnets import magnet_pocket, magnet_pocket_size, magnet_size, magnet_interface, MAGNETS
from .recipe import Recipe, Params, render, mesh_report, stl_fingerprint, facets, current_fn
from .joints import (PanelGroove, WallScrews, LipJoint, TongueGroove, SnapPeg, mate,
                     SlideKey, SplitLip, edge_band, Dovetail)
from .clips import (u_clip, RoundClip, opening_for, pole_bore, pole_interface, POLE_ENDS,
                    SnapHook, FlexTab, FlexStrip, DetentBeam, inset_slot, SpringClip, SeamClip)
from .latches import ClipLatch, KnuckleHinge, GRIPS
from .hinges import SnapPivot, TiltJoint, orient, lug_profile, hinge_pin, pin_hole, PipJoint
from .flexures import LivingHinge, FinGrip, FoldedSpring
from .interfaces import check_mate
from .slices import slice_z, arrange, cut, Slice

# `from makerlib import *`: every name above, but not the modules (their names: surface, screws, magnets, ...),
# nor render, which hide solid2's surface() and render(). Both still import by name.
__all__ = [_n for _n, _v in list(globals().items())
           if not _n.startswith("_") and _n != "render" and type(_v).__name__ != "module"]
