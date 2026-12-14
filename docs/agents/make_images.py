#!/usr/bin/env python3
"""Draw the figures for docs/agents.md (the Ghost page "Working with AI agents in makerlib") into
docs/images/, in the 3ntropy.io blog's figure style (figures.py, beside this script):

    DESIGNS=<openscad checkout> SCENES=<scenes.py's output> python docs/agents/make_images.py [name ...]

See README.md beside this script for the renders it needs first.

Every number comes from the openscad repository's designs, built with makerlib 0.26.x:
- rack: raspberry_pi_5_rack (README, renders/rack.png and exploded.png): no download; the tests
  read the Pi 5 case's positions from ../raspberry_pi_5, the pair level the legacy Pi 4 case's
  STLs; SnapPeg went into makerlib 0.19.0 for it; the first cable clip bent 8.2 % (README, "How it
  works"), now 1.81 % in stl/standard.build.json; tips at 32° with four Pis (README, "Stability").
- cup drain: household's README ("Improvements over the originals": four projects and ten STLs,
  five presets; the collar prints without support; the holder 40.1 cm3 against davwilso's 74.2)
  and renders/cup_drain.png and cup_drain_section.png.
- refusal: aquarium's covers recipe, run as shown: with --tab-t 2.7 (the download's tab) it stops
  with the message below; with its defaults (a 1.5 mm tab) stl/covers.build.json's flex entry is
  the one shown.
- materials: the material reports of aquarium/stl/half_inch.materials.md and
  starlink/stl/pipe_1_25in-tilt_head.materials.md, built with makerlib 0.29.0 (MATERIALS below).
"""
import os
import pathlib
import sys

from figures import E, data_url, page, render, title, trimmed  # noqa: E402

if "DESIGNS" not in os.environ:
    sys.exit("set DESIGNS to the openscad repository's checkout (the designs' renders are read from it)")
DESIGNS = pathlib.Path(os.environ["DESIGNS"])

TILE_CSS = (".tl { position:absolute; left:0; right:0; bottom:0; min-height:86px; background:#1b2027; "
            "border-top:1px solid #2b323c; color:#ECE7DF; font-size:26px; padding:24px 30px; line-height:1.3 }"
            ".tl b { color:#3FC1C9; font-weight:600 }")
STAT_CSS = (".stats { position:absolute; display:flex; gap:22px; }"
            ".stat { background:#1b2027; border:1px solid #2b323c; border-radius:16px; padding:18px 26px 16px; }"
            ".stat .n { color:#ECE7DF; line-height:1; } .stat .l { color:#9aa3b0; font-size:22px; margin-top:8px; }")


def tile(path, left, top, width, height, label, label_h=110):
    im = trimmed(path, pad=30, transparent=False)
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;background:#f8f8f8;'
            'border-radius:22px;overflow:hidden"><img src="%s" style="position:absolute;left:24px;top:24px;'
            'width:%dpx;height:%dpx;object-fit:contain"><div class="tl">%s</div></div>'
            % (left, top, width, height, data_url(im), width - 48, height - label_h - 24, label))


def stats(items, left, top, size=54):
    s = "".join('<div class="stat"><div class="n display" style="font-size:%dpx">%s</div><div class="l">%s</div></div>'
                % (size, E(a), E(b)) for a, b in items)
    return '<div class="stats" style="left:%dpx;top:%dpx">%s</div>' % (left, top, s)


def rack():
    r = DESIGNS / "raspberry_pi_5_rack" / "renders"
    body = ('<div class="grid" style="opacity:.5"></div>%s%s%s%s'
            % (title("Design something new", "Described, not downloaded: a Pi 5 tower"),
               tile(r / "rack.png", 100, 230, 880, 1000, "<b>Assembled:</b> four Pi 5s on the PoE switch that powers them"),
               tile(r / "exploded.png", 1020, 230, 880, 1000, "<b>Exploded:</b> cradle and switch, four trays, deck"),
               stats([("0", "downloads"), ("2", "designs it reads: Pi 5 and Pi 4 cases"),
                      ("1", "new makerlib block: SnapPeg"), ("8.2 → 1.8 %", "cable clip, redesigned under 2 %"),
                      ("32°", "tilt before it tips, 4 Pis")],
                     100, 1270, 50)))
    return page(2000, 1420, body, STAT_CSS + TILE_CSS)


def cup_drain():
    r = DESIGNS / "household" / "renders"
    body = ('<div class="grid" style="opacity:.5"></div>%s%s%s%s'
            % (title("Several downloads of the same idea", "Four cup drains in, one recipe out"),
               tile(r / "cup_drain.png", 100, 230, 880, 820, "<b>As printed:</b> the collar (orange) prints on the holder, in one piece"),
               tile(r / "cup_drain_section.png", 1020, 230, 880, 820, "<b>Cut in half</b> on a jug's neck, with the cup (grey) draining back in"),
               stats([("4 → 1", "projects, ten STLs → one recipe"), ("5", "brand presets; any thread is a flag"),
                      ("0", "supports under the collar"), ("−46 %", "plastic: a hollow duct, not a solid arm")],
                     100, 1090, 50)))
    return page(2000, 1240, body, STAT_CSS + TILE_CSS)


