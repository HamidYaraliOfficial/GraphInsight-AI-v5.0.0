"""Document ingestion: pull every embedded raster image out of PDF / DOCX files
(papers, reports) and classify which ones look like charts/plots worth digitizing.

Works purely on image structure (no text understanding needed): a chart image has a
fair amount of non-background ink organised into long straight structural lines
(axes/frame) and/or compact coloured blobs on a mostly uniform background, and is not
a near-solid photo (low edge density) or a huge full-bleed scan page.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from config.logging_config import get_logger

log = get_logger("ingest")


@dataclass
class ExtractedImage:
    doc_name: str          # source file name, no extension
    page: int               # 1-based page/slide number the image came from
    index: int               # index within that page (for multiple images per page)
    rgb: np.ndarray
    is_chart: bool = False
    chart_score: float = 0.0
    reason: str = ""
    caption: str | None = None   # nearby text line, when available (e.g. "Figure 3: ...")

    @property
    def suggested_name(self) -> str:
        base = f"{self.doc_name}_p{self.page}_img{self.index}"
        return base if not self.caption else f"{self.doc_name}_{_slug(self.caption)}"[:80]


def _slug(s: str) -> str:
    import re
    s = re.sub(r"[^\w\u0600-\u06FF\u4e00-\u9fff -]", "", s).strip()
    return re.sub(r"\s+", "_", s) or "figure"


def chart_likelihood(rgb: np.ndarray) -> tuple[float, str]:
    """Heuristic score in [0,1] that an image is a scientific/engineering chart."""
    h, w = rgb.shape[:2]
    if h < 60 or w < 60:
        return 0.0, "too small"
    if h * w > 30_000_000:
        return 0.0, "too large (likely a full scan page, not a figure)"
    g = rgb.astype(np.float32).mean(axis=2)
    # background = dominant near-uniform colour
    bg = np.median(rgb.reshape(-1, 3), axis=0)
    dist = np.abs(rgb.astype(int) - bg.astype(int)).sum(axis=2)
    ink = dist > 28
    ink_frac = float(ink.mean())
    if ink_frac < 0.003:
        return 0.0, "almost blank"
    if ink_frac > 0.85:
        return 0.05, "mostly filled (likely a photo)"
    # long straight dark runs -> axes / frame (reuse the same idea as plot_area_detector)
    dark = (g < 150) & ((rgb.max(axis=2).astype(int) - rgb.min(axis=2).astype(int)) < 60)
    row_runs = _max_run(dark, axis=1)
    col_runs = _max_run(dark, axis=0)
    axis_like = float(((row_runs > 0.35 * w).sum() + (col_runs > 0.35 * h).sum()))
    # colour variety (distinct non-background colour clusters) -> curves/bars/markers
    sat = rgb.max(axis=2).astype(int) - rgb.min(axis=2).astype(int)
    colored = sat > 50
    colored_frac = float(colored.mean())
    q = (rgb[colored] // 24) if colored.any() else np.zeros((0, 3))
    n_colors = len(np.unique(q.reshape(-1, 3) @ np.array([1, 64, 4096]), return_counts=False)) if len(q) else 0
    # edge density (texture) -- real photos have much higher local variance than line charts
    gy, gx = np.gradient(g)
    edge_density = float(np.mean(np.hypot(gx, gy) > 25))
    score = 0.0
    reasons = []
    if axis_like >= 1:
        score += 0.45; reasons.append("axis-like long lines")
    if 0.0005 < colored_frac < 0.4 and 1 <= n_colors <= 40:
        score += 0.25; reasons.append(f"{n_colors} colour cluster(s)")
    if 0.003 < ink_frac < 0.35:
        score += 0.15; reasons.append("sparse structured ink")
    if edge_density < 0.18:
        score += 0.15; reasons.append("low photographic texture")
    else:
        score -= 0.2; reasons.append("high texture (photo-like)")
    ar = w / h
    if 0.4 < ar < 3.2:
        score += 0.05
    return float(np.clip(score, 0, 1)), ", ".join(reasons)


def _max_run(mask: np.ndarray, axis: int) -> np.ndarray:
    m = mask if axis == 1 else mask.T
    out = np.zeros(m.shape[0], dtype=int)
    for i in range(m.shape[0]):
        row = m[i]
        if not row.any():
            continue
        p = np.concatenate([[0], row.astype(np.int8), [0]])
        d = np.diff(p)
        s, e = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        out[i] = int((e - s).max())
    return out


def _pil_to_rgb(im: Image.Image) -> np.ndarray:
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        im = bg
    return np.asarray(im.convert("RGB"), dtype=np.uint8).copy()


def extract_from_pdf(data: bytes, doc_name: str, min_px: int = 80, threshold: float = 0.3) -> list[ExtractedImage]:
    """Extract every embedded raster + a render of each page's drawing region, score each."""
    try:
        import fitz  # type: ignore
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("PDF support needs PyMuPDF: pip install pymupdf") from e
    out: list[ExtractedImage] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for pno in range(doc.page_count):
            page = doc[pno]
            text_lines = [ln.strip() for ln in page.get_text("text").split("\n") if ln.strip()]
            for i, info in enumerate(page.get_images(full=True), start=1):
                try:
                    base = doc.extract_image(info[0])
                    img = Image.open(__import__("io").BytesIO(base["image"]))
                    rgb = _pil_to_rgb(img)
                except Exception as e:  # noqa: BLE001
                    log.info("skip image p%d#%d: %s", pno + 1, i, e); continue
                if min(rgb.shape[:2]) < min_px:
                    continue
                score, reason = chart_likelihood(rgb)
                cap = _nearest_caption(text_lines, i)
                out.append(ExtractedImage(doc_name=doc_name, page=pno + 1, index=i, rgb=rgb,
                                          is_chart=score >= threshold, chart_score=score, reason=reason, caption=cap))
            # vector-drawn charts have no embedded raster; render the page itself as a fallback
            if not page.get_images(full=True) and page.get_drawings():
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].copy()
                score, reason = chart_likelihood(rgb)
                out.append(ExtractedImage(doc_name=doc_name, page=pno + 1, index=0, rgb=rgb,
                                          is_chart=score >= threshold, chart_score=score,
                                          reason="full-page vector render; " + reason, caption=_nearest_caption(text_lines, 0)))
    return out


