"""Smart extraction of researcher-described fields from a paper's full text, tables
and figure captions — "what does the paper say about X" where X is open-ended
('accuracy', 'algorithm names', 'dataset size', 'material properties', ...).

Two interchangeable backends, selected by the user in the dashboard:

  "heuristic" (default, always available, no download):
      A concept dictionary maps a free-text query to a family of synonyms/patterns
      (metric names, units, section headings) via fuzzy matching against a builtin
      taxonomy covering common research vocabulary (ML, materials, bio/med, general
      stats) plus the query's own words as literal patterns. Candidate sentences,
      table rows and labelled values are scored by keyword overlap, proximity of a
      number/unit to a matched keyword, and section-heading context, then ranked.
      This finds "what looks relevant" — not true language understanding.

  "llm" (optional, local, offline):
      A local GGUF model run through llama-cpp-python (no network calls). Only
      active once a compatible model file is present under core/llm_models/ — see
      tools/download_llm_model.* to fetch one. Falls back to "heuristic"
      automatically when no model is installed, with a clear message why.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from config.settings import BASE_DIR

LLM_MODEL_DIR = BASE_DIR / "core" / "llm_models"

# concept -> (display label, synonyms/regex-friendly terms, unit hints)
TAXONOMY: dict[str, dict] = {
    "accuracy": {"label": "Accuracy / performance metric",
                "terms": ["accuracy", "precision", "recall", "f1", "f-score", "auc", "roc", "error rate",
                         "rmse", "mae", "mse", "r2", "r-squared", "sensitivity", "specificity", "iou", "map",
                         "دقت", "صحت", "خطا", "精度", "准确率"],
                "unit": r"%|percent|درصد"},
    "algorithm": {"label": "Algorithm / model / method name",
                 "terms": ["algorithm", "method", "model", "approach", "architecture", "network", "classifier",
                          "regressor", "technique", "framework", "الگوریتم", "روش", "مدل", "算法", "方法", "模型"],
                 "unit": None},
    "dataset": {"label": "Dataset / sample",
               "terms": ["dataset", "data set", "corpus", "samples", "subjects", "specimens", "participants",
                        "images", "records", "مجموعه داده", "نمونه", "数据集", "样本"],
               "unit": None},
    "material_property": {"label": "Material property",
                          "terms": ["tensile strength", "elastic modulus", "young's modulus", "yield strength",
                                   "hardness", "density", "viscosity", "thermal conductivity", "porosity",
                                   "elongation", "ultimate strength", "استحکام", "مدول", "密度", "强度"],
                          "unit": r"MPa|GPa|kPa|Pa|N/mm|kg/m3|°C|℃|g/cm3"},
    "statistical_significance": {"label": "Statistical significance",
                                 "terms": ["p-value", "p value", "significance", "confidence interval", "ci95",
                                          "standard deviation", "standard error", "anova", "t-test", "معناداری"],
                                 "unit": None},
    "feature": {"label": "Feature / variable used",
               "terms": ["feature", "variable", "parameter", "input", "predictor", "attribute", "ویژگی", "متغیر", "特征", "变量"],
               "unit": None},
    "result": {"label": "Result / finding",
              "terms": ["result", "finding", "outcome", "observed", "showed that", "demonstrate", "نتیجه", "结果"],
              "unit": None},
    "limitation": {"label": "Limitation",
                  "terms": ["limitation", "limited by", "future work", "drawback", "shortcoming", "محدودیت", "局限"],
                  "unit": None},
    "comparison": {"label": "Comparison with baseline / prior work",
                  "terms": ["compared to", "outperform", "baseline", "state of the art", "sota", "versus", "در مقایسه"],
                  "unit": None},
}

_NUM = re.compile(r"[-+]?\d{1,4}(?:[.,]\d+)?\s?%?")
_SENT_SPLIT = re.compile(r"(?<=[.!?؟。])\s+")


@dataclass
class ExtractionHit:
    kind: str                    # "sentence" | "table_row" | "caption"
    score: float
    text: str
    page: int | None = None
    location: str = ""
    numbers: list = field(default_factory=list)


_STOP = {"the", "a", "an", "of", "in", "on", "for", "to", "and", "or", "is", "are", "was", "were", "used", "what",
        "that", "this", "with", "by", "its", "their", "از", "به", "در", "که", "با", "را", "است", "و", "的", "了", "在"}


def _stem(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    for suf in ("es", "s"):
        if len(w) > 4 and w.endswith(suf) and not w.endswith("ss"):
            return w[: -len(suf)]
    return w


def _tokenize_query(query: str) -> list[str]:
    ws = [w for w in re.findall(r"[\w\u0600-\u06FF\u4e00-\u9fff]+", query.lower()) if len(w) > 1]
    return [_stem(w) for w in ws if w not in _STOP]


def match_concepts(query: str) -> list[str]:
    """Which taxonomy concepts a free-text query (in any language) is about,
    by fuzzy overlap with each concept's term list, plus the query's own words."""
    qwords = set(_tokenize_query(query))
    hits = []
    for key, spec in TAXONOMY.items():
        terms = set(_stem(w) for t in spec["terms"] for w in re.findall(r"[\w\u0600-\u06FF\u4e00-\u9fff]+", t.lower()))
        overlap = len(qwords & terms) or sum(1 for q in qwords for term in spec["terms"] if q in term.lower() or term.lower() in q)
        if overlap:
            hits.append((key, overlap))
    hits.sort(key=lambda h: -h[1])
    return [k for k, _ in hits[:4]]


def _search_terms(query: str) -> list[str]:
    """All literal terms to search for: matched concept vocabulary + query's own words."""
    terms = set(_tokenize_query(query))
    for key in match_concepts(query):
        terms |= {t.lower() for t in TAXONOMY[key]["terms"]}
    return sorted(terms, key=len, reverse=True)