def refusal():
    css = """
    .term { position:absolute; top:230px; width:880px; height:470px; padding:34px 36px; } .nw { white-space:nowrap; }
    .term .h { font-size:28px; margin-bottom:22px; } .term .h b { font-weight:600; }
    .term pre { font-family:"IBM Plex Mono", monospace; font-size:23px; line-height:1.5; white-space:pre-wrap;
      color:var(--fg); }
    .cmd { color:var(--soft); } .err { color:var(--red); } .ok { color:var(--green); } .k { color:var(--cyan); }
    """
    left = ('<div class="card term" style="left:100px"><div class="h" style="color:var(--red)"><b>The download\'s tab, '
            '2.7 mm:</b> refused</div><pre><span class="cmd">$ aquarium covers \\\n    --params params/covers/top_full.yaml \\\n    '
            '--tab-t 2.7</span>\n\n<span class="err">covers.py: error: the snap tabs would bend too far or their shape '
            'doesn\'t work:</span> a thinner tab, a smaller hook or a shorter gusset (<span class="nw">--gusset-h</span>), or a tougher '
            'material\'s <span class="nw">--max-strain</span> (see SnapHook)</pre></div>')
    right = ('<div class="card term" style="left:1020px"><div class="h" style="color:var(--green)"><b>The rebuilt tab, '
             '1.5 mm:</b> built, and recorded</div><pre><span class="cmd">$ aquarium covers \\\n    --params '
             'params/covers/top_full.yaml</span>\n\n<span class="k">stl/covers.build.json</span>, "flex":\n'
             '{ "block": "snap-hook", "what": "the tab",\n  "strain": <span class="ok">0.0187</span>, '
             '"limit": 0.02,\n  "headroom": 0.065, "use": "repeated",\n  "layers": "along" }</pre></div>')
    body = ('<div class="grid" style="opacity:.5"></div>%s%s%s'
            '<p class="cap" style="position:absolute;left:100px;top:740px;width:1800px">An aquarium inlet cover rebuilt '
            'from a download. Its 2.7 mm snap tab would bend 3.4 %% as the hook passes the inlet\'s edge, past PLA\'s 2 %% '
            'for a part flexed again and again. The fix: a 1.5 mm tab, with '
            'everything the inlet touches where it was, so the cover still fits.</p>'
            % (title("A build refused for strain", "What the agent sees: the reason, and what to change"), left, right))
    return page(2000, 900, body, css)





# ---------------------------------------------------------------- the how-to's own figures
# Drawn from fresh renders made by scenes.py (beside this script) into $SCENES, and from real
# command output; every number is quoted from a build record, a test or a run, as noted.
SCENES = pathlib.Path(os.environ.get("SCENES", "scenes"))
INPUTS = pathlib.Path(__file__).resolve().parent / "inputs"   # the two latch crops, cut by hand
TERM_CSS = """
.term { position:absolute; padding:30px 34px; } .term .h { font-size:27px; margin-bottom:18px; }
.term .h b { font-weight:600; } .nw { white-space:nowrap; }
.term pre { font-family:"IBM Plex Mono", monospace; font-size:21px; line-height:1.45; white-space:pre-wrap; color:var(--fg); }
.cmd { color:var(--soft); } .err { color:var(--red); } .ok { color:var(--green); } .k { color:var(--cyan); }
.o { color:var(--orange); }
"""


def scene(name, pad=30):
    return trimmed(SCENES / f"{name}.png", pad=pad, transparent=False)


def tile_im(im, left, top, width, height, label, label_h=110):
    return ('<div style="position:absolute;left:%dpx;top:%dpx;width:%dpx;height:%dpx;background:#f8f8f8;'
            'border-radius:22px;overflow:hidden"><img src="%s" style="position:absolute;left:24px;top:24px;'
            'width:%dpx;height:%dpx;object-fit:contain"><div class="tl">%s</div></div>'
            % (left, top, width, height, data_url(im), width - 48, height - label_h - 24, label))


def term(left, top, width, height, head, pre, colour="var(--fg)"):
    return ('<div class="card term" style="left:%dpx;top:%dpx;width:%dpx;height:%dpx"><div class="h" '
            'style="color:%s">%s</div><pre>%s</pre></div>' % (left, top, width, height, colour, head, pre))


def cap(text, top, left=100, width=1800):
    return '<p class="cap" style="position:absolute;left:%dpx;top:%dpx;width:%dpx">%s</p>' % (left, top, width, text)