def extract_from_docx(data: bytes, doc_name: str, min_px: int = 80, threshold: float = 0.3) -> list[ExtractedImage]:
    import io
    import zipfile as zf
    out: list[ExtractedImage] = []
    captions = _docx_captions(data)
    with zf.ZipFile(io.BytesIO(data)) as z:
        media = sorted([n for n in z.namelist() if n.startswith("word/media/")])
        for i, name in enumerate(media, start=1):
            try:
                img = Image.open(io.BytesIO(z.read(name)))
                rgb = _pil_to_rgb(img)
            except Exception as e:  # noqa: BLE001
                log.info("skip %s: %s", name, e); continue
            if min(rgb.shape[:2]) < min_px:
                continue
            score, reason = chart_likelihood(rgb)
            cap = captions[i - 1] if i - 1 < len(captions) else None
            out.append(ExtractedImage(doc_name=doc_name, page=1, index=i, rgb=rgb,
                                      is_chart=score >= threshold, chart_score=score, reason=reason, caption=cap))
    return out


def _nearest_caption(text_lines: list[str], idx: int) -> str | None:
    import re
    cands = [ln for ln in text_lines if re.match(r"^(fig(ure)?|شکل|图)\.?\s*\d+", ln, re.I)]
    if not cands:
        return None
    return cands[min(idx, len(cands) - 1)][:140]


def _docx_captions(data: bytes) -> list[str]:
    import re

    from docx import Document  # type: ignore
    import io
    try:
        doc = Document(io.BytesIO(data))
    except Exception:  # noqa: BLE001
        return []
    caps = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if re.match(r"^(fig(ure)?|شکل|图)\.?\s*\d+", t, re.I):
            caps.append(t[:140])
    return caps


def extract_document(data: bytes, filename: str, min_px: int = 80, threshold: float = 0.3) -> list[ExtractedImage]:
    name = filename.rsplit(".", 1)[0]
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext == "pdf":
        return extract_from_pdf(data, name, min_px, threshold)
    if ext in ("docx", "docm"):
        return extract_from_docx(data, name, min_px, threshold)
    raise ValueError(f"Unsupported document type for image extraction: .{ext}")


def extract_tables_pdf(data: bytes) -> list[dict]:
    """Best-effort table extraction from a PDF using text-position clustering
    (pdfplumber). Returns a list of {page, index, rows: [[cell,...], ...]}."""
    import pdfplumber
    import io
    out = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for pno, page in enumerate(pdf.pages, start=1):
            try:
                tables = page.extract_tables()
            except Exception:  # noqa: BLE001
                tables = []
            for i, t in enumerate(tables, start=1):
                rows = [[(c or "").strip() for c in row] for row in t]
                rows = [r for r in rows if any(r)]
                if rows:
                    out.append({"page": pno, "index": i, "rows": rows})
    return out


def extract_tables_docx(data: bytes) -> list[dict]:
    import io

    from docx import Document  # type: ignore
    doc = Document(io.BytesIO(data))
    out = []
    for i, t in enumerate(doc.tables, start=1):
        rows = [[c.text.strip() for c in row.cells] for row in t.rows]
        if rows:
            out.append({"page": None, "index": i, "rows": rows})
    return out


def extract_tables(data: bytes, filename: str) -> list[dict]:
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext == "pdf":
        return extract_tables_pdf(data)
    if ext in ("docx", "docm"):
        return extract_tables_docx(data)
    return []


def extract_text(data: bytes, filename: str) -> str:
    """Plain text of the whole document, for the smart-extraction search."""
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext == "pdf":
        import fitz  # type: ignore
        with fitz.open(stream=data, filetype="pdf") as doc:
            return "\n".join(page.get_text("text") for page in doc)
    if ext in ("docx", "docm"):
        import io

        from docx import Document  # type: ignore
        doc = Document(io.BytesIO(data))
        parts = [p.text for p in doc.paragraphs]
        for t in doc.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return "\n".join(parts)
    return ""
