"""Grounding rules, prompt and citation check (same as the D31 lesson). Pure logic."""

RULES = """Answer only from the numbered sources.
Cite every claim with its source number, like [2].
If the sources don't contain the answer, set found to false and leave citations empty.
Don't use outside knowledge, even if you know the answer."""

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "found": {"type": "BOOLEAN"},
        "answer": {"type": "STRING"},
        "citations": {"type": "ARRAY", "items": {"type": "INTEGER"}},
    },
    "required": ["found", "answer", "citations"],
}


def build_prompt(question, chunks):
    parts = [f"[{n}] {c['title']}\n{c['text']}" for n, c in enumerate(chunks, start=1)]
    return "Sources:\n\n" + "\n\n".join(parts) + f"\n\nQuestion: {question}"


def check_result(result, chunks):
    """Keep only citation numbers that exist. No valid citation means not found."""
    valid = []
    for n in result.get("citations") or []:
        if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(chunks) and n not in valid:
            valid.append(n)
    found = bool(result.get("found")) and len(valid) > 0
    if not found:
        return {"found": False, "answer": "", "sources": []}
    return {
        "found": True,
        "answer": result.get("answer", ""),
        "sources": [{"n": n, "title": chunks[n - 1]["title"], "url": chunks[n - 1]["url"]} for n in valid],
    }
