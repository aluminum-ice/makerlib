# Figures for docs/agents.md

[docs/agents.md](../agents.md) is published as the Ghost page "Working with AI agents in makerlib"
by [tools/ghost-guide](../../tools/ghost-guide/README.md), with the figures its `guide.toml` lists.
Every figure is drawn for this guide, in the 3ntropy.io blog's style so that the page matches the
site. None is reused from a blog post. These scripts draw them into `docs/images/`.

| File | What it does |
| --- | --- |
| `scenes.py` | Renders the designs' parts with OpenSCAD, coloured and from chosen views. It also works out the collisions shown in red, with manifold3d. |
| `make_images.py` | Lays each figure out as an HTML page from those renders, the designs' own renders, build records and real command output, and screenshots it. |
| `figures.py` | The page style and helpers (`page`, `title`, `trimmed`, `render`). |
| `inputs/l5.png`, `inputs/l15.png` | The latch at 5° and 15°, cropped by hand from `scenes.py`'s `flipper_swing5.png` and `flipper_swing15.png`. |

## Drawing them

The figures come from the designs in the openscad repository, so you need its checkout (`DESIGNS`)
with the designs built (`--all --stl`). You also need `openscad` and `xvfb-run`, makerlib's `mesh`
extra (trimesh, manifold3d), Pillow, numpy, and Playwright with its WebKit
(`pip install playwright && playwright install webkit`). Fonts come from Google Fonts, so drawing
needs the network.

```bash
export DESIGNS=path/to/openscad
# 1. fresh renders: put the src folders of the designs a scene builds on the path
PYTHONPATH=$DESIGNS/rugged_box/src:$DESIGNS/twist_container/src:$DESIGNS/flipper_cases/src \
  python docs/agents/scenes.py path/to/scenes rugged_sizes rugged_open twist flipper airpods rugged_row rugged_plate gallery
# 2. the figures, into docs/images/ (all of them, or name some)
SCENES=path/to/scenes python docs/agents/make_images.py [agents-hero agents-sizes ...]
```

Redrawing on another machine can move a few pixels of text anti-aliasing and nothing else. Commit
a redrawn figure only if its content changed.

## Where the numbers come from

They come from the openscad repository, built with makerlib 0.26.x (2026-12-13); `agents-materials`
quotes two material reports built with makerlib 0.29.0. Each figure's function in
`make_images.py` notes its source: a build record, a test, a README or a command's output. Its
docstring covers the rack, the cup drain and the refused build.
