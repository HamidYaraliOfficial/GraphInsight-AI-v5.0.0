"""Data-driven textual interpretation (EN + FA). Every sentence is generated from
computed numbers; no domain claims are invented."""
from __future__ import annotations

import numpy as np


def _f(v, d=4):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "n/a"
    return f"{v:.{d}g}"


def interpret(project) -> dict:
    m = project.analysis.get("math")
    if not m:
        return {"en": ["Analysis has not been run yet."], "fa": ["تحلیل هنوز اجرا نشده است."], "zh": ["尚未运行分析。"]}
    xl = project.chart.x_label or "x (unlabelled axis)"
    yl = project.chart.y_label or "y"
    xu = f" {project.chart.x_unit}" if project.chart.x_unit else ""
    yu = f" {project.chart.y_unit}" if project.chart.y_unit else ""
    en, fa, zh = [], [], []
    if not project.chart.x_label:
        en.append("The horizontal axis has no readable title in the image; its quantity and unit are recorded as unknown.")
        fa.append("محور افقی در تصویر عنوان خوانا ندارد؛ کمیت و واحد آن «نامشخص» ثبت شده است.")
    for sid, r in m["series"].items():
        if "error" in r:
            continue
        e = r["extrema"]; d = r["derivatives"]; i = r["integral"]
        best = next((f for f in r["fits"].get("ranked", []) if f["model"] == r["fits"].get("best")), None)
        en.append(f"[{r['name']}] starts at ({_f(e['start']['x'])}{xu}, {_f(e['start']['y'])}{yu}) and ends at "
                  f"({_f(e['end']['x'])}{xu}, {_f(e['end']['y'])}{yu}). Maximum {yl} = {_f(e['global_max']['y'])}{yu} "
                  f"at {xl} = {_f(e['global_max']['x'])}{xu}. Behaviour: {d.get('monotonicity', 'n/a')}; "
                  f"max slope {_f(d.get('max_slope', {}).get('value'))} at x = {_f(d.get('max_slope', {}).get('x'))}. "
                  f"Area under curve (trapezoidal) = {_f(i.get('trapezoidal'))}.")
        fa.append(f"[{r['name']}] از نقطه ({_f(e['start']['x'])}، {_f(e['start']['y'])}) شروع و در ({_f(e['end']['x'])}، "
                  f"{_f(e['end']['y'])}) پایان می‌یابد. بیشینه {_f(e['global_max']['y'])}{yu} در x = {_f(e['global_max']['x'])} است. "
                  f"رفتار: {_mono_fa(d.get('monotonicity'))}؛ بیشترین شیب {_f(d.get('max_slope', {}).get('value'))} "
                  f"در x = {_f(d.get('max_slope', {}).get('x'))}. مساحت زیر منحنی (ذوزنقه‌ای) = {_f(i.get('trapezoidal'))}.")
        zh.append(f"[{r['name']}] 起点 ({_f(e['start']['x'])}, {_f(e['start']['y'])})，终点 ({_f(e['end']['x'])}, {_f(e['end']['y'])})。"
                  f"最大值 {_f(e['global_max']['y'])}{yu}，位于 x = {_f(e['global_max']['x'])}；最大斜率 {_f(d.get('max_slope', {}).get('value'))}；"
                  f"曲线下面积 = {_f(i.get('trapezoidal'))}。" + (f" 最佳近似模型：{best['label']}（R² = {_f(best['metrics']['R2'], 5)}）。" if best else ""))
        if e["local_maxima"] and len(e["local_maxima"]) > 1:
            en.append(f"  {len(e['local_maxima'])} local maxima detected (possible oscillation, serration or noise).")
            fa.append(f"  {len(e['local_maxima'])} بیشینه محلی یافت شد (نوسان، دندانه‌دار بودن یا نویز احتمالی).")
        drop = e["global_max"]["y"] - e["end"]["y"]
        if e["global_max"]["x"] < e["end"]["x"] and drop > 0.2 * (abs(e["global_max"]["y"]) or 1):
            en.append(f"  After the maximum, {yl} falls by {_f(drop)}{yu} ({_f(100 * drop / (abs(e['global_max']['y']) or 1), 3)}%) "
                      f"until the end of the curve.")
            fa.append(f"  پس از بیشینه، مقدار {_f(drop)}{yu} ({_f(100 * drop / (abs(e['global_max']['y']) or 1), 3)}٪) کاهش می‌یابد.")
        if best:
            en.append(f"  Best approximate model: {best['label']} — {best['equation']} (R² = {_f(best['metrics']['R2'], 5)}, "
                      f"RMSE = {_f(best['metrics']['RMSE'])}). Empirical approximation only.")
            fa.append(f"  بهترین مدل تقریبی: {best['label']} — R² = {_f(best['metrics']['R2'], 5)}، RMSE = {_f(best['metrics']['RMSE'])}. "
                      f"این معادله صرفاً تقریب تجربی است.")
    comp = m.get("comparisons", {})
    rk = comp.get("ranking", {})
    if rk.get("y_max"):
        en.append("Ranking by maximum value: " + " > ".join(rk["y_max"]) + ".")
        fa.append("رتبه‌بندی بر اساس بیشینه: " + " > ".join(rk["y_max"]) + ".")
    if rk.get("auc"):
        en.append("Ranking by area under curve: " + " > ".join(rk["auc"]) + ".")
        fa.append("رتبه‌بندی بر اساس مساحت زیر منحنی: " + " > ".join(rk["auc"]) + ".")
    for it in comp.get("intersections", []):
        if it["points"]:
            en.append(f"{it['a']} and {it['b']} intersect {len(it['points'])} time(s), first at x ≈ {_f(it['points'][0]['x'])}.")
            fa.append(f"{it['a']} و {it['b']} {len(it['points'])} بار یکدیگر را قطع می‌کنند؛ اولین تقاطع در x ≈ {_f(it['points'][0]['x'])}.")
    en.append("Limitations: values are reconstructed from the image (raster); precision is bounded by resolution, line "
              "width and calibration. Overlapping curves and the legend region may hide parts of the data.")
    fa.append("محدودیت‌ها: مقادیر از تصویر بازسازی شده‌اند؛ دقت به وضوح تصویر، ضخامت خط و کالیبراسیون محدود است. "
              "همپوشانی منحنی‌ها و ناحیه راهنما ممکن است بخشی از داده را پنهان کند.")
    if rk.get("y_max"):
        zh.append("按最大值排序：" + " > ".join(rk["y_max"]) + "。")
    zh.append("局限性：数值由图像重建，精度受分辨率、线宽和校准限制；拟合方程仅为经验近似。")
    return {"en": en, "fa": fa, "zh": zh}


def _mono_fa(m):
    return {"increasing": "صعودی", "decreasing": "نزولی", "non-monotonic": "غیریکنوا"}.get(m, "نامشخص")
