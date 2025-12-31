from __future__ import annotations

from openai import OpenAI


def summarize_paper(
    api_key: str,
    model: str,
    prompt: str,
    title: str,
    url: str,
    content: str,
) -> str:
    client = OpenAI(api_key=api_key)

    # Responses API is the recommended modern interface. :contentReference[oaicite:3]{index=3}
    resp = client.responses.create(
        model=model,
        input=[
            {
                "role": "system",
                "content": [{"type": "text", "text": prompt}],
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"TITLE: {title}\nURL: {url}\n\nCONTENT:\n{content}"}
                ],
            },
        ],
    )

    # safest extraction
    parts = []
    for out in resp.output:
        if out.type == "message":
            for c in out.content:
                if c.type == "output_text":
                    parts.append(c.text)
    return "\n".join(parts).strip()

