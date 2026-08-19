"""Gemini API 클라이언트 — REST(generateContent)를 httpx로 직접 호출한다.

SDK 대신 REST를 쓰는 이유: contents(대화 히스토리)가 그대로 JSON 직렬화 가능해
무상태 서버(히스토리를 클라이언트에 왕복)와 궁합이 좋고, 의존성이 httpx 하나로 끝난다.
rate limit(429)·과부하(503)는 backoff 재시도만 기본 탑재.
"""

import time

import httpx

from api import config

_MAX_RETRIES = 3


class GeminiAPIError(Exception):
    pass


def _strip_unsupported(schema: dict) -> dict:
    """input_schema(JSON Schema)를 Gemini functionDeclarations parameters로 변환.

    Gemini는 OpenAPI 스키마의 부분집합만 받는다 — additionalProperties 등은 제거.
    """
    out = {}
    for key, value in schema.items():
        if key == "additionalProperties":
            continue
        if key == "properties":
            out[key] = {name: _strip_unsupported(sub) for name, sub in value.items()}
        elif isinstance(value, dict):
            out[key] = _strip_unsupported(value)
        else:
            out[key] = value
    return out


def to_function_declarations(tool_definitions: list[dict]) -> list[dict]:
    """공통 도구 정의({name, description, input_schema})를 Gemini 형식으로 변환한다."""
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "parameters": _strip_unsupported(t["input_schema"]),
        }
        for t in tool_definitions
    ]


class GeminiClient:
    def __init__(self, api_key: str | None = None):
        self._http = httpx.Client(  # 커넥션 재사용 — TCP/TLS를 매번 새로 열지 않는다
            base_url=config.GEMINI_API_BASE,
            headers={"x-goog-api-key": api_key or config.gemini_api_key()},
            timeout=120.0,
        )

    def generate(
        self,
        contents: list[dict],
        system: str,
        function_declarations: list[dict],
        max_tokens: int = config.MAX_TOKENS,
    ) -> dict:
        body: dict = {
            "contents": contents,
            "systemInstruction": {"parts": [{"text": system}]},
            "generationConfig": {"maxOutputTokens": max_tokens},
        }
        if function_declarations:
            body["tools"] = [{"functionDeclarations": function_declarations}]

        path = f"/models/{config.model_id()}:generateContent"
        for attempt in range(_MAX_RETRIES + 1):
            resp = self._http.post(path, json=body)
            # 429(쿼터)·503(과부하)은 일시적 — Retry-After 또는 지수 backoff 후 재시도
            if resp.status_code in (429, 503) and attempt < _MAX_RETRIES:
                time.sleep(float(resp.headers.get("Retry-After", 2**attempt)) + 0.1)
                continue
            if resp.is_error:
                raise GeminiAPIError(f"POST {path} -> {resp.status_code}: {resp.text[:300]}")
            return resp.json()
        raise GeminiAPIError(f"POST {path}: rate limit 재시도 소진")
