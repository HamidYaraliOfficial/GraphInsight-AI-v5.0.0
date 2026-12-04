"""Page — Smart Extraction: search the full text, tables and figure captions of
uploaded papers for whatever the researcher is after (a metric, an algorithm name,
a property, a limitation, ...), in two selectable modes."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from i18n import t  # noqa: E402

from analysis.smart_extraction import TAXONOMY, llm_available, search
from core.batch_pipeline import ingest_sources
from dashboard.components import ui


def render():
    st.markdown(f"#### {t('🔎 استخراج هوشمند از متن مقالهها')}")
    st.caption(t("یک یا چند فایل PDF/Word بدهید، سپس توصیف کنید دنبال چه چیزی هستید (هر حوزهای، مثل «دقت مدل»، "
                "«نام الگوریتمها»، «ویژگیهای استفادهشده»، «خاصیت ماده»، «محدودیتها»). برنامه خودش میفهمد "
                "این توصیف به چه نوع اطلاعاتی مربوط است و بخشهای مرتبط متن، جدول و عنوان شکلها را پیدا میکند."))
    av = llm_available()
    method = st.radio(t("روش استخراج"), ["heuristic", "llm"], horizontal=True,
                      format_func=lambda m: {"heuristic": t("🧮 الگو / هممعنی (محلی، همیشه در دسترس)"),
                                             "llm": t("🧠 مدل زبانی محلی ({})", "فعال" if av["available"] else t("نصب نشده"))}[m])
    if method == "llm" and not av["available"]:
        st.warning(av["help"])
    files = st.file_uploader(t("فایلهای PDF یا Word"), accept_multiple_files=True, type=["pdf", "docx", "docm"],
                             key="smart_files")
    if files:
        raw = [(f.name, f.getvalue()) for f in files]
        if st.button(t("📥 بارگذاری و استخراج متن/جدولها")):
            with st.spinner(t("در حال خواندن فایلها…")):
                docs, _ = ingest_sources(raw)
            st.session_state["smart_docs"] = docs
    docs = st.session_state.get("smart_docs")
    if not docs:
        with st.expander(t("دستهبندیهای از پیش تعریفشده (برای راهنمایی)")):
            st.dataframe(pd.DataFrame([{t("دسته"): v["label"], t("نمونه کلیدواژهها"): "، ".join(v["terms"][:6])}
                                      for v in TAXONOMY.values()]), hide_index=True, use_container_width=True)
        return
    st.success(t("{} فایل بارگذاری شد: {}", len(docs), "، ".join(d.filename for d in docs)))
    query = st.text_input(t("دنبال چه اطلاعاتی هستید؟"), placeholder=t("مثلاً: دقت مدل، نام الگوریتمها، ویژگیهای استفادهشده، خاصیت ماده، محدودیتها…"))
    if not query:
        return
    results = {}
    for da in docs:
        caps = [im.caption for im in da.all_images if im.caption]
        results[da.filename] = search(da.text, query, da.tables, caps, method=method)
    concepts = next((r["concepts"] for r in results.values() if r["concepts"]), [])
    if concepts:
        st.caption(t("مفاهیم تشخیصدادهشده: {}", "، ".join(TAXONOMY[c]["label"] for c in concepts)))
    for note in {r.get("note") for r in results.values() if r.get("note")}:
        st.info(note)
    for fname, r in results.items():
        with st.expander(f"📄 {fname} — {len(r['hits'])} " + t("نتیجه"), expanded=True):
            if not r["hits"]:
                st.caption(t("چیزی مرتبط پیدا نشد."))
                continue
            rows = [{t("نوع"): {"sentence": t("متن"), "table_row": t("ردیف جدول"), "caption": t("عنوان شکل")}.get(h.kind, h.kind),
                    t("محل"): h.location or (f"p{h.page}" if h.page else "—"), t("امتیاز"): round(h.score, 2),
                    t("متن"): h.text} for h in r["hits"]]
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=min(400, 60 + 36 * len(rows)))
    all_rows = [{"document": fname, "type": h.kind, "location": h.location or (f"p{h.page}" if h.page else ""),
                "score": round(h.score, 2), "text": h.text} for fname, r in results.items() for h in r["hits"]]
    if all_rows:
        df = pd.DataFrame(all_rows)
        st.download_button(t("⬇️ دانلود نتایج (CSV)"), df.to_csv(index=False).encode("utf-8-sig"),
                           "smart_extraction_results.csv", "text/csv")
