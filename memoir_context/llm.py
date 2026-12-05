import json
import os
import urllib.error
import urllib.request


class LLMNotConfigured(RuntimeError):
    """Raised when no compatible LLM endpoint has been configured."""


class LLMError(RuntimeError):
    """Raised when the configured LLM endpoint returns an unusable response."""


def answer_with_context(prompt: str) -> str:
    api_key = os.environ.get("MEMOIR_LLM_API_KEY")
    base_url = os.environ.get("MEMOIR_LLM_BASE_URL", "https://api.openai.com/v1")
    model = os.environ.get("MEMOIR_LLM_MODEL", "gpt-4o-mini")
    if not api_key:
        raise LLMNotConfigured(
            "未配置 MEMOIR_LLM_API_KEY；可先调用 /v1/context 做离线上下文检查"
        )

    request_body = json.dumps(
        {
            "model": model,
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": "你只依据提供的回忆证据回答，不编造事实。",
                },
                {"role": "user", "content": prompt},
            ],
        },
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=request_body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise LLMError(f"LLM 返回 HTTP {error.code}: {detail}") from error
    except urllib.error.URLError as error:
        raise LLMError(f"无法连接 LLM 服务: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise LLMError("LLM 返回了非 JSON 响应") from error

    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise LLMError("LLM 响应缺少 choices[0].message.content") from error
    if not isinstance(content, str) or not content.strip():
        raise LLMError("LLM 返回了空答案")
    return content.strip()
