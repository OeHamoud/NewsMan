from openai import OpenAI

from .config import LENGTH_DESCRIPTIONS, STYLE_DESCRIPTIONS


def build_system_prompt(settings):
    style = settings["style"]
    length = settings["length"]
    style_desc = STYLE_DESCRIPTIONS.get(style, style)
    length_desc = LENGTH_DESCRIPTIONS.get(length, length)
    instructions = settings["instructions"].strip() or "None"
    return (
        "You are an expert cybersecurity news summariser. "
        "Summarise the supplied news articles from today.\n"
        f"- Output language: {settings['language']}\n"
        f"- Style: {style} ({style_desc})\n"
        f"- Length: {length} ({length_desc})\n"
        f"- Extra instructions: {instructions}\n\n"
        "Write the result in Markdown. Start with a short overview, then group the "
        "key stories by theme or source. Always include each story's source link as "
        "a Markdown link. Only use facts from the provided articles and do not invent "
        "information."
    )


def build_articles_prompt(articles):
    blocks = []
    for index, article in enumerate(articles, start=1):
        blocks.append(
            f"## Article {index}\n"
            f"Title: {article['title']}\n"
            f"Source: {article['source']}\n"
            f"URL: {article['url']}\n"
            f"Published: {article['published']}\n"
            f"Content: {article['content'] or '(no description)'}"
        )
    return "\n\n".join(blocks)


def summarise(api_key, base_url, model, settings, articles):
    client = OpenAI(api_key=api_key, base_url=base_url)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": build_system_prompt(settings)},
            {"role": "user", "content": build_articles_prompt(articles)},
        ],
        temperature=0.3,
    )
    content = (response.choices[0].message.content or "").strip()
    if not content:
        raise RuntimeError("The LLM returned an empty summary.")
    usage = response.usage
    return {
        "content": content,
        "prompt_tokens": getattr(usage, "prompt_tokens", None) if usage else None,
        "completion_tokens": getattr(usage, "completion_tokens", None) if usage else None,
    }
