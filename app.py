"""論文養成圖鑑 (Paperdex) — Gradio 網頁介面（第一階段：讀 PDF 與中英對照）。"""

import html

try:
    import gradio as gr
except ImportError as err:
    print(f"❌ 缺少必要套件：{err}")
    print("請先在終端機（PowerShell）執行：pip install gradio pymupdf pydantic groq")
    if __name__ == "__main__":
        input("按 Enter 鍵離開...")
    raise

from paperdex.pdf_parser import parse_pdf, parse_plain_text
from paperdex.schemas import ParsedPaper
from paperdex.translator import load_cache, save_glossary_edits, translate_section


def _render_paragraphs_html(
    paper: ParsedPaper | None, section_name: str, cache: dict | None
) -> str:
    """將指定章節的段落渲染為左英右中對照卡片。"""
    if not paper or not section_name:
        return (
            "<div style='padding:32px;text-align:center;color:#64748b;"
            "border:1px dashed #cbd5e1;border-radius:12px;'>"
            "請先在上方上傳 PDF 或貼上純文字並點擊「載入論文」。"
            "</div>"
        )

    translations = (cache or {}).get("translations", {})
    paras = [p for p in paper.paragraphs if p.section == section_name]
    if not paras:
        return "<div style='padding:16px;color:#64748b;'>此章節沒有可顯示的段落。</div>"

    cards = []
    for p in paras:
        en_text = html.escape(p.text)
        zh_raw = translations.get(p.id, "")
        if zh_raw:
            zh_html = html.escape(zh_raw)
        else:
            zh_html = "<span style='color:#94a3b8;font-style:italic;'>（尚未翻譯，請點擊上方「翻譯本章節」）</span>"

        cards.append(
            f"""
            <div style="display:flex;gap:16px;padding:16px;margin-bottom:12px;
                        background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;
                        box-shadow:0 1px 2px rgba(0,0,0,0.03);align-items:flex-start;">
                <div style="min-width:44px;font-weight:700;color:#0f766e;font-size:14px;">
                    {html.escape(p.id)}
                </div>
                <div style="flex:1;color:#1e293b;line-height:1.65;font-size:15px;">
                    {en_text}
                </div>
                <div style="flex:1;color:#0f172a;line-height:1.65;font-size:15px;
                            border-left:1px solid #f1f5f9;padding-left:16px;">
                    {zh_html}
                </div>
            </div>
            """
        )
    return "\n".join(cards)


def _glossary_to_rows(cache: dict | None) -> list[list[str]]:
    """將快取中的術語表轉為 Gradio Dataframe 所需的二維清單。"""
    if not cache:
        return []
    rows = []
    for item in cache.get("glossary", []):
        rows.append(
            [
                item.get("term", ""),
                item.get("translation", ""),
                item.get("explanation", ""),
            ]
        )
    return rows


def on_load_paper(pdf_file, plain_text: str, custom_title: str):
    """載入 PDF 或純文字，切分章節與段落，並讀取既有快取。"""
    try:
        if pdf_file is not None:
            file_path = pdf_file if isinstance(pdf_file, str) else pdf_file.name
            paper = parse_pdf(file_path, custom_title=custom_title)
        elif plain_text and plain_text.strip():
            paper = parse_plain_text(plain_text, custom_title=custom_title)
        else:
            return (
                None,
                None,
                gr.update(value=""),
                gr.update(choices=[], value=None),
                _render_paragraphs_html(None, "", None),
                [],
                "⚠️ 請先上傳 PDF 檔案或貼上英文純文字。",
            )

        if not paper.paragraphs:
            return (
                None,
                None,
                gr.update(value=""),
                gr.update(choices=[], value=None),
                _render_paragraphs_html(None, "", None),
                [],
                "⚠️ 未能從內容解析出任何段落，建議改用「貼上純文字」功能。",
            )

        cache = load_cache(paper)
        first_section = paper.sections[0]
        cached_count = sum(1 for p in paper.paragraphs if p.id in cache.get("translations", {}))
        status = (
            f"✅ 已載入《{paper.title}》：共 {len(paper.sections)} 個章節、"
            f"{len(paper.paragraphs)} 個段落（已快取 {cached_count} 段）。"
        )
        return (
            paper,
            cache,
            f"### {paper.title}",
            gr.update(choices=paper.sections, value=first_section),
            _render_paragraphs_html(paper, first_section, cache),
            _glossary_to_rows(cache),
            status,
        )
    except Exception as err:
        return (
            None,
            None,
            gr.update(value=""),
            gr.update(choices=[], value=None),
            _render_paragraphs_html(None, "", None),
            [],
            f"❌ 解析失敗：{err}。建議改用「貼上純文字」功能。",
        )


def on_select_section(paper: ParsedPaper | None, section_name: str, cache: dict | None):
    """切換章節時更新對照顯示。"""
    return _render_paragraphs_html(paper, section_name, cache)


