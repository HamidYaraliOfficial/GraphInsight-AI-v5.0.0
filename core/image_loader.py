"""Safe image loading for PNG/JPG/TIFF/BMP/WEBP/SVG/PDF with validation."""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from config.logging_config import get_logger
from config.settings import ALLOWED_EXT, MAX_IMAGE_PIXELS, MAX_UPLOAD_MB

log = get_logger("loader")
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

_MAGIC = {
    b"\x89PNG": "png", b"\xff\xd8\xff": "jpeg", b"II*\x00": "tiff", b"MM\x00*": "tiff",
    b"BM": "bmp", b"RIFF": "webp", b"%PDF": "pdf",
}


class LoadError(Exception):
    """Raised with a user-readable explanation."""


@dataclass
class LoadedImage:
    name: str
    fmt: str
    rgb: np.ndarray                      # HxWx3 uint8
    dpi: tuple | None = None
    page: int | None = None
    vector_paths: list = field(default_factory=list)  # from vector PDF/SVG
    meta: dict = field(default_factory=dict)

    @property
    def size(self):
        return self.rgb.shape[1], self.rgb.shape[0]


def sniff(data: bytes, name: str) -> str:
    head = data[:16]
    for magic, fmt in _MAGIC.items():
        if head.startswith(magic):
            if fmt == "webp" and data[8:12] != b"WEBP":
                continue
            return fmt
    txt = data[:2048].decode("utf-8", "ignore").lower()
    if "<svg" in txt:
        return "svg"
    raise LoadError(f"'{name}': unsupported or corrupted file (content does not match an allowed image/PDF type).")


def validate(data: bytes, name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise LoadError(f"'{name}': extension {ext or '(none)'} not allowed. Allowed: {', '.join(sorted(ALLOWED_EXT))}")
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise LoadError(f"'{name}': file is larger than {MAX_UPLOAD_MB} MB.")
    if len(data) == 0:
        raise LoadError(f"'{name}': file is empty.")
    return sniff(data, name)


def pil_to_rgb(img: Image.Image) -> np.ndarray:
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        bg.alpha_composite(img)
        img = bg
    return np.asarray(img.convert("RGB"), dtype=np.uint8).copy()


def load_bytes(data: bytes, name: str, pdf_page: int | None = None, pdf_zoom: float = 3.0) -> list[LoadedImage]:
    """Load a file. Returns one LoadedImage per raster image / PDF page."""
    fmt = validate(data, name)
    if fmt == "pdf":
        from core.pdf_processor import render_pdf
        return render_pdf(data, name, pages=None if pdf_page is None else [pdf_page], zoom=pdf_zoom)
    if fmt == "svg":
        return [_load_svg(data, name)]
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Image.DecompressionBombError as e:
        raise LoadError(f"'{name}': image is too large ({e}).") from e
    except Exception as e:  # noqa: BLE001
        raise LoadError(f"'{name}': cannot decode image ({e}).") from e
    frames = []
    n = getattr(img, "n_frames", 1)
    for i in range(min(n, 20)):
        if n > 1:
            img.seek(i)
        frames.append(LoadedImage(name=name if n == 1 else f"{name}#frame{i + 1}", fmt=fmt,
                                  rgb=pil_to_rgb(img.copy()), dpi=img.info.get("dpi"),
                                  meta={"mode": img.mode, "frames": n}))
    return frames


def _load_svg(data: bytes, name: str) -> LoadedImage:
    png = None
    errors = []
    try:
        import resvg_py  # type: ignore
        out = resvg_py.svg_to_bytes(svg_string=data.decode("utf-8", "ignore"), zoom=2)
        png = bytes(out)
    except Exception as e:  # noqa: BLE001
        errors.append(f"resvg: {e}")
    if png is None:
        try:
            import cairosvg  # type: ignore
            png = cairosvg.svg2png(bytestring=data, scale=2.0)
        except Exception as e:  # noqa: BLE001
            errors.append(f"cairosvg: {e}")
    if png is None:
        raise LoadError(f"'{name}': SVG rendering needs 'resvg_py' or 'cairosvg' (pip install resvg_py). {errors}")
    from core.pdf_processor import parse_svg_paths
    li = LoadedImage(name=name, fmt="svg", rgb=pil_to_rgb(Image.open(io.BytesIO(png))))
    try:
        li.vector_paths = parse_svg_paths(data, scale=2.0)
    except Exception as e:  # noqa: BLE001
        log.info("SVG path parse failed: %s", e)
    return li


def load_path(path: str | Path, **kw) -> list[LoadedImage]:
    p = Path(path)
    return load_bytes(p.read_bytes(), p.name, **kw)


def image_meta(li: LoadedImage, nbytes: int | None = None) -> dict:
    w, h = li.size
    return {"file_name": li.name, "format": li.fmt.upper(), "width_px": w, "height_px": h,
            "dpi": list(li.dpi) if li.dpi else None, "page": li.page, "bytes": nbytes,
            "vector_paths": len(li.vector_paths)}
