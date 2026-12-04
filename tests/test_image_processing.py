import numpy as np

from core._compat import _label_runs
from core.image_loader import LoadError, load_bytes
from core.image_preprocessor import PreprocessOptions, estimate_skew, preprocess
from core.plot_area_detector import detect_panels, detect_plot_area


def test_labeling_matches_expectation():
    m = np.zeros((20, 20), bool)
    m[2:5, 2:5] = 1; m[10:12, :] = 1; m[5, 5] = 1; m[15, 1] = 1; m[16, 2] = 1
    assert _label_runs(m, 8)[1] == 3
    assert _label_runs(m, 4)[1] == 5


def test_reject_bad_files():
    for data, name in ((b"MZ\x90\x00", "x.exe"), (b"hello", "a.png"), (b"", "a.png")):
        try:
            load_bytes(data, name)
            assert False
        except LoadError:
            pass


def test_plot_area(sample_dir):
    from PIL import Image
    rgb = np.asarray(Image.open(sample_dir / "linear_single.png").convert("RGB"))
    a = detect_plot_area(rgb)
    assert a["confidence"] >= 0.7
    assert a["x_axis_y"] > rgb.shape[0] * 0.6 and a["y_axis_x"] < rgb.shape[1] * 0.3


def test_multi_panel(sample_dir):
    from PIL import Image
    rgb = np.asarray(Image.open(sample_dir / "multi_panel.png").convert("RGB"))
    assert len(detect_panels(rgb)) == 2


def test_deskew_detects_rotation(sample_dir):
    from PIL import Image
    im = Image.open(sample_dir / "linear_single.png").convert("RGB").rotate(2.0, fillcolor=(255, 255, 255))
    ang = estimate_skew(np.asarray(im).mean(axis=2), 5)
    assert abs(abs(ang) - 2.0) < 0.4
    r = preprocess(np.asarray(im), PreprocessOptions(auto_upscale_min_side=0))
    assert any("deskew" in s for s in r.steps)