def on_translate_section(
    paper: ParsedPaper | None, section_name: str, cache: dict | None
):
    """翻譯目前選擇的章節（支援進度回報、快取與缺漏段落補翻）。"""
    if not paper or not section_name:
        yield cache, _render_paragraphs_html(paper, section_name, cache), [], "⚠️ 請先載入論文並選擇章節。"
        return

    logs: list[str] = []

    def progress_cb(msg: str):
        logs.append(msg)

    try:
        yield (
            cache,
            _render_paragraphs_html(paper, section_name, cache),
            _glossary_to_rows(cache),
            f"⏳ 準備翻譯「{section_name}」...",
        )
        updated_cache, used_cache = translate_section(
            paper, section_name, cache or load_cache(paper), progress_cb=progress_cb
        )
        status = "\n".join(logs) if logs else "✅ 翻譯完成！"
        yield (
            updated_cache,
            _render_paragraphs_html(paper, section_name, updated_cache),
            _glossary_to_rows(updated_cache),
            status,
        )
    except Exception as err:
        logs.append(f"❌ 翻譯失敗：{err}")
        yield (
            cache,
            _render_paragraphs_html(paper, section_name, cache),
            _glossary_to_rows(cache),
            "\n".join(logs),
        )


def on_save_glossary(paper: ParsedPaper | None, cache: dict | None, df_rows):
    """儲存使用者編輯後的術語表到快取檔案。"""
    if not paper or cache is None:
        return cache, "⚠️ 請先載入論文後再編輯術語表。"

    # Gradio Dataframe 可能傳入 pandas DataFrame 或 list[list]
    if hasattr(df_rows, "values"):
        rows = df_rows.values.tolist()
    else:
        rows = df_rows or []

    updated_cache = save_glossary_edits(paper.paper_id, cache, rows)
    return updated_cache, f"✅ 已儲存術語表（共 {len(updated_cache['glossary'])} 筆），後續翻譯將沿用新譯名。"


with gr.Blocks(title="論文養成圖鑑") as demo:
    paper_state = gr.State(None)
    cache_state = gr.State(None)

    gr.Markdown("# 論文養成圖鑑")

    with gr.Tabs():
        with gr.Tab("對照閱讀"):
            with gr.Accordion("上傳論文 PDF 或貼上純文字", open=True):
                with gr.Row():
                    pdf_input = gr.File(
                        label="上傳英文論文 PDF（支援雙欄排版，自動略過頁首頁尾與參考文獻）",
                        file_types=[".pdf"],
                    )
                    text_input = gr.Textbox(
                        label="或貼上純文字（PDF 解析失敗時可改用）",
                        lines=6,
                        placeholder="將英文論文段落貼在這裡，段落之間請空一行...",
                    )
                with gr.Row():
                    title_input = gr.Textbox(
                        label="論文標題（選填，留空會自動偵測）",
                        placeholder="例如：Outfit Recommendation with Small Data",
                        scale=3,
                    )
                    load_btn = gr.Button("載入論文", variant="primary", scale=1)

            paper_title_md = gr.Markdown("")

            with gr.Row():
                section_dropdown = gr.Dropdown(
                    label="選擇章節", choices=[], interactive=True, scale=3
                )
                translate_btn = gr.Button("翻譯本章節", variant="primary", scale=1)

            status_md = gr.Markdown("")

            with gr.Row(equal_height=False):
                with gr.Column(scale=3):
                    paragraphs_html = gr.HTML(
                        value=_render_paragraphs_html(None, "", None)
                    )
                with gr.Column(scale=1):
                    gr.Markdown("### 術語表\n可直接雙擊表格修改譯名或解釋，修改後記得按儲存。")
                    glossary_df = gr.Dataframe(
                        headers=["英文術語", "中文譯名", "簡短解釋"],
                        datatype=["str", "str", "str"],
                        interactive=True,
                        wrap=True,
                    )
                    save_glossary_btn = gr.Button("儲存術語修改")

        with gr.Tab("我的圖鑑"):
            gr.Markdown(
                "### 我的圖鑑（將在第二、三階段實作）\n"
                "目前正在進行第一階段測試：請先在「對照閱讀」測試 PDF 解析、中英對照翻譯、快取與術語表功能。"
            )

    load_btn.click(
        fn=on_load_paper,
        inputs=[pdf_input, text_input, title_input],
        outputs=[
            paper_state,
            cache_state,
            paper_title_md,
            section_dropdown,
            paragraphs_html,
            glossary_df,
            status_md,
        ],
    )

    section_dropdown.change(
        fn=on_select_section,
        inputs=[paper_state, section_dropdown, cache_state],
        outputs=[paragraphs_html],
    )

    translate_btn.click(
        fn=on_translate_section,
        inputs=[paper_state, section_dropdown, cache_state],
        outputs=[cache_state, paragraphs_html, glossary_df, status_md],
    )

    save_glossary_btn.click(
        fn=on_save_glossary,
        inputs=[paper_state, cache_state, glossary_df],
        outputs=[cache_state, status_md],
    )


if __name__ == "__main__":
    try:
        demo.launch()
    except Exception as err:
        print(f"❌ 啟動失敗：{err}")
        input("按 Enter 鍵離開...")
        raise
