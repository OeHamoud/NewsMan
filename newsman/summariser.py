import sys
from datetime import datetime

from . import db
from .config import get_llm_config
from .feeds import clean_text, collect_feed_articles, fetch_feed
from .llm import summarise


def run_resume(conn):
    settings = db.get_settings(conn)
    run_id = db.start_run(conn, settings)
    db.log(conn, "Resume run started", run_id=run_id)

    try:
        feeds = db.get_feeds(conn)
        if not feeds:
            raise RuntimeError("No feeds configured. Add one with: ./main.py add <rss_url>")

        today = datetime.now().astimezone().date()
        max_per_feed = int(settings["max_articles_per_feed"])
        selected = []
        seen_urls = set()

        for feed in feeds:
            try:
                parsed = fetch_feed(feed["url"])
            except Exception as exc:
                db.log(conn, f"Failed to fetch feed {feed['url']}: {exc}", "ERROR", run_id)
                print(f"Warning: failed to fetch {feed['url']}: {exc}", file=sys.stderr)
                continue

            source_title = (
                feed["title"] or clean_text(parsed.feed.get("title") or "") or feed["url"]
            )
            if not feed["title"] and parsed.feed.get("title"):
                db.update_feed_title(conn, feed["id"], source_title)

            selected.extend(
                collect_feed_articles(
                    conn,
                    feed,
                    source_title,
                    parsed,
                    today,
                    max_per_feed,
                    seen_urls,
                    run_id,
                )
            )

        if not selected:
            db.log(conn, "No new articles from today", run_id=run_id)
            db.finish_run(conn, run_id, "completed", article_count=0)
            return {"run_id": run_id, "summary": None, "article_count": 0}

        config = get_llm_config()
        if not config["api_key"]:
            raise RuntimeError("DEEPSEEK_API_KEY is not set. Add it to the .env file.")

        db.set_run_model(conn, run_id, config["model"])
        db.log(conn, f"Summarising {len(selected)} article(s) with {config['model']}", run_id=run_id)

        result = summarise(
            config["api_key"],
            config["base_url"],
            config["model"],
            settings,
            selected,
        )

        db.save_summary(conn, run_id, result["content"])
        db.link_run_articles(conn, run_id, [article["id"] for article in selected])
        db.finish_run(
            conn,
            run_id,
            "completed",
            article_count=len(selected),
            prompt_tokens=result["prompt_tokens"],
            completion_tokens=result["completion_tokens"],
        )
        db.log(conn, f"Summary saved ({len(selected)} articles)", run_id=run_id)
        return {"run_id": run_id, "summary": result["content"], "article_count": len(selected)}
    except Exception as exc:
        db.log(conn, f"Resume run failed: {exc}", "ERROR", run_id)
        db.finish_run(conn, run_id, "failed", error=str(exc))
        raise