def heuristic_search(text: str, query: str, tables: list[dict] | None = None, captions: list[str] | None = None,
                     max_results: int = 25) -> list[ExtractionHit]:
    terms = _search_terms(query)
    concepts = match_concepts(query)
    unit_pat = None
    for k in concepts:
        if TAXONOMY[k]["unit"]:
            unit_pat = re.compile(TAXONOMY[k]["unit"], re.I); break
    hits: list[ExtractionHit] = []
    # split on sentence punctuation AND on newlines (headers/table rows in extracted text rarely end with '.')
    raw_parts = re.split(r"(?<=[.!?؟。])\s+|\n+", text)
    sentences = [s.strip() for s in raw_parts if len(s.strip()) > 6]
    for sent in sentences:
        low = sent.lower()
        overlap = sum(1 for t in terms if t in low)
        if overlap == 0:
            continue
        nums = _NUM.findall(sent)
        score = overlap * 1.0
        if nums:
            score += 0.6
        if unit_pat and unit_pat.search(sent):
            score += 0.8
        if re.match(r"^(table|figure|fig\.?|شکل|جدول|表|图)\s*\d", sent, re.I):
            score += 0.3
        hits.append(ExtractionHit("sentence", score, sent[:400], numbers=nums))
    for t in (tables or []):
        for row in t["rows"]:
            joined = " | ".join(row)
            low = joined.lower()
            overlap = sum(1 for term in terms if term in low)
            if overlap == 0:
                continue
            hits.append(ExtractionHit("table_row", overlap + 0.5, joined[:400],
                                      page=t.get("page"), location=f"table {t['index']}", numbers=_NUM.findall(joined)))
    for cap in (captions or []):
        low = cap.lower()
        overlap = sum(1 for t in terms if t in low)
        if overlap:
            hits.append(ExtractionHit("caption", overlap + 0.4, cap[:300]))
    hits.sort(key=lambda h: -h.score)
    # de-duplicate near-identical hits
    seen, out = set(), []
    for h in hits:
        key = h.text[:60]
        if key in seen:
            continue
        seen.add(key); out.append(h)
        if len(out) >= max_results:
            break
    return out