def stacked_sizes():
    """The box row split at its gaps and stacked, so the three sizes read at hero-tile size (same scale)."""
    from PIL import Image
    import numpy as np
    im = scene("rugged_row", 0)
    a = np.asarray(im.convert("L")) < 240
    cols = a.any(axis=0)
    runs, start = [], None
    for x, c in enumerate(cols):
        if c and start is None:
            start = x
        if not c and start is not None:
            if x - start > 40:
                runs.append((start, x))
            start = None
    if start is not None:
        runs.append((start, len(cols)))
    parts = [im.crop((x0, 0, x1, im.height)) for x0, x1 in runs]
    parts = [trimmed_im(q) for q in parts]
    W, H = max(q.width for q in parts), sum(q.height for q in parts) + 40 * (len(parts) - 1)
    out = Image.new("RGB", (W, H), "#f8f8f8")
    y = 0
    for q in parts:
        out.paste(q, ((W - q.width) // 2, y))
        y += q.height + 40
    return out


def trimmed_im(im):
    from PIL import ImageChops, Image
    bg = Image.new("RGB", im.size, im.getpixel((1, 1)))
    return im.crop(ImageChops.difference(im, bg).getbbox())


def hero():
    tiles = [("rugged_open", "<b>Rebuild</b> a downloaded 3MF"), ("airpods_pair", "<b>Adapt</b> it to a new device"),
             ("twist_off15", "<b>Prove</b> parts mate"), ("rugged_row", "<b>Size</b> it to anything")]
    body = '<div class="grid" style="opacity:.5"></div>' + title("A how-to guide", "Working with AI agents in makerlib")
    for k, (n, lab) in enumerate(tiles):
        im = stacked_sizes() if n == "rugged_row" else scene(n)
        body += tile_im(im, 100 + k * 455, 250, 435, 560, lab, label_h=96)
    body += cap("Each is a real design and its makerlib recipe, rendered from the recipe for this guide: a rugged "
                "case rebuilt from MakerWorld's 3MF, a laser jig moved to the AirPods Pro 3, a six-start twist "
                "container screwed 15° off its stop (in red, where the threads would collide), and the case at three sizes.", 850)
    return page(2000, 1010, body, TILE_CSS + ".tl{font-size:25px;padding:20px 24px}")


def rebuild_steps():
    steps = [("1", "Open the 3MF", "It's a zip. List its objects, render each, and say what it is.",
              "11 objects, 89,398 triangles: a base, a lid, a handle, 2 latches, 6 pins. No dimensions."),
             ("2", "Measure", "<span class=mono>analyze.py</span>: size, the profile by height, outlines named "
              "(circle, rounded rectangle) at any slice.", "184 × 123 × 47 mm base; 12 mm corners; 3.85 mm pins."),
             ("3", "Name the blocks", "Each feature as a makerlib block, with the numbers the designer probably typed.",
              "Ribbed body, rim band, tongue and groove, pinned hinge, over-centre latch."),
             ("4", "Write the recipe", "Parameters with units and ranges; rules for sizes that can't work. "
              "<span class=mono>--stl</span> writes the parts and a build record.", "Sized from the inside: 170 × 85, 40 + 24 deep."),
             ("5", "Subtract", "<span class=mono>compare.py</span>: line the two up, measure what's only in each, by height. "
              "Fix the biggest band, repeat.", "Base 0.96 % different, lid 3.1 %: a bigger padlock tab, and no logo on the lid."),
             ("6", "Check it works", "Render it; test the parts against each other: lid swings, latches snap, nothing collides.",
              "Latch snaps past its pin between about 4° and 12°; free by 20°.")]
    css = (".st{position:absolute;width:580px;height:330px;padding:28px 30px}.st .n{font-family:'Saira Condensed';"
           "font-size:58px;color:var(--cyan);line-height:1;float:left;margin-right:18px}.st h3{font-size:31px;"
           "font-weight:600;margin-top:6px}.st p{font-size:22px;line-height:1.4;color:var(--fg);margin-top:16px;clear:both}"
           ".st .r{color:var(--orange);font-size:21px;margin-top:14px}")
    body = '<div class="grid" style="opacity:.5"></div>' + title("How to rebuild a 3MF", "Six steps, and what they gave for a rugged case")
    for k, (n, h, what, res) in enumerate(steps):
        body += ('<div class="card st" style="left:%dpx;top:%dpx"><div class="n">%s</div><h3>%s</h3><p>%s</p>'
                 '<p class="r">%s</p></div>' % (100 + (k % 3) * 610, 240 + (k // 3) * 360, n, h, what, res))
    body += cap("Orange: what each step gave for ITA-SmartestDesign's Parametric Rugged Box from MakerWorld. With an "
                "agent doing the measuring and typing, the six steps took 45 minutes.", 980)
    return page(2000, 1090, body, css)


def rebuild_parts():
    im = scene("rugged_plate")
    css = TILE_CSS + (".lst{position:absolute;left:1240px;top:250px;width:660px;padding:34px 36px;font-size:25px;line-height:1.5}"
                      ".lst h3{font-size:29px;font-weight:600;margin-bottom:12px}.lst li{margin-left:28px}.lst .k{color:var(--cyan)}")
    body = ('<div class="grid" style="opacity:.5"></div>%s%s<div class="card lst"><h3>In the 3MF: 11 objects</h3><ul>'
            '<li>base, lid</li><li>carrying handle</li><li>2 latches</li><li>6 pins: 2 hinge, 4 latch</li></ul>'
            '<h3 style="margin-top:28px">From the recipe: 4 STLs</h3><ul><li><span class="k">-base</span>, '
            '<span class="k">-lid</span></li><li><span class="k">-handle</span></li><li><span class="k">-hardware</span>: '
            'the latches and pins on one plate</li></ul><p style="margin-top:24px;color:var(--soft);font-size:23px">'
            'Plus <span class="k">original.build.json</span>: the parameters, library version, fits and mesh checks.</p></div>'
            % (title("Step 1: find the parts", "Every object in the 3MF becomes a named part"),
               tile_im(im, 100, 250, 1100, 700, "<b>The rebuild as it prints</b>, at the original's size")))
    return page(2000, 1050, body, css)


def rebuild_compare():
    p1 = ('<span class="cmd">$ python compare.py download/mystery.stl params/pass1.yaml</span>\n\noriginal 19955.3 mm3: '
          'only in the original 791.3,\nonly in the rebuild 2039.8 (<span class="err">14.19% different</span>)\n\n'
          '   height   only original   only rebuild\n  10.0-12.0       0.0         200.6  ##########\n'
          '  12.0-14.0       0.0         402.4  <span class="err">####################</span>\n'
          '  14.0-16.0       0.0         165.3  ########\n   ...\n  28.0-30.0     215.0         289.5  ####################')
    p2 = ('<span class="cmd">$ python compare.py download/mystery.stl params/pass2.yaml</span>\n\noriginal 19955.3 mm3: '
          'only in the original 4.0,\nonly in the rebuild 2.6 (<span class="ok">0.03% different</span>)\n\n'
          '   height   only original   only rebuild\n  10.0-12.0       0.0           0.5\n  12.0-14.0       0.0           0.4\n'
          '  14.0-16.0       0.0           0.3\n   ...\n  28.0-30.0       0.7           0.0')
    body = ('<div class="grid" style="opacity:.5"></div>%s%s%s%s'
            % (title("Step 5: subtract", "A number that converges, where \"looks right\" doesn't"),
               term(100, 230, 880, 600, '<b>Pass 1:</b> the rod\'s height read off the hole\'s box', p1, "var(--red)"),
               term(1020, 230, 880, 600, '<b>Pass 2:</b> read off the fitted circle', p2, "var(--green)"),
               cap("makerlib's own walkthrough (<span class=mono>examples/reverse</span>), run as shown. The table says "
                   "where the difference is, by height: pass 1's extra material sits between 10 and 18 mm, so "
                   "that's the feature to measure again. When what's left is a few mm³ spread evenly, it's facets: stop.", 870)))
    return page(2000, 1030, body, TERM_CSS)


def modify():
    im = scene("airpods_pair")
    diff = ('<span class="cmd">src/xtool_jig/hardware.py</span>\n<span class="ok">+ "pro_3": {"w": 62.2, "h": 47.2, "d": 21.8,\n'
            '+   "src": "std: Apple tech specs (apple.com/\n+          airpods-pro/specs) ..."},</span>\n\n'
            '<span class="cmd">params/airpods/airpods_pro_3.yaml</span>\n<span class="ok">+ case: pro_3\n+ label: "AirPods Pro 3"</span>')
    rec = ('<span class="cmd">build records, "case_top_z_mm"</span>\n             flat   long   short\n'
           'Pro 2       37.85   47.6   63.3\nPro 3       <span class="o">37.95   49.6   64.9</span>')
    body = ('<div class="grid" style="opacity:.5"></div>%s%s%s%s%s'
            % (title("Modify a rebuild", "A laser jig moved to a case it was never made for"),
               tile_im(im, 100, 240, 1000, 640, "<b>Pro 2</b> (blue, the original's) and <b>Pro 3</b> (orange), from one recipe"),
               term(1140, 240, 760, 390, "<b>All the Pro 3 needs</b>", diff),
               term(1140, 660, 760, 220, "<b>What follows from it</b>", rec),
               cap("The Pro 3 case is 1.6 mm wider and 2 mm taller, so the pocket, the collar and the three laser focus "
                   "heights (the case's top, lying flat or on either edge) all move. One table entry with its source, and a "
                   "two-line preset; the recipe works out the rest.", 910)))
    return page(2000, 1060, body, TILE_CSS + TERM_CSS)


HEADROOM = [  # (design, part, strain, limit, use) from each design's stl/*.build.json "flex"
    ("Aquarium inlet cover", "snap tab", 0.0187, 0.02, "repeated"),
    ("Pi 5 rack", "cable clips", 0.0181, 0.02, "repeated"),
    ("Flipper Wi-Fi case", "buttons", 0.0154, 0.02, "repeated"),
    ("Magnet dispenser", "spring", 0.0158, 0.02, "repeated"),
    ("MOLLE tube clip", "ring", 0.0164, 0.02, "repeated"),
    ("Pi 5 rack", "switch latch", 0.0214, 0.03, "once"),
    ("Shutter pencil case", "shutter film", 0.0123, 0.02, "repeated"),
    ("MOLLE base", "detent beam", 0.0119, 0.02, "repeated"),
    ("Pi 5 rack", "snap pegs", 0.0115, 0.02, "repeated"),
    ("Flipper Zero case", "latch", 0.0209, 0.04, "repeated"),
    ("MOLLE spring clip", "arm", 0.0096, 0.02, "repeated"),
    ("AirTag key ring", "ring", 0.0079, 0.02, "repeated"),
]


def headroom():
    rows = sorted(HEADROOM, key=lambda r: 1 - r[2] / r[3])
    x0, w, top, rh = 720, 1060, 250, 62
    css = (".row{position:absolute;left:100px;width:1800px;height:%dpx;font-size:25px}.row .nm{position:absolute;left:0;"
           "top:14px;width:600px;text-align:right}.row .nm span{color:var(--soft)}.bar{position:absolute;height:30px;top:16px;"
           "border-radius:0 4px 4px 0}.val{position:absolute;top:13px;font-size:23px;color:var(--fg)}"
           ".ax{position:absolute;top:%dpx;width:1px;background:var(--border)}.axl{position:absolute;font-size:20px;color:var(--soft)}"
           % (rh, top - 10))
    body = '<div class="grid" style="opacity:.5"></div>' + title("Find the weak spots", "Every flexing part, by how close it runs to its limit")
    for f in (0, 0.25, 0.5, 0.75, 1.0):
        x = 100 + x0 - 100 + f * w
        body += '<div class="ax" style="left:%dpx;height:%dpx"></div>' % (x, len(rows) * rh + 20)
        body += '<div class="axl" style="left:%dpx;top:%dpx">%d %%</div>' % (x - 22, top + len(rows) * rh + 18, f * 100)
    for k, (d, part, s, lim, use) in enumerate(rows):
        frac = s / lim
        col = "var(--red)" if frac > 0.85 else "var(--orange)" if frac > 0.7 else "var(--blue)"
        body += ('<div class="row" style="top:%dpx"><div class="nm">%s <span>· %s</span></div><div class="bar" style="left:%dpx;'
                 'width:%dpx;background:%s"></div><div class="val" style="left:%dpx">%.2f %% of %g %%%s</div></div>'
                 % (top + k * rh, E(d), E(part), x0 - 100, frac * w, col, x0 - 100 + frac * w + 14, s * 100, lim * 100,
                    " once" if use == "once" else ""))
    body += cap("Strain as a share of its material's limit (PLA unless noted), from the <span class=mono>flex</span> section "
                "of each design's build record. The top two run within 10 % of the limit: look there first. A living "
                "hinge that's meant to yield, and the private rebuilds, are left out.", top + len(rows) * rh + 70)
    return page(2000, top + len(rows) * rh + 220, body, css)


def mate_thread():
    css = TILE_CSS + ".tl{font-size:24px;padding:20px 24px;line-height:1.35}"
    tiles = [("twist_rest", "<b>At its stop:</b> 0 mm³ shared. Clear at all six rest angles."),
             ("twist_off15", "<b>Turned 15° off:</b> <span style='color:var(--red)'>489 mm³</span> collide. The test proves it can fail."),
             ("twist_fit0", "<b>No clearance</b> (fit 0): <span style='color:var(--red)'>2 mm³</span> collide, along every flank.")]
    body = '<div class="grid" style="opacity:.5"></div>' + title("Parts that mate: a thread", "Test the fit by intersecting the parts")
    for k, (n, lab) in enumerate(tiles):
        body += tile_im(scene(n, 10), 100 + k * 610, 240, 580, 720, lab, label_h=120)
    body += cap("A twist container cut in half: the Top (orange) screwed onto the Bottom's neck, a six-start thread on a "
                "50 mm lead with 0.8 mm of clearance. The test renders both parts and measures the volume they share "
                "(red); it passes only at the six rest angles the thread's interface lists.", 1000)
    return page(2000, 1150, body, css)


def mate_latch():
    css = TILE_CSS + ".tl{font-size:24px;padding:20px 24px;line-height:1.35}.ring{position:absolute;border:4px solid var(--red);border-radius:50%}"
    import numpy as np
    l5, l15 = trimmed(INPUTS / "l5.png", 0, False), trimmed(INPUTS / "l15.png", 0, False)
    a = np.asarray(l5).astype(int)
    ys, xs = np.nonzero((a[:, :, 0] - a[:, :, 1] > 90) & (a[:, :, 0] - a[:, :, 2] > 90))
    bw, bh = 700 - 48, 760 - 120 - 24
    k = min(bw / l5.width, bh / l5.height)
    ox, oy = 100 + 24 + (bw - l5.width * k) / 2, 240 + 24 + (bh - l5.height * k) / 2
    cx, cy = ox + xs.mean() * k, oy + ys.mean() * k
    ring = '<div class="ring" style="left:%dpx;top:%dpx;width:90px;height:90px"></div>' % (cx - 45, cy - 45)
    body = ('<div class="grid" style="opacity:.5"></div>%s%s%s%s'
            % (title("Parts that mate: a latch", "Swing it, and check it touches only where it should"),
               tile_im(l5, 100, 240, 700, 760, "<b>Swung 5°:</b> the hook's jaw rides over the base's screw, "
                       "<span style='color:var(--red)'>4.4 mm³</span>: the snap", label_h=120),
               tile_im(l15, 840, 240, 700, 760, "<b>Swung 15°:</b> 0 mm³: free", label_h=120),
               ring + '<div class="card" style="left:1580px;top:240px;width:320px;height:760px;padding:30px;font-size:23px;line-height:1.45">'
               '<b style="font-size:26px">What the tests assert</b><ul style="margin:16px 0 0 24px"><li>closed: lid, latches, '
               'screws share 0 mm³</li><li>the M3 screws grip the 2.85 mm holes (&gt; 1 mm³)</li><li>lid open 90° and 180°: '
               'clear</li><li>latch at 5°: touches the screw, nothing else</li><li>latch at 15°: touches nothing</li></ul></div>'))
    body += cap("The Flipper Zero case's latch, cut through its middle. The same intersection test, at angles: it pins "
                "down where the snap happens, so a latch hung the wrong way or a hook drawn too short fails a test "
                "instead of a print.", 1040)
    return page(2000, 1180, body, css)


def sizes():
    im = scene("rugged_row", 20)
    refuse = ('<span class="cmd">$ rugged-box --width 120 --length 60 \\\n    --base-depth 8 --lid-depth 8</span>\n\n'
              '<span class="err">box.py: error: each half must be at least 16 mm tall outside (14 mm deep inside): '
              'the rim band and the latch lugs need the room</span>')
    helps = ('<span class="cmd">$ rugged-box --help</span>\n  --width MM       inside, along the hinge and latch\n'
             '                   sides (default 170.0 mm, <span class="k">20..600</span>)\n'
             '  --base-depth MM  inside depth of the base\n                   (default 40.0 mm, <span class="k">5..400</span>)\n'
             '  --stations N     hinge-and-latch stations (0: 1 under\n                   136 mm wide outside, 2 to 340, then 3)')
    body = ('<div class="grid" style="opacity:.5"></div>%s%s%s%s%s'
            % (title("Make sizes parametric", "Size it from what goes inside; let the rest follow"),
               tile_im(im, 100, 240, 1800, 520, "<b>One recipe, three presets</b>, to scale: 100 × 60, 170 × 85 (the original) "
                       "and 220 × 120 mm inside. Hinges and latches go from one to two by width."),
               term(100, 800, 880, 330, "<b>Every parameter</b>: a unit, a default, a range", helps),
               term(1020, 800, 880, 330, "<b>A size that can't work</b> is refused, with why", refuse, "var(--red)"),
               ""))
    return page(2000, 1200, body, TILE_CSS + TERM_CSS)


def record():
    js = ('{ <span class="k">"library"</span>: "makerlib 0.26.1",              <span class="o">← which code built it</span>\n'
          '  <span class="k">"recipe_sha256"</span>: "742b5f28…",\n'
          '  <span class="k">"params_file"</span>: "params/original.yaml",\n'
          '  <span class="k">"changed"</span>: {"handle": true},                <span class="o">← what differs from the defaults</span>\n'
          '  <span class="k">"clearances"</span>: {"snug": 0.2, "slide": 0.25, …},   <span class="o">← the fits it used</span>\n'
          '  <span class="k">"interfaces"</span>: [{"id": "rugged-box",\n'
          '      "inside_mm": {"width": 170.0, "length": 85.0, …},\n'
          '      "pins": {"d_mm": 3.85, "hinge": [2, 37.6], "latch": [4, 23.0],\n'
          '               "screw_instead": {"size": "M4", "hinge_mm": 45, …}}}],\n'
          '                                                  <span class="o">← what it connects to</span>\n'
          '  <span class="k">"flex"</span>: [],                                    <span class="err">← no strain checked: ask why</span>\n'
          '  <span class="k">"outputs"</span>: [{"part": "base", "bbox_mm": [184.0, 123.0, 47.0],\n'
          '      "volume_mm3": 110069.74, "watertight": true, "bodies": 1,\n'
          '      "stl_geometry_sha256": "ed972f94…"}, …] }    <span class="o">← mesh checks, and a fingerprint</span>')
    body = ('<div class="grid" style="opacity:.5"></div>%s%s%s'
            % (title("Supervise with evidence", "What to read in a build record before you trust a report"),
               term(100, 230, 1800, 640, '<b>stl/original.build.json</b>, the rugged box (shortened)', js),
               cap("Every STL is written with one. Ask the agent for it, not for a summary: the version and parameters say "
                   "what was built, the fits and strains say what was assumed, and the fingerprint says whether a later "
                   "change moved the geometry. Read what's missing too: this box's latches flex, and nothing checks them.", 900)))
    return page(2000, 1060, body, TERM_CSS)


def loop():
    css = (".bx{position:absolute;padding:22px 24px;font-size:23px;line-height:1.35}.bx b{display:block;font-size:28px;"
           "margin-bottom:8px}.ar{position:absolute;font-size:44px;color:var(--soft)}.g{position:absolute;left:100px;"
           "top:640px;width:1800px;padding:28px 32px}.g h3{font-size:28px;font-weight:600;margin-bottom:14px}"
           ".g .it{display:inline-block;width:345px;vertical-align:top;font-size:22px;line-height:1.4;margin-right:12px}"
           ".g .it b{color:var(--cyan)}")
    boxes = [("You brief", "the part's purpose, the files, what's ruled out, what done looks like"),
             ("The agent works", "in its own folder, measuring and building"),
             ("It hands back", "numbers, renders, tests, the build record"),
             ("Review reruns it", "tests, comparisons, a look at every render"),
             ("You decide", "look, licence, scope; then commit and publish")]
    body = '<div class="grid" style="opacity:.5"></div>' + title("Supervise an agent", "One loop, and checks that don't trust the report")
    for k, (h, t) in enumerate(boxes):
        col = "var(--cyan)" if k in (0, 4) else "var(--fg)"
        body += ('<div class="card bx" style="left:%dpx;top:250px;width:310px;height:300px"><b style="color:%s">%s</b>%s</div>'
                 % (100 + k * 372, col, h, t))
        if k < 4:
            body += '<div class="ar" style="left:%dpx;top:370px">→</div>' % (100 + k * 372 + 320)
    gates = [("A repository check", "flagged an agent's file in another project's folder"),
             ("A second measurement", "corrected an analysis that said a board didn't fit"),
             ("A control run", "exposed a checker that compared nothing and called all 75 parts different"),
             ("A permission rule and CI", "stopped a commit nobody asked for; caught two stale branches")]
    body += '<div class="card g"><h3>What caught the mistakes, rebuilding 22 designs</h3>' + "".join(
        '<div class="it"><b>%s</b><br>%s</div>' % g for g in gates) + "</div>"
    body += cap("None of these depended on the agent's work being right. That's the point: each checks the result, not the report.", 900)
    return page(2000, 1000, body, css)


def parallel():
    css = (".ph{position:absolute;top:250px;width:400px;height:520px;padding:26px 28px;font-size:23px;line-height:1.4}"
           ".ph .n{font-family:'Saira Condensed';font-size:64px;color:var(--cyan);line-height:1}.ph h3{font-size:29px;"
           "font-weight:600;margin:6px 0 12px}.ph .r{color:var(--orange);margin-top:14px}.ar{position:absolute;top:470px;"
           "font-size:44px;color:var(--soft)}")
    ph = [("5 + 1", "Analyse", "One agent per family of designs. Each reports: measurements with their evidence, the "
           "designer's intent, what makerlib lacks.", "Read-only: no agent changed the repository."),
          ("4", "Grow the library", "Each agent in its own git worktree, owning its own modules. Shared files "
           "integrated by one party.", "One release; 75 earlier STLs rebuilt and matched."),
          ("7 + 1", "Rebuild", "One agent per project, all from one written brief: layout, tests, credits, "
           "comparison by subtraction.", "Most parts within 1 % of their originals."),
          ("3", "Close the gaps", "The rebuilds reported about 25 places the library fell short. They became the "
           "next release.", "Reports flow back up, not just results.")]
    body = '<div class="grid" style="opacity:.5"></div>' + title("Rebuild many designs in parallel", "22 downloads, four phases, up to eight agents at once")
    for k, (n, h, t, r) in enumerate(ph):
        body += ('<div class="card ph" style="left:%dpx"><div class="n">%s</div><h3>%s</h3>%s<div class="r">%s</div></div>'
                 % (100 + k * 470, n, h, t, r))
        if k < 3:
            body += '<div class="ar" style="left:%dpx">→</div>' % (100 + k * 470 + 412)
    body += cap("Big numbers: agents in each phase. Analysing every design before rebuilding any showed what they share "
                "(four boxes with one sliding shutter, three MOLLE parts with one strap slot), so the library gained "
                "each piece once.", 810)
    return page(2000, 960, body, css)


GALLERY = [("bottom", "Twist container"), ("door_stop", "Door stop"), ("flipper_case-base", "Flipper Zero case"),
           ("hive_drawer", "Hive drawer"), ("roll_top-base", "Roll-top box"), ("scifi_double", "SciFi crate"),
           ("spring_clip", "MOLLE spring clip"), ("tea_box-case_left", "Shutter tea box"), ("top_full", "Fluval inlet cover"),
           ("translator", "MOLLE translator"), ("varia_rtl510", "Garmin Varia mount"), ("wifi_case-body", "Wi-Fi board case")]


def gallery():
    body = '<div class="grid" style="opacity:.5"></div>' + title("One agent per project", "Twelve of the rebuilds, each now a recipe with tests")
    for k, (f, lab) in enumerate(GALLERY):
        body += tile_im(scene("gal_" + f, 20), 100 + (k % 4) * 455, 240 + (k // 4) * 380, 435, 360, E(lab), label_h=70)
    body += cap("Rendered from each project's STLs. Each was compared with its original part by part; the Flipper case's "
                "base differs by 0.094 %.", 1400)
    return page(2000, 1520, body, TILE_CSS + ".tl{font-size:24px;padding:16px 22px;min-height:60px}")


# Quoted from the material reports beside the STLs (makerlib 0.29.0): aquarium/stl/half_inch.materials.md
# (the nozzle, r.service(environment="aquarium")) and starlink/stl/pipe_1_25in-tilt_head.materials.md
# (the mount, "outdoors"); the renders are the projects' renders/nozzles.png and renders/starlink_mount.png.
MATERIALS = [
    ("aquarium/renders/nozzles.png", "Loc-Line return nozzle", "in the tank's return flow, under water",
     "aquarium", "Max 30 °C · wet · no sun",
     [("PLA", "✓", ""), ("PETG", "✓", ""), ("ABS", "✓", ""), ("ASA", "✓", ""), ("Nylon", "✗", "water"),
      ("PC", "✓", "")],
     "Passes every flexing feature as designed and the environment: PLA, PETG, ABS/ASA, PC.", "var(--green)"),
    ("starlink/renders/starlink_mount.png", "Starlink Mini mount", "on a pole outside, in sun and frost",
     "outdoors", "Max 81 °C · min −20 °C · wet · sun",
     [("PLA", "✗", "heat, UV"), ("PETG", "✗", "heat, UV"), ("ABS", "✗", "near softening, cold, UV"),
      ("ASA", "~", "cold"), ("Nylon", "✗", "near softening, cold, water"), ("PC", "~", "cold")],
     "Nothing passes without a caution. Least bad: ASA (cold), PC (cold).", "var(--orange)"),
]


def materials():
    css = (".mc .rd{position:absolute;left:24px;right:24px;top:24px;height:300px;background:#f8f8f8;border-radius:16px}"
           ".mc .rd img{position:absolute;left:20px;top:20px;width:calc(100% - 40px);height:260px;object-fit:contain}"
           ".mc .nm{position:absolute;left:36px;top:346px;font-size:30px;font-weight:600}"
           ".mc .nm span{color:var(--soft);font-weight:400;font-size:24px}"
           ".mc .code{position:absolute;left:36px;top:398px;font-family:'IBM Plex Mono',monospace;font-size:22px;color:var(--cyan)}"
           ".mc .env{position:absolute;left:36px;top:436px;font-size:22px;color:var(--soft)}"
           ".mc .r{position:absolute;left:36px;right:36px;height:46px;font-size:25px;border-top:1px solid var(--border)}"
           ".mc .r .p{position:absolute;left:0;top:9px}.mc .r .m{position:absolute;left:150px;top:4px;font-size:30px;font-weight:600}"
           ".mc .r .f{position:absolute;left:210px;top:9px;color:var(--soft)}"
           ".mc .rec{position:absolute;left:36px;right:36px;font-size:24px;line-height:1.35}")
    body = '<div class="grid" style="opacity:.5"></div>' + title("Choose the plastic", "Where a part is used decides what it's printed in")
    marks = {"✓": "var(--green)", "~": "var(--orange)", "✗": "var(--red)"}
    for k, (render_, name, where, env, env_line, rows, rec, rec_col) in enumerate(MATERIALS):
        im = trimmed(DESIGNS / render_, pad=20, transparent=False)
        h = '<div class="card mc" style="left:%dpx;top:230px;width:880px;height:870px">' % (100 + k * 920)
        h += '<div class="rd"><img src="%s"></div>' % data_url(im)
        h += '<div class="nm">%s <span>· %s</span></div>' % (E(name), E(where))
        h += '<div class="code">r.service(environment="%s")</div><div class="env">%s</div>' % (env, E(env_line))
        for j, (plastic, mark, flags) in enumerate(rows):
            h += ('<div class="r" style="top:%dpx"><div class="p">%s</div><div class="m" style="color:%s">%s</div>'
                  '<div class="f">%s</div></div>' % (484 + j * 46, plastic, marks[mark] + (";font-size:44px;top:-6px" if mark == "~" else ""),
                                                      mark, E(flags)))
        h += '<div class="rec" style="top:%dpx;color:%s">%s</div></div>' % (484 + len(rows) * 46 + 24, rec_col, E(rec))
        body += h
    body += cap("Each STL's material report, from its build record (makerlib 0.29.0). Under water, only nylon is flagged: "
                "it takes up water. Outdoors every plastic is flagged; ASA and PC have only a caution (they lose toughness "
                "below 0 °C), so they are the least bad. ✓ recommended, ~ least bad, ✗ flagged. TPU is left out.", 1130)
    return page(2000, 1270, body, css)


FIGURES = {"agents-hero": hero, "agents-rebuild-steps": rebuild_steps, "agents-rebuild-parts": rebuild_parts,
           "agents-rebuild-compare": rebuild_compare, "agents-modify": modify, "agents-headroom": headroom,
           "agents-refusal": refusal, "agents-cup-drain": cup_drain, "agents-mate-thread": mate_thread,
           "agents-mate-latch": mate_latch, "agents-sizes": sizes, "agents-pi5-rack": rack, "agents-record": record,
           "agents-loop": loop, "agents-parallel": parallel, "agents-gallery": gallery, "agents-materials": materials}

if __name__ == "__main__":
    render(FIGURES, only=sys.argv[1:] or None)
