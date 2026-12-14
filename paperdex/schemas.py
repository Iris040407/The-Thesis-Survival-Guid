"""Pydantic 資料模型定義。"""

from pydantic import BaseModel, Field


class Paragraph(BaseModel):
    """論文中的單一段落。"""

    id: str = Field(..., description="固定段落編號，例如 P1、P2")
    section: str = Field(..., description="所屬章節名稱")
    text: str = Field(..., description="英文原文內容")


class ParsedPaper(BaseModel):
    """解析後的論文結構。"""

    paper_id: str = Field(..., description="論文唯一識別碼（用於快取檔名）")
    title: str = Field(..., description="論文標題")
    sections: list[str] = Field(default_factory=list, description="章節名稱清單（依出現順序）")
    paragraphs: list[Paragraph] = Field(default_factory=list, description="所有段落清單")


class GlossaryTerm(BaseModel):
    """術語表項目。"""

    term: str = Field(..., description="英文專有名詞")
    translation: str = Field(..., description="繁體中文譯名")
    explanation: str = Field(default="", description="簡短解釋")


class TranslatedParagraph(BaseModel):
    """單一段落的翻譯結果。"""

    id: str = Field(..., description="對應的段落編號，例如 P1")
    zh_tw: str = Field(..., description="繁體中文翻譯")


class SectionTranslationResponse(BaseModel):
    """AI 回傳的章節翻譯與新術語 JSON 格式。"""

    translations: list[TranslatedParagraph] = Field(
        default_factory=list, description="各段落的繁體中文翻譯"
    )
    new_terms: list[GlossaryTerm] = Field(
        default_factory=list, description="本節出現的新專有名詞術語"
    )
