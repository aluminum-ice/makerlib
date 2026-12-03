"""
makerlib: reusable building blocks for parametric 3D-printed parts (Python + solid2 -> OpenSCAD).

    from makerlib import *

Modules
  fit       clearances (EPS, clearance(), hole(), slot(), pocket(), fit profiles), strain limits by material
            (strain_limit, materials: once / repeated, along / across the layers)
  flex      beam strain formulas (cantilever, tapered_cantilever, cantilever_sections, gusset_cantilever,
            fixed_beam, c_ring, film_bend, deflection_for) and the strain check every flexing block uses
  shapes    rounded_rect, rounded_box, rounded_polygon, round_corners, prism, views, flatted_circle, rounded_cuboid,
            sweep_outline, fillet_ring, round_ring, chamfer_ring, arc_slot, teardrop, teardrop_rod, fluted_circle, lathe,
            arc_points, ridged_circle, chamfered_cylinder, rounded_cylinder, stadium, profiled_extrude,
            profiled_cutter, hole_fillet, ...
  paths     TrackPath (lines and arcs by arc length, angles, offsets), outline_path, sweep_path (part of a path,
            seamless; a points profile makes one polyhedron), stroke_2d (round-capped stroke)
  tambour   Tambour: a slatted shutter and its channel, bend and strain checks, lead slat, grip/knob handles,
            hard stop
  screws    screw_hole, screw_slot, nut_trap, bolt_length, head_fits and the screw table
  layout    place, corners, grid, line, polar, mirror_copy, row (n items with walls between)
  patterns  hole_pattern presets (Pi B, Pi Zero, 2.5in drive, fans, Bambu H2 exhaust), standoffs, perforation
            (hex/round/slot hole fields with count and open area, keepout_mode)
  features  port_cutout, window, tube_window, rounded_cutout, vent_slots, bore (teardrop too), recess, label,
            ring_slot, arc_scale, pull_handle, support_wedge
  storage   profile_tray (bins and drawers from their end view), DrawerFit (a drawer and its cavity), hex_profile
  magnets   magnet_pocket and the disc magnet table
  threads   Thread: threaded rod and hole, single or multi-start, trapezoid/round/sine/polygon profiles,
            rest_angles (no BOSL2)
  knurl     knurl (exact diamond/helical/straight V-groove polyhedron), knurl_aligned, knurl_offsets
  devices   sizes of the things designs hold (AirTags, Flipper Zero, its Wi-Fi devboard)
  hose      LocLine (Loc-Line hose socket), twisted_vanes (flow straighteners and swirl fins)
  webbing   webbing_slot (open J or closed strap slot), webbing_plate (MOLLE bases, translators), WEBBING, PALS
  acoustics pipe_frequency, pipe_length (whistles, flutes, chimes), note_frequency, nearest_note, cents
  rails     slide_rail (C-channel under-shelf rail), rail_interface
  joints    PanelGroove, WallScrews, LipJoint (optional snap bead, rounded or placed, vertical gap, swapped lip,
            stretches split by masks()), TongueGroove, SnapPeg,
            mate (each makes both sides of the joint)
  clips     u_clip (round or square), round_clip (gap direction, lead-in lip, eccentric outside, fillets), round_clip_2d,
            clip_interface, pole_bore, pole_interface, SnapHook, FlexTab, FlexStrip, DetentBeam, inset_slot,
            SpringClip (snap tabs, flexure buttons, belt clips; each checks its bending strain)
  latches   ClipLatch (an over-centre clip latch, a C clip or open hook, its lugs and pins), KnuckleHinge (knuckles
            on a pin or screw)
  hinges    SnapPivot (a tapered peg and its slotted socket, for pinless hinges and latches), orient,
            lug_profile, hinge_pin, pin_hole (pinned hinges and latches with printed pins), TiltJoint (a
            tilting bracket: a tongue in a fork, locked by a bolt in an arc slot)
  slices    slice_z, arrange, cut: print a part in layers, keep one side of a plane
  interfaces  check_mate: do two parts' interface records agree?
  recipe    Recipe: CLI flags, --schema, --stl, build.json provenance
"""
__version__ = "0.21.0"

from .fit import (EPS, OVERSHOOT, clearance, hole, slot, pocket, fits, load_profile, strain_limit, materials, material_name,
                  USES, LAYERS)
from . import flex
from .flex import (cantilever, deflection_for, tapered_cantilever, taper_factor, cantilever_sections, gusset_cantilever,
                   fixed_beam, c_ring, film_bend)
from .shapes import (rounded_rect, rounded_box, round_corners, stadium_2d, stadium, shell, slab,
                     chamfer_corners_2d, gusset, tube, box, rounded_polygon, prism, views, flatted_circle, corner_radii, CORNERS,
                     rounded_cuboid, sweep_outline, fillet_ring, round_ring, chamfer_ring, arc_slot, fluted_circle,
                     arc_points, lathe, teardrop, teardrop_rod, ridged_circle, ridged_points, chamfered_cylinder,
                     rounded_cylinder, profiled_extrude, profiled_cutter, hole_fillet)
from .paths import TrackPath, outline_path, sweep_path, stroke_2d
from .tambour import Tambour
from .screws import screw_hole, screw_slot, nut_trap, screw, shank_d, bolt_length, head_fits, SCREWS, BOLT_LENGTHS
from .layout import place, corners, grid, line, polar, mirror_copy, row, Row
from .patterns import (hole_pattern, custom_pattern, standoffs, HolePattern, PRESETS, perforation, Perforation, HOLE_KINDS,
                       KEEPOUT_MODES)
from .features import (port_cutout, port_size, window, tube_window, rounded_cutout, vent_slots, bore, recess, dome_cutter, label, ring_slot,
                       arc_scale, pull_handle, support_wedge, PORTS,
                       LABEL_FONT, LABEL_STYLES)
from .storage import profile_tray, DrawerFit, hex_profile, FIT_SIDES
from .threads import Thread, thread_depth, THREAD_ANGLES, THREAD_ENDS, THREAD_PROFILES
from .knurl import knurl, knurl_aligned, knurl_offsets, knurl_lead, KNURL_KINDS
from .devices import AIRTAGS, airtag, FLIPPER_ZERO, FLIPPER_WIFI_DEVBOARD, DEVICES, device
from .hose import LocLine, LOCLINE, twisted_vanes
from .webbing import webbing_slot, webbing_plate, tangent_core, WEBBING, PALS
from .acoustics import pipe_frequency, pipe_length, note_frequency, nearest_note, cents, speed_of_sound
from .magnets import magnet_pocket, magnet_pocket_size, magnet_size, magnet_interface, MAGNETS
from .recipe import Recipe, Params, render, mesh_report, stl_fingerprint
from .rails import slide_rail, rail_geometry, rail_interface
from .joints import PanelGroove, WallScrews, LipJoint, TongueGroove, SnapPeg, groove_ring, groove_width, panel_thickness, mate
from .clips import (u_clip, round_clip, round_clip_2d, clip_interface, opening_for, pole_bore, pole_interface, POLE_ENDS,
                    SnapHook, snap_hook, FlexTab, flex_tab, FlexStrip, DetentBeam, inset_slot, SpringClip, spring_clip,
                    bend_strain, fixed_fixed_strain)
from .latches import ClipLatch, KnuckleHinge, GRIPS
from .hinges import SnapPivot, TiltJoint, orient, lug_profile, hinge_pin, pin_hole
from .interfaces import check_mate
from .slices import slice_z, arrange, cut, Slice
