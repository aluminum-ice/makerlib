"""Draw figures as HTML pages, screenshotted by Playwright's WebKit (the style of the 3ntropy.io
blog, so the Ghost page matches the site).

make_images.py builds each figure as a page (``page()``, with ``title()`` for the usual kicker and
headline) and hands them to ``render()``, which writes docs/images/<name>.png:

    FIGURES = {"agents-hero": lambda: page(2400, 1260, title("kicker", "Headline")), ...}
    render(FIGURES)

Fonts come from Google Fonts, so drawing needs network. The figures are 2000 px wide (the hero
2400 x 1260, Ghost's and LinkedIn's preview shape) so they stay sharp on a retina screen.
"""
import base64
import html
import io
import pathlib

from PIL import Image, ImageChops

OUT = pathlib.Path(__file__).resolve().parents[1] / "images"

E = html.escape
FONTS = ('<link href="https://fonts.googleapis.com/css2?family=Saira+Condensed:wght@600;700'
         '&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@500;600'
         '&display=block" rel="stylesheet">')
BASE_CSS = """
:root { --bg:#13161b; --surface:#1b2027; --border:#2b323c; --fg:#ECE7DF; --soft:#9aa3b0;
        --blue:#5B9BD5; --orange:#E8833A; --cyan:#3FC1C9; --green:#7BC67E; --red:#E26D5A; }
* { box-sizing:border-box; margin:0; padding:0; }
html, body { background:var(--bg); overflow:hidden; }
body { font-family:"IBM Plex Sans", sans-serif; color:var(--fg); position:relative; }
.grid { position:absolute; inset:0;
  background-image:radial-gradient(rgba(154,163,176,.13) 1.6px, transparent 1.7px); background-size:40px 40px; }
h1, .display { font-family:"Saira Condensed", sans-serif; font-weight:700; letter-spacing:.01em; }
.mono { font-family:"IBM Plex Mono", monospace; }
.kicker { font-family:"IBM Plex Mono", monospace; color:var(--cyan); letter-spacing:.14em;
  text-transform:uppercase; font-weight:600; }
.title { position:absolute; left:100px; top:60px; right:100px; }
.title .kicker { font-size:24px; } .title h1 { font-size:68px; margin-top:12px; line-height:1.02; }
.card { position:absolute; background:var(--surface); border:1px solid var(--border); border-radius:22px; }
.cap { font-size:26px; line-height:1.4; color:var(--soft); }
img.render { position:absolute; object-fit:contain; }
"""


def page(width, height, body, css="", fonts=FONTS, base_css=BASE_CSS):
    """A figure: a page exactly ``width`` x ``height`` px."""
    return ("<!doctype html><html><head><meta charset='utf-8'>%s<style>%s"
            "html,body{width:%dpx;height:%dpx}%s</style></head><body>%s</body></html>"
            % (fonts, base_css, width, height, css, body))


def title(kicker, text):
    return '<div class="title"><div class="kicker">%s</div><h1>%s</h1></div>' % (E(kicker), E(text))


def data_url(im):
    """A PIL image (or a path) as a PNG data: URL, to put in a figure."""
    if not isinstance(im, Image.Image):
        im = Image.open(im)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def trimmed(path, pad=12, transparent=True):
    """A render or screenshot cropped to what's on it (its corner pixel is the background), the
    background made transparent."""
    im = Image.open(path).convert("RGB")
    bgc = im.getpixel((2, 2))
    box = ImageChops.difference(im, Image.new("RGB", im.size, bgc)).getbbox()
    if box:
        im = im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad),
                      min(im.height, box[3] + pad)))
    if not transparent:
        return im
    im = im.convert("RGBA")
    im.putdata([(r, g, b, 0 if max(abs(r - bgc[0]), abs(g - bgc[1]), abs(b - bgc[2])) <= 3 else 255)
                for r, g, b, _ in im.getdata()])
    return im


def render(figures, only=None):
    """Screenshot each figure (name -> function returning its page) to docs/images/<name>.png;
    ``only`` limits it to some names."""
    from playwright.sync_api import sync_playwright
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        for name, fn in figures.items():
            if only and name not in only:
                continue
            doc = fn()
            w = int(doc.split("html,body{width:")[1].split("px")[0])
            h = int(doc.split(";height:")[1].split("px")[0])
            pg = browser.new_page(viewport={"width": w, "height": h})
            pg.set_content(doc, wait_until="networkidle")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(OUT / (name + ".png")))
            pg.close()
            print("wrote docs/images/%s.png (%dx%d)" % (name, w, h))
        browser.close()
