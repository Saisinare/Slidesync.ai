"""Slide images.

Uses aspose.slides when it is installed (local development). On the free server it is not
installed (heavy, and its free edition adds a watermark), so a clean preview card is drawn
from the slide's own title and text with Pillow instead.
"""
import os
import textwrap

from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
BG, INK, MUTED, ACCENT = (250, 250, 249), (20, 20, 20), (95, 95, 95), (255, 91, 31)   # brand orange
FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts"]


def _font(names, size):
    for d in FONT_DIRS:
        for n in names:
            p = os.path.join(d, n)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _title_and_body(slide):
    title, body = "", []
    if slide.shapes.title is not None and slide.shapes.title.has_text_frame:
        title = slide.shapes.title.text_frame.text.strip()
    for shape in slide.shapes:
        if shape == slide.shapes.title or not getattr(shape, "has_text_frame", False):
            continue
        for p in shape.text_frame.paragraphs:
            t = "".join(r.text for r in p.runs).strip()
            if t:
                body.append(("    " * p.level) + t)
    if not title and body:
        title, body = body[0], body[1:]
    return title, body


def draw_card(slide, number, path):
    title, body = _title_and_body(slide)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f_title = _font(["DejaVuSans-Bold.ttf", "segoeuib.ttf", "arialbd.ttf"], 52)
    f_body = _font(["DejaVuSans.ttf", "segoeui.ttf", "arial.ttf"], 30)
    f_small = _font(["DejaVuSans.ttf", "segoeui.ttf", "arial.ttf"], 22)
    d.rectangle([0, 0, 14, H], fill=ACCENT)
    d.text((80, 60), f"Slide {number}", font=f_small, fill=MUTED)
    y = 100
    for line in textwrap.wrap(title or "Untitled slide", 38)[:3]:
        d.text((80, y), line, font=f_title, fill=INK)
        y += 66
    y += 24
    for item in body:
        indent = (len(item) - len(item.lstrip(" "))) // 4
        for i, line in enumerate(textwrap.wrap(item.strip(), 64 - indent * 4)):
            if y > H - 70:
                d.text((80, y), "…", font=f_body, fill=MUTED)
                img.save(path, optimize=True)
                return
            x = 80 + indent * 40
            if i == 0:
                d.ellipse([x, y + 14, x + 10, y + 24], fill=ACCENT)
            d.text((x + 28, y), line, font=f_body, fill=INK)
            y += 42
        y += 8
    img.save(path, optimize=True)


def render_all(pptx_path, prs, out_dir):
    """Write slide_N.png for every slide; returns the set of slide numbers that have an image."""
    done = set()
    try:
        if os.getenv("USE_ASPOSE", "0") != "1":   # opt-in: the free edition stamps a watermark
            raise ImportError("aspose disabled")
        import aspose.slides as slides  # optional
        with slides.Presentation(os.path.abspath(pptx_path)) as presentation:
            for idx, s in enumerate(presentation.slides):
                s.get_image(1.0, 1.0).save(os.path.join(out_dir, f"slide_{idx + 1}.png"))
                done.add(idx + 1)
    except Exception:
        pass
    for idx, s in enumerate(prs.slides):
        n = idx + 1
        if n not in done:
            try:
                draw_card(s, n, os.path.join(out_dir, f"slide_{n}.png"))
                done.add(n)
            except Exception as e:  # noqa: BLE001
                print(f"Could not draw slide {n}: {e}")
    return done