# ------------------------------------------------------------------ local LLM backend
def llm_available() -> dict:
    models = list(LLM_MODEL_DIR.glob("*.gguf")) if LLM_MODEL_DIR.exists() else []
    try:
        import llama_cpp  # type: ignore  # noqa: F401
        has_lib = True
    except Exception:  # noqa: BLE001
        has_lib = False
    return {"available": bool(models) and has_lib, "models": [m.name for m in models], "library_installed": has_lib,
           "help": "Run tools/download_llm_model.bat (Windows) or .sh (Linux/macOS) once with your own internet "
                   "connection to fetch a small offline model into core/llm_models/, then 'pip install llama-cpp-python'."}


_LLM = None


def _get_llm():
    global _LLM
    if _LLM is not None:
        return _LLM
    st = llm_available()
    if not st["available"]:
        raise RuntimeError("No local LLM installed. " + st["help"])
    from llama_cpp import Llama  # type: ignore
    model_path = str(LLM_MODEL_DIR / st["models"][0])
    _LLM = Llama(model_path=model_path, n_ctx=4096, n_threads=max(2, (__import__("os").cpu_count() or 4) - 1), verbose=False)
    return _LLM


def llm_search(text: str, query: str, tables: list[dict] | None = None, captions: list[str] | None = None,
               max_chars: int = 9000, max_results: int = 15) -> list[ExtractionHit]:
    """Ask the local model to pull out passages/values relevant to a free-text request.
    The prompt instructs it to quote verbatim and never invent numbers."""
    llm = _get_llm()
    chunk = text[:max_chars]
    tbl_txt = "\n".join(f"[Table {t['index']} p{t.get('page')}] " + " || ".join(" | ".join(r) for r in t["rows"][:8])
                        for t in (tables or [])[:5])
    prompt = (
        "You extract information from a scientific paper. Read the excerpt and the request below.\n"
        "Return ONLY a numbered list of short quoted passages (verbatim from the text, do not paraphrase or invent "
        "numbers) that answer the request, each followed by a one-line note of why it matches. If nothing matches, "
        "say 'NONE'.\n\n"
        f"REQUEST: {query}\n\nTABLES:\n{tbl_txt}\n\nTEXT:\n{chunk}\n\nANSWER:\n"
    )
    out = llm(prompt, max_tokens=700, temperature=0.1, stop=["\n\n\n"])
    raw = out["choices"][0]["text"].strip()
    hits = []
    for line in raw.split("\n"):
        line = line.strip()
        m = re.match(r"^\d+[\.\)]\s*(.+)$", line)
        if m and m.group(1).strip().upper() != "NONE":
            txt = m.group(1).strip()
            hits.append(ExtractionHit("sentence", 1.0, txt[:400], numbers=_NUM.findall(txt)))
    return hits[:max_results]


def search(text: str, query: str, tables: list[dict] | None = None, captions: list[str] | None = None,
          method: str = "heuristic") -> dict:
    """method: 'heuristic' | 'llm' | 'auto' (llm if installed, else heuristic)."""
    used = method
    if method == "auto":
        used = "llm" if llm_available()["available"] else "heuristic"
    if used == "llm":
        try:
            hits = llm_search(text, query, tables, captions)
            return {"method": "llm", "hits": hits, "concepts": match_concepts(query)}
        except Exception as e:  # noqa: BLE001
            used_note = f"LLM unavailable ({e}); fell back to heuristic search."
            hits = heuristic_search(text, query, tables, captions)
            return {"method": "heuristic", "hits": hits, "concepts": match_concepts(query), "note": used_note}
    hits = heuristic_search(text, query, tables, captions)
    return {"method": "heuristic", "hits": hits, "concepts": match_concepts(query)}
