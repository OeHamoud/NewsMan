# NewsMan

A simple CLI app that fetches cybersecurity news from RSS feeds and summarises today's articles using DeepSeek.


## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Add your DeepSeek API key to `.env`:

```
DEEPSEEK_API_KEY=your_key_here
```

## Usage

```bash
./main.py                                    # show help
./main.py add <rss_url>                      # add a feed
./main.py remove <feed_id_or_url>            # remove a feed
./main.py list                               # list feeds
./main.py settings                           # customise summary style, length, language
./main.py settings --show                    # view current settings
./main.py resume                             # fetch today's news and summarise
```

## Database

Data is stored in `newsman.db` (SQLite): feeds, settings, articles, runs, summaries and logs.


## QUICK NOTE
NewsMan is a dependency for a bigger & upcoming project

It is still being improved with more functionalities

Any contributions are Welcome
