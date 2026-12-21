import argparse
import sys

from . import db
from .config import DEFAULT_SETTINGS, LENGTH_DESCRIPTIONS, STYLE_DESCRIPTIONS
from .feeds import clean_text, fetch_feed
from .summariser import run_resume


def cmd_add(args):
    conn = db.connect()
    added = 0
    for raw_url in args.urls:
        url = raw_url.strip()
        if not url.startswith(("http://", "https://")):
            print(f"Invalid URL (must start with http:// or https://): {url}", file=sys.stderr)
            continue
        existing = db.find_feed_by_url(conn, url)
        if existing:
            print(f"Feed already exists (#{existing['id']}): {url}")
            continue
        title = None
        try:
            parsed = fetch_feed(url)
            title = clean_text(parsed.feed.get("title") or "") or None
            if not parsed.entries:
                print(f"Warning: feed has no entries right now: {url}", file=sys.stderr)
        except Exception as exc:
            print(f"Warning: could not fetch feed ({exc}); adding anyway.", file=sys.stderr)
        feed_id = db.add_feed(conn, url, title)
        added += 1
        print(f"Added feed #{feed_id}: {title or url}")
    if added:
        db.log(conn, f"Added {added} feed(s)")
    return 0


def cmd_remove(args):
    conn = db.connect()
    row = db.find_feed(conn, args.target.strip())
    if not row:
        print(f"Feed not found: {args.target}", file=sys.stderr)
        return 1
    db.remove_feed(conn, row["id"])
    db.log(conn, f"Removed feed #{row['id']}: {row['url']}")
    print(f"Removed feed #{row['id']}: {row['title'] or row['url']}")
    return 0


def cmd_list(args):
    conn = db.connect()
    feeds = db.get_feeds(conn)
    if not feeds:
        print("No feeds configured. Add one with: ./main.py add <rss_url>")
        return 0
    for feed in feeds:
        print(f"#{feed['id']}  {feed['title'] or '(untitled)'}  <{feed['url']}>")
    return 0


def prompt_choice(label, options, current):
    options_list = list(options)
    print(f"\n{label}:")
    for index, option in enumerate(options_list, start=1):
        print(f"  {index}) {option}")
    while True:
        raw = input(f"Choose {label.lower()} (default {current}): ").strip().lower()
        if not raw:
            return current
        if raw.isdigit() and 1 <= int(raw) <= len(options_list):
            return options_list[int(raw) - 1]
        if raw in options_list:
            return raw
        print(f"Please enter a number 1-{len(options_list)} or one of: {', '.join(options_list)}")


def prompt_positive_int(label, current):
    while True:
        raw = input(f"{label} (default {current}): ").strip()
        if not raw:
            return str(current)
        if raw.isdigit() and int(raw) > 0:
            return str(int(raw))
        print("Please enter a positive whole number.")


def cmd_settings(args):
    conn = db.connect()
    current = db.get_settings(conn)
    if args.show:
        for key in DEFAULT_SETTINGS:
            print(f"{key}: {current.get(key, '')}")
        return 0

    print("Customise how ./main.py resume summarises the news. Press Enter to keep defaults.")
    style = prompt_choice("Style", STYLE_DESCRIPTIONS.keys(), current["style"])
    length = prompt_choice("Length", LENGTH_DESCRIPTIONS.keys(), current["length"])
    language = input(f"\nOutput language (default {current['language']}): ").strip() or current["language"]
    max_articles = prompt_positive_int("Max articles per feed", current["max_articles_per_feed"])
    print("\nExtra instructions for the LLM (default: none). Enter '-' to clear.")
    raw_instructions = input(f"Instructions (default: {current['instructions'] or 'none'}): ").strip()
    if raw_instructions == "-":
        instructions = ""
    elif not raw_instructions:
        instructions = current["instructions"]
    else:
        instructions = raw_instructions

    db.save_settings(
        conn,
        {
            "style": style,
            "length": length,
            "language": language,
            "max_articles_per_feed": max_articles,
            "instructions": instructions,
        },
    )
    print("\nSettings saved.")
    return 0


def cmd_resume(args):
    conn = db.connect()
    try:
        result = run_resume(conn)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if result["summary"] is None:
        print("No new articles published today in the configured feeds.")
        return 0
    print(result["summary"])
    print(f"\n---\nSaved summary run #{result['run_id']} ({result['article_count']} articles)")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="NewsMan - fetch RSS feeds and summarise today's news with an LLM.",
    )
    subparsers = parser.add_subparsers(dest="command")

    add_parser = subparsers.add_parser("add", help="add one or more RSS feed URLs")
    add_parser.add_argument("urls", nargs="+", metavar="URL", help="RSS or Atom feed URL(s)")
    add_parser.set_defaults(func=cmd_add)

    remove_parser = subparsers.add_parser("remove", help="remove an RSS feed by ID or URL")
    remove_parser.add_argument("target", metavar="ID_OR_URL", help="feed ID (from list) or feed URL")
    remove_parser.set_defaults(func=cmd_remove)

    list_parser = subparsers.add_parser("list", help="list configured RSS feeds")
    list_parser.set_defaults(func=cmd_list)

    settings_parser = subparsers.add_parser(
        "settings", help="customise summary style, length, language and instructions"
    )
    settings_parser.add_argument(
        "--show", action="store_true", help="show current settings without changing them"
    )
    settings_parser.set_defaults(func=cmd_settings)

    resume_parser = subparsers.add_parser(
        "resume", help="fetch today's articles and generate a Markdown summary"
    )
    resume_parser.set_defaults(func=cmd_resume)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    return args.func(args)
