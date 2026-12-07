import re

from pub2pdf import convert, sample
from pub2pdf.convert import fix_svg, fix_text_layout, make_printable, output_path, read_text_boxes


def test_read_text_boxes():
    boxes = read_text_boxes(sample.RAW)
    assert len(boxes) == 3
    head = boxes[0]
    assert (head.x, head.y, head.w, head.h) == (0.5, 0.5, 7.2639, 1.0)
    assert head.valign == "middle"
    assert head.paras[0].align == "center" and head.paras[0].sizes == [24.0]
    assert [p.align for p in boxes[1].paras] == ["left", "right"]


def test_font_sizes_converted_from_inches():
    doc = fix_svg(sample.XHTML)
    sizes = sorted(set(re.findall(r'font-size="([^"]+)"', doc)))
    assert sizes == ["12", "18", "24"]
    # already in points (librevenge 0.0.7): left alone
    assert 'font-size="13"' in fix_svg('<svg:tspan font-size="13.0000">x</svg:tspan>')


def test_picture_fills_stretched_and_metafiles_replaced():
    doc = fix_svg(sample.XHTML)
    assert 'patternUnits="userSpaceOnUse"' not in doc
    assert 'width="1" height="1" preserveAspectRatio="none"' in doc
    assert "image/emf" not in doc and "data:image/png;base64," in doc


def test_transparent_fallback_is_transparent():
    import base64
    import io

    from PIL import Image
    im = Image.open(io.BytesIO(base64.b64decode(convert.TRANSPARENT_PNG)))
    assert im.convert("RGBA").getpixel((0, 0))[3] == 0


def test_text_layout():
    doc = fix_text_layout(fix_svg(sample.XHTML), read_text_boxes(sample.RAW))
    texts = re.findall(r"<svg:text>.*?</svg:text>", doc, re.S)
    assert len(texts) == 3
    # heading: centred horizontally in its box, vertically centred
    x, y = (float(v) for v in re.search(r'x="([\d.]+)" y="([\d.]+)" text-anchor="middle"', texts[0]).groups())
    assert abs(x - (0.5 + 0.04 + (7.2639 - 0.08) / 2) * 72) < 0.01
    assert 36 < y < 108  # inside the box (0.5in..1.5in), not on its bottom edge
    # two paragraphs: two lines, left then right aligned, second below the first
    lines = re.findall(r'x="([\d.]+)" y="([\d.]+)" text-anchor="(\w+)"', texts[1])
    assert [a for _, _, a in lines] == ["start", "end"]
    assert float(lines[1][1]) > float(lines[0][1])


def test_text_layout_skipped_when_counts_differ():
    doc = fix_svg(sample.XHTML)
    assert fix_text_layout(doc, read_text_boxes(sample.RAW)[:1]) == doc


def test_make_printable():
    doc = make_printable(sample.XHTML)
    assert "@page{size:8.2677in 11.6929in;margin:0}" in doc
    assert doc.count("<head>") == 1


def test_output_path(tmp_path):
    src = tmp_path / "a" / "News letter.pub"
    assert output_path(src, None) == tmp_path / "a" / "News letter.pdf"
    assert output_path(src, tmp_path / "out") == tmp_path / "out" / "News letter.pdf"
