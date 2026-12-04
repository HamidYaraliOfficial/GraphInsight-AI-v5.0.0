"""PDF handling: page rendering, embedded image extraction and vector path extraction
(PyMuPDF). Vector paths keep original drawing coordinates, which gives exact data for
vector-drawn charts after calibration."""
from __future__ import annotations

import re

import numpy as np

from config.logging_config import get_logger

log = get_logger("pdf")


def _fitz():
    try:
        import fitz  # type: ignore  # PyMuPDF
        return fitz
    except Exception as e:  # noqa: BLE001
        from core.image_loader import LoadError
        raise LoadError("PDF support needs PyMuPDF: pip install pymupdf") from e


def pdf_page_count(data: bytes) -> int:
    fitz = _fitz()
    with fitz.open(stream=data, filetype="pdf") as doc:
        return doc.page_count


def render_pdf(data: bytes, name: str, pages=None, zoom: float = 3.0):
    from core.image_loader import LoadedImage
    fitz = _fitz()
    out = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        idx = pages if pages is not None else range(min(doc.page_count, 50))
        for i in idx:
            page = doc[i]
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].copy()
            li = LoadedImage(name=f"{name}#page{i + 1}", fmt="pdf", rgb=rgb, dpi=(72 * zoom, 72 * zoom), page=i + 1)
            li.vector_paths = extract_vector_paths(page, zoom)
            li.meta["has_text_layer"] = bool(page.get_text("text").strip())
            li.meta["embedded_images"] = len(page.get_images(full=True))
            out.append(li)
    return out


def extract_embedded_images(data: bytes):
    """Return raw embedded raster images (bytes, ext, page)."""
    fitz = _fitz()
    res = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for pno in range(doc.page_count):
            for img in doc[pno].get_images(full=True):
                info = doc.extract_image(img[0])
                res.append({"page": pno + 1, "ext": info.get("ext", "png"), "bytes": info["image"],
                            "width": info.get("width"), "height": info.get("height")})
    return res


def _hex(c):
    if not c:
        return None
    return "#%02x%02x%02x" % tuple(int(max(0, min(1, v)) * 255) for v in c[:3])


def extract_vector_paths(page, zoom: float = 1.0) -> list[dict]:
    """Extract stroked polylines from a PDF page in rendered-pixel coordinates."""
    paths = []
    try:
        drawings = page.get_drawings()
    except Exception as e:  # noqa: BLE001
        log.info("get_drawings failed: %s", e)
        return paths
    for d in drawings:
        color = _hex(d.get("color"))
        if color is None:
            continue
        pts = []
        for it in d.get("items", []):
            if it[0] == "l":
                for p in it[1:3]:
                    pts.append((p.x * zoom, p.y * zoom))
            elif it[0] == "c":
                p0, p1, p2, p3 = it[1:5]
                for t in np.linspace(0, 1, 8):
                    x = (1 - t) ** 3 * p0.x + 3 * (1 - t) ** 2 * t * p1.x + 3 * (1 - t) * t ** 2 * p2.x + t ** 3 * p3.x
                    y = (1 - t) ** 3 * p0.y + 3 * (1 - t) ** 2 * t * p1.y + 3 * (1 - t) * t ** 2 * p2.y + t ** 3 * p3.y
                    pts.append((x * zoom, y * zoom))
        dedup = []
        for p in pts:
            if not dedup or abs(dedup[-1][0] - p[0]) + abs(dedup[-1][1] - p[1]) > 1e-6:
                dedup.append(p)
        if len(dedup) >= 3:
            paths.append({"color": color, "width": float(d.get("width") or 1) * zoom, "points": dedup})
    return paths


_NUM = r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?"


def parse_svg_paths(data: bytes, scale: float = 1.0) -> list[dict]:
    """Minimal SVG polyline/path (M/L/H/V, absolute+relative) extraction for vector charts."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(data)
    out = []
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        stroke = el.get("stroke") or ""
        style = el.get("style") or ""
        m = re.search(r"stroke:\s*([^;]+)", style)
        if m:
            stroke = m.group(1).strip()
        if not stroke or stroke == "none":
            continue
        pts = []
        if tag in ("polyline", "polygon"):
            nums = [float(v) for v in re.findall(_NUM, el.get("points", ""))]
            pts = list(zip(nums[0::2], nums[1::2]))
        elif tag == "path":
            cur = (0.0, 0.0)
            for cmd, args in re.findall(r"([MLHVmlhvZz])([^MLHVmlhvZzCcSsQqTtAa]*)", el.get("d", "")):
                v = [float(a) for a in re.findall(_NUM, args)]
                if cmd in "ML":
                    for i in range(0, len(v) - 1, 2):
                        cur = (v[i], v[i + 1]); pts.append(cur)
                elif cmd in "ml":
                    for i in range(0, len(v) - 1, 2):
                        cur = (cur[0] + v[i], cur[1] + v[i + 1]); pts.append(cur)
                elif cmd == "H":
                    for a in v: cur = (a, cur[1]); pts.append(cur)
                elif cmd == "h":
                    for a in v: cur = (cur[0] + a, cur[1]); pts.append(cur)
                elif cmd == "V":
                    for a in v: cur = (cur[0], a); pts.append(cur)
                elif cmd == "v":
                    for a in v: cur = (cur[0], cur[1] + a); pts.append(cur)
        if len(pts) >= 3:
            out.append({"color": stroke, "width": float(el.get("stroke-width", 1) or 1) * scale,
                        "points": [(x * scale, y * scale) for x, y in pts]})
    return out
