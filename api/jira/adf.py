"""ADF(Atlassian Document Format) → 평문 변환 — Jira 본문·댓글이 이 형식이다.

핵심 노드 타입만 지원: 문단·헤딩·리스트·코드·인용·표·멘션·링크 카드.
모르는 노드는 하위 텍스트만 이어 붙인다 (조회용이므로 서식 손실 허용).
"""


def adf_to_text(node) -> str:
    """ADF 노드(dict) 또는 노드 리스트를 평문으로 변환한다."""
    if node is None:
        return ""
    if isinstance(node, list):
        return "".join(adf_to_text(n) for n in node)
    if isinstance(node, str):
        return node

    ntype = node.get("type", "")
    attrs = node.get("attrs") or {}

    # 인라인 노드
    if ntype == "text":
        return node.get("text", "")
    if ntype == "hardBreak":
        return "\n"
    if ntype == "mention":
        return attrs.get("text", "")
    if ntype == "emoji":
        return attrs.get("shortName", "")
    if ntype in ("inlineCard", "blockCard", "embedCard"):
        return attrs.get("url", "")
    if ntype == "date":
        return attrs.get("timestamp", "")

    inner = adf_to_text(node.get("content"))

    # 블록 노드
    if ntype == "paragraph":
        return f"{inner}\n"
    if ntype == "heading":
        return f"{'#' * int(attrs.get('level', 1))} {inner}\n"
    if ntype == "blockquote":
        return "".join(f"> {line}\n" for line in inner.strip().splitlines())
    if ntype == "codeBlock":
        return f"```{attrs.get('language', '')}\n{inner}\n```\n"
    if ntype in ("bulletList", "orderedList"):
        return inner
    if ntype == "listItem":
        return f"- {inner.strip()}\n"
    if ntype == "rule":
        return "---\n"
    if ntype == "table":
        return inner
    if ntype == "tableRow":
        return f"| {inner.rstrip(' |')}\n" if inner else ""
    if ntype in ("tableCell", "tableHeader"):
        return f"{inner.strip()} | "
    if ntype in ("media", "mediaSingle", "mediaGroup"):
        return f"[media {attrs.get('id', '')}]".rstrip() + "\n" if ntype == "mediaSingle" else ""

    return inner
