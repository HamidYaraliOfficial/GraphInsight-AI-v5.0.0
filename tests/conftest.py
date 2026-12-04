import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def sample_dir():
    d = ROOT / "sample_charts"
    if not (d / "pam_force_sample.png").exists():
        from tools.make_samples import main
        main()
    return d


@pytest.fixture
def calibrated_project(sample_dir):
    from PIL import Image
    import json
    from core import axis_calibration as ac
    from core.pipeline import analyze_image
    from models.data_models import Project
    meta = json.loads((sample_dir / "pam_force_sample.json").read_text())
    rgb = np.asarray(Image.open(sample_dir / "pam_force_sample.png").convert("RGB"))
    p = Project(name="pam")
    analyze_image(rgb, p)
    tk = p.ticks["pixels"]
    p.calib_x = ac.calibrate("x", [[a, b] for a, b in zip(tk["x"], meta["x_ticks"])])
    p.calib_y = ac.calibrate("y", [[a, b] for a, b in zip(sorted(tk["y"], reverse=True), meta["y_ticks"])])
    p.recompute_values()
    return p, rgb, meta
