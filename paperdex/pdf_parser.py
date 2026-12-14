"""PDF 與純文字解析：支援雙欄排版順序、略過頁首頁尾與參考文獻，並給予 P1, P2... 固定編號。"""

import hashlib
import re
from pathlib import Path

import fitz  # PyMuPDF

from paperdex.schemas import Paragraph, ParsedPaper

_REF_HEADING_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s*|[IVX]+\.?\s*)?(references|bibliography)\s*$",
    re.IGNORECASE,
)

_NAMED_SECTION_RE = re.compile(
    r"^(?:abstract|introduction|related\s+work|background|preliminaries|"
    r"method(?:s|ology)?|proposed\s+method|approach|framework|model|architecture|"
    r"experiments?|experimental\s+(?:setup|results)|evaluation|results?(?:\s+and\s+discussion)?|"
    r"discussion|limitations?|conclusions?(?:\s+and\s+future\s+work)?|future\s+work|appendix)\b",
    re.IGNORECASE,
)

_NUMBERED_SECTION_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?|[IVX]+\.)\s+[A-Z][A-Za-z0-9\s\-:&,/]{2,70}$"
)


def _clean_block_text(raw: str) -> str:
    """合併斷行與連字號，整理成乾淨的單一段落文字。"""
    text = raw.strip()
    text = re.sub(r"-\s*\n\s*", "", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def _is_references_heading(line: str) -> bool:
    """判斷是否為參考文獻標題（之後的內容不需翻譯）。"""
    return bool(_REF_HEADING_RE.match(line.strip()))


def _is_section_heading(text: str) -> bool:
    """判斷一段文字是否為章節標題。"""
    s = text.strip()
    if not s or len(s) > 85:
        return False
    if s.endswith((".", ",", ";", "?", "!")):
        return False
    if _NAMED_SECTION_RE.match(s):
        return True
    if _NUMBERED_SECTION_RE.match(s):
        return True
    return False


def _sort_page_blocks(blocks: list[tuple], page_width: float, page_height: float) -> list[str]:
    """將單頁 PyMuPDF blocks 過濾頁首頁尾，並依單欄或雙欄閱讀順序排序。"""
    top_margin = page_height * 0.065
    bottom_margin = page_height * 0.93
    mid = page_width / 2.0
    center_tol = page_width * 0.05

    valid = []
    for b in blocks:
        x0, y0, x1, y1, text, _, block_type = b
        if block_type != 0:
            continue
        if y1 < top_margin or y0 > bottom_margin:
            continue
        cleaned = _clean_block_text(text)
        if not cleaned or re.fullmatch(r"\d+", cleaned):
            continue
        valid.append((x0, y0, x1, y1, cleaned))

    if not valid:
        return []

    full_width = []
    left_col = []
    right_col = []

    for item in valid:
        x0, y0, x1, y1, cleaned = item
        if x0 < mid - center_tol and x1 > mid + center_tol:
            full_width.append(item)
        elif (x0 + x1) / 2.0 < mid:
            left_col.append(item)
        else:
            right_col.append(item)

    # 若左右兩欄各有 2 個以上區塊，視為雙欄排版
    if len(left_col) >= 2 and len(right_col) >= 2:
        col_top_y = min(b[1] for b in left_col + right_col)
        top_full = sorted([b for b in full_width if b[1] < col_top_y], key=lambda b: b[1])
        bottom_full = sorted([b for b in full_width if b[1] >= col_top_y], key=lambda b: b[1])
        left_sorted = sorted(left_col, key=lambda b: b[1])
        right_sorted = sorted(right_col, key=lambda b: b[1])
        ordered = top_full + left_sorted + right_sorted + bottom_full
    else:
        ordered = sorted(valid, key=lambda b: (round(b[1], 1), b[0]))

    return [b[4] for b in ordered]


def _make_paper_id(title: str, raw_blocks: list[str]) -> str:
    """根據標題與內文產生穩定的 paper_id，讓重啟後也能命中同一份快取。"""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", title.lower()).strip("-")[:40] or "paper"
    digest = hashlib.md5("\n".join(raw_blocks[:30]).encode("utf-8")).hexdigest()[:8]
    return f"{slug}-{digest}"


def _build_parsed_paper(blocks: list[str], title: str) -> ParsedPaper:
    """將排序後的文字區塊切分章節、過濾參考文獻並編上 P1, P2...。"""
    sections: list[str] = []
    paragraphs: list[Paragraph] = []
    current_section = "前導 / 開頭"
    p_index = 1

    for block in blocks:
        if _is_references_heading(block):
            # 遇到參考文獻標題就停止收集
            break

        if _is_section_heading(block):
            current_section = block
            if current_section not in sections:
                sections.append(current_section)
            continue

        # 過濾太短的非內文雜訊（例如單獨頁碼或圖表標籤殘片）
        if len(block) < 15 and not any(c.isalpha() for c in block):
            continue

        if current_section not in sections:
            sections.append(current_section)

        paragraphs.append(
            Paragraph(id=f"P{p_index}", section=current_section, text=block)
        )
        p_index += 1

    paper_id = _make_paper_id(title, [p.text for p in paragraphs])
    return ParsedPaper(
        paper_id=paper_id,
        title=title,
        sections=sections,
        paragraphs=paragraphs,
    )


def parse_pdf(file_path: str, custom_title: str = "") -> ParsedPaper:
    """使用 PyMuPDF 讀取 PDF，處理雙欄排版並切分章節與段落。"""
    path = Path(file_path)
    doc = fitz.open(str(path))
    all_blocks: list[str] = []

    try:
        for page in doc:
            rect = page.rect
            blocks = page.get_text("blocks")
            page_texts = _sort_page_blocks(blocks, rect.width, rect.height)
            all_blocks.extend(page_texts)

        pdf_title = (doc.metadata or {}).get("title", "").strip()
    finally:
        doc.close()

    title = custom_title.strip() or pdf_title or path.stem
    return _build_parsed_paper(all_blocks, title)


def parse_plain_text(raw_text: str, custom_title: str = "") -> ParsedPaper:
    """將貼上的純文字依空行切分段落與章節，並編上 P1, P2...。"""
    chunks = re.split(r"\n\s*\n+", raw_text.strip())
    blocks = [_clean_block_text(c) for c in chunks if c.strip()]
    title = custom_title.strip() or "未命名論文（純文字）"
    return _build_parsed_paper(blocks, title)
