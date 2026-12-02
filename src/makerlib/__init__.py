"""
makerlib: reusable building blocks for parametric 3D-printed parts (Python + solid2 -> OpenSCAD).

    from makerlib import *

Modules
  fit       clearances (EPS, clearance(), hole(), slot(), pocket(), fit profiles)
  shapes    rounded_rect, rounded_box, rounded_polygon, round_corners, prism, views, flatted_circle, rounded_cuboid,
            sweep_outline, fillet_ring, round_ring, chamfer_ring, arc_slot, teardrop, teardrop_rod, fluted_circle, lathe,
            arc_points, ridged_circle, chamfered_cylinder, rounded_cylinder, stadium, ...
  screws    screw_hole, screw_slot, nut_trap, bolt_length, head_fits and the screw table
  layout    place, corners, grid, line, polar, mirror_copy, row (n items with walls between)
  patterns  hole_pattern presets (Pi B, Pi Zero, 2.5in drive, fans, Bambu H2 exhaust), standoffs
  features  port_cutout, window, tube_window, rounded_cutout, vent_slots, bore (teardrop too), recess, label,
            ring_slot, arc_scale
  magnets   magnet_pocket and the disc magnet table
  threads   Thread: a threaded rod and the hole it screws into, with lead-in chamfers (no BOSL2)
  devices   sizes of the things designs hold (AirTags)
  rails     slide_rail (C-channel under-shelf rail), rail_interface
  joints    PanelGroove, WallScrews, LipJoint, TongueGroove, SnapPeg, mate (each makes both sides of the joint)
  clips     u_clip, round_clip, clip_interface, pole_bore, pole_interface (sockets on a pole)
  hinges    SnapPivot (a tapered peg and its slotted socket, for pinless hinges and latches), orient,
            lug_profile, hinge_pin, pin_hole (pinned hinges and latches with printed pins), TiltJoint (a
            tilting bracket: a tongue in a fork, locked by a bolt in an arc slot)
  slices    slice_z, arrange, cut: print a part in layers, keep one side of a plane
  interfaces  check_mate: do two parts' interface records agree?
  recipe    Recipe: CLI flags, --schema, --stl, build.json provenance
"""
__version__ = "0.19.1"

from .fit import EPS, OVERSHOOT, clearance, hole, slot, pocket, fits, load_profile
from .shapes import (rounded_rect, rounded_box, round_corners, stadium_2d, stadium, shell, slab,
                     chamfer_corners_2d, gusset, tube, box, rounded_polygon, prism, views, flatted_circle, corner_radii, CORNERS,
                     rounded_cuboid, sweep_outline, fillet_ring, round_ring, chamfer_ring, arc_slot, fluted_circle,
                     arc_points, lathe, teardrop, teardrop_rod, ridged_circle, ridged_points, chamfered_cylinder,
                     rounded_cylinder)
from .screws import screw_hole, screw_slot, nut_trap, screw, shank_d, bolt_length, head_fits, SCREWS, BOLT_LENGTHS
from .layout import place, corners, grid, line, polar, mirror_copy, row, Row
from .patterns import hole_pattern, custom_pattern, standoffs, HolePattern, PRESETS
from .features import (port_cutout, port_size, window, tube_window, rounded_cutout, vent_slots, bore, recess, dome_cutter, label, ring_slot,
                       arc_scale, PORTS,
                       LABEL_FONT, LABEL_STYLES)
from .threads import Thread, thread_depth, THREAD_ANGLES, THREAD_ENDS
from .devices import AIRTAGS, airtag
from .magnets import magnet_pocket, magnet_pocket_size, magnet_size, magnet_interface, MAGNETS
from .recipe import Recipe, Params, render, mesh_report, stl_fingerprint
from .rails import slide_rail, rail_geometry, rail_interface
from .joints import PanelGroove, WallScrews, LipJoint, TongueGroove, SnapPeg, groove_ring, groove_width, panel_thickness, mate
from .clips import u_clip, round_clip, clip_interface, opening_for, pole_bore, pole_interface, POLE_ENDS
from .hinges import SnapPivot, TiltJoint, orient, lug_profile, hinge_pin, pin_hole
from .interfaces import check_mate
from .slices import slice_z, arrange, cut, Slice
