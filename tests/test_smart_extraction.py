"""Tests for the heuristic smart-extraction search over paper text/tables/captions."""
from analysis.smart_extraction import llm_available, match_concepts, search


SAMPLE_TEXT = (
    "Smith2023 - A Study of Composite Materials\n"
    "Abstract: We report tensile strength of 45.2 MPa with accuracy of 92.3% using Random Forest.\n"
    "The limitation of this work is the dataset size was limited to 120 samples; future work will expand it.\n"
)
SAMPLE_TABLES = [{"page": 1, "index": 1, "rows": [["Method", "Accuracy", "F1"], ["Random Forest", "92.3%", "0.89"]]}]
SAMPLE_CAPTIONS = ["Figure 1: Force-displacement curve of specimen A"]


def test_concept_matching_multilingual():
    assert "accuracy" in match_concepts("model accuracy")
    assert "accuracy" in match_concepts("دقت مدل")
    assert "limitation" in match_concepts("limitations")


def test_heuristic_search_finds_accuracy_and_table_row():
    r = search(SAMPLE_TEXT, "accuracy of the model", SAMPLE_TABLES, SAMPLE_CAPTIONS, method="heuristic")
    assert r["method"] == "heuristic"
    assert any("92.3" in h.text for h in r["hits"])
    assert any(h.kind == "table_row" for h in r["hits"])


def test_heuristic_search_finds_limitation():
    r = search(SAMPLE_TEXT, "limitations", method="heuristic")
    assert any("limited" in h.text.lower() for h in r["hits"])


def test_llm_falls_back_without_model():
    st = llm_available()
    assert st["available"] is False
    r = search(SAMPLE_TEXT, "accuracy", method="llm")
    assert r["method"] == "heuristic" and "note" in r
