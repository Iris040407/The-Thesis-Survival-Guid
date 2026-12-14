"""Groq API 呼叫封裝：包含 JSON 驗證重試與流量限制等待。"""

import json
import re
import time
from typing import Callable, Type, TypeVar

from groq import Groq, RateLimitError
from pydantic import BaseModel, ValidationError

from paperdex.config import get_groq_api_key, get_groq_model

T = TypeVar("T", bound=BaseModel)


def _extract_json_text(raw: str) -> str:
    """移除模型可能多加的 ```json ... ``` 標記。"""
    text = raw.strip()
    match = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL)
    if match:
        return match.group(1).strip()
    return text


def _get_wait_seconds(err: Exception, attempt: int) -> int:
    """從錯誤訊息或重試次數計算需要等待的秒數。"""
    msg = str(err)
    match = re.search(r"try again in\s+(\d+(?:\.\d+)?)s", msg, flags=re.IGNORECASE)
    if match:
        return max(2, int(float(match.group(1))) + 1)
    return 5 * (2**attempt)


def call_groq_json(
    system_prompt: str,
    user_prompt: str,
    schema_cls: Type[T],
    progress_cb: Callable[[str], None] | None = None,
    max_retries: int = 2,
    max_rate_limit_waits: int = 4,
) -> T:
    """呼叫 Groq API 並用 Pydantic 驗證回傳 JSON。

    - Pydantic / JSON 驗證失敗最多重試 max_retries 次（預設 2 次）。
    - 遇到 429 流量限制會等待後重試，並透過 progress_cb 回報進度。
    """
    api_key = get_groq_api_key()
    if not api_key:
        raise ValueError("找不到 GROQ_API_KEY 環境變數，請先設定後再執行。")

    client = Groq(api_key=api_key)
    model = get_groq_model()

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    last_error: Exception | None = None
    for validation_attempt in range(max_retries + 1):
        rate_waits = 0
        while True:
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=0.1,
                    response_format={"type": "json_object"},
                )
                raw_content = response.choices[0].message.content or "{}"
                cleaned = _extract_json_text(raw_content)
                return schema_cls.model_validate_json(cleaned)
            except RateLimitError as err:
                if rate_waits >= max_rate_limit_waits:
                    raise RuntimeError(f"Groq API 流量限制重試次數過多：{err}") from err
                wait_sec = _get_wait_seconds(err, rate_waits)
                rate_waits += 1
                if progress_cb:
                    progress_cb(f"⏳ 遇到 Groq 流量限制，等待 {wait_sec} 秒後重試（第 {rate_waits} 次）...")
                time.sleep(wait_sec)
            except (ValidationError, json.JSONDecodeError) as err:
                last_error = err
                if validation_attempt < max_retries:
                    if progress_cb:
                        progress_cb(
                            f"⚠️ AI 回傳格式驗證失敗，正在重試（{validation_attempt + 1}/{max_retries}）..."
                        )
                    messages.append({"role": "assistant", "content": raw_content})
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                f"你的 JSON 格式或欄位有誤：{err}\n"
                                "請修正後只回傳合法的 JSON，不要加任何說明文字。"
                            ),
                        }
                    )
                break

    raise RuntimeError(f"AI 回傳 JSON 驗證失敗（已重試 {max_retries} 次）：{last_error}")
