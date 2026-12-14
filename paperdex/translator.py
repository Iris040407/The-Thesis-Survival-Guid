"""章節翻譯、檔案快取、段落編號對齊重試與術語表管理。"""

import json
from pathlib import Path
from typing import Callable

from paperdex.config import get_cache_dir
from paperdex.llm import call_groq_json
from paperdex.schemas import (
    GlossaryTerm,
    Paragraph,
    ParsedPaper,
    SectionTranslationResponse,
)


def _cache_file(paper_id: str) -> Path:
    return get_cache_dir() / f"{paper_id}.json"


def load_cache(paper: ParsedPaper) -> dict:
    """讀取該論文的翻譯與術語快取；若無快取則回傳初始結構。"""
    path = _cache_file(paper.paper_id)
    if path.exists():
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            return {
                "paper_id": paper.paper_id,
                "title": data.get("title", paper.title),
                "translations": data.get("translations", {}),
                "translated_sections": data.get("translated_sections", []),
                "glossary": data.get("glossary", []),
            }
        except (json.JSONDecodeError, OSError):
            pass

    return {
        "paper_id": paper.paper_id,
        "title": paper.title,
        "translations": {},
        "translated_sections": [],
        "glossary": [],
    }


def save_cache(paper_id: str, cache: dict) -> None:
    """將翻譯結果與術語表寫入快取檔案，重啟後不用重翻。"""
    path = _cache_file(paper_id)
    with path.open("w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def _build_translation_prompts(
    paragraphs: list[Paragraph], glossary: list[dict]
) -> tuple[str, str]:
    """建立翻譯與術語抽取的系統與使用者提示詞。"""
    system_prompt = (
        "你是專業的學術論文翻譯助手。請將英文論文段落精準翻譯成流暢的繁體中文。\n"
        "重要規則：\n"
        "1. 必須嚴格保留每個段落的編號（例如 P1、P2），不可合併、跳過或改寫編號。\n"
        "2. 不可自行補充或猜測原文沒有的內容。\n"
        "3. 若術語表中已有該英文專有名詞，翻譯時必須沿用術語表指定的中文譯名。\n"
        "4. 只從本節段落中挑選重要的新專有名詞加入 new_terms（英文、繁中譯名、簡短解釋），"
        "已存在於現有術語表的詞不需重複加入。\n"
        "5. 請只回傳符合以下 JSON 結構的物件：\n"
        '{"translations": [{"id": "P1", "zh_tw": "..."}], '
        '"new_terms": [{"term": "...", "translation": "...", "explanation": "..."}]}'
    )

    glossary_lines = []
    for item in glossary:
        term = item.get("term", "").strip()
        trans = item.get("translation", "").strip()
        if term and trans:
            glossary_lines.append(f"- {term} -> {trans}")
    glossary_text = "\n".join(glossary_lines) if glossary_lines else "（目前無術語）"

    para_text = "\n\n".join(f"[{p.id}] {p.text}" for p in paragraphs)
    user_prompt = (
        f"【現有術語表（請務必沿用）】\n{glossary_text}\n\n"
        f"【待翻譯段落】\n{para_text}"
    )
    return system_prompt, user_prompt


def translate_section(
    paper: ParsedPaper,
    section_name: str,
    cache: dict,
    progress_cb: Callable[[str], None] | None = None,
) -> tuple[dict, bool]:
    """翻譯指定章節並寫入快取。回傳 (更新後的 cache, 是否使用了快取)。"""
    section_paras = [p for p in paper.paragraphs if p.section == section_name]
    if not section_paras:
        return cache, True

    translations: dict[str, str] = cache.setdefault("translations", {})
    translated_sections: list[str] = cache.setdefault("translated_sections", [])
    glossary: list[dict] = cache.setdefault("glossary", [])

    # 檢查是否已經完整翻譯過
    missing = [p for p in section_paras if not translations.get(p.id, "").strip()]
    if not missing and section_name in translated_sections:
        if progress_cb:
            progress_cb(f"✅ 「{section_name}」已有快取，直接載入（不重翻）。")
        return cache, True

    # 最多補翻 2 次缺漏段落
    for retry in range(3):
        if not missing:
            break
        if progress_cb:
            if retry == 0:
                progress_cb(f"🔄 正在翻譯「{section_name}」（共 {len(missing)} 段）...")
            else:
                missing_ids = ", ".join(p.id for p in missing)
                progress_cb(f"🔁 補翻缺漏段落（{missing_ids}），第 {retry} 次重試...")

        sys_prompt, usr_prompt = _build_translation_prompts(missing, glossary)
        result = call_groq_json(
            sys_prompt,
            usr_prompt,
            SectionTranslationResponse,
            progress_cb=progress_cb,
            max_retries=2,
        )

        expected_ids = {p.id for p in missing}
        for item in result.translations:
            if item.id in expected_ids and item.zh_tw.strip():
                translations[item.id] = item.zh_tw.strip()

        # 合併新術語（不覆蓋使用者既有術語）
        existing_terms = {g["term"].strip().lower() for g in glossary if g.get("term")}
        for t in result.new_terms:
            key = t.term.strip().lower()
            if key and key not in existing_terms and t.translation.strip():
                glossary.append(
                    GlossaryTerm(
                        term=t.term.strip(),
                        translation=t.translation.strip(),
                        explanation=t.explanation.strip(),
                    ).model_dump()
                )
                existing_terms.add(key)

        missing = [p for p in section_paras if not translations.get(p.id, "").strip()]

    if not missing and section_name not in translated_sections:
        translated_sections.append(section_name)

    save_cache(paper.paper_id, cache)

    if missing:
        missing_ids = ", ".join(p.id for p in missing)
        if progress_cb:
            progress_cb(f"⚠️ 「{section_name}」翻譯完成，但仍有段落未對齊：{missing_ids}")
    else:
        if progress_cb:
            progress_cb(f"✅ 「{section_name}」翻譯完成並已存入快取！")

    return cache, False


def save_glossary_edits(paper_id: str, cache: dict, rows: list[list[str]]) -> dict:
    """儲存使用者編輯後的術語表並寫入快取。"""
    new_glossary = []
    for row in rows:
        if len(row) < 2:
            continue
        term = str(row[0]).strip()
        trans = str(row[1]).strip()
        expl = str(row[2]).strip() if len(row) > 2 else ""
        if term and trans:
            new_glossary.append(
                GlossaryTerm(term=term, translation=trans, explanation=expl).model_dump()
            )
    cache["glossary"] = new_glossary
    save_cache(paper_id, cache)
    return cache
