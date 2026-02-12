#!/usr/bin/env python3
"""
Reddit Discussion Trends — Track trending topics across subreddits.

A personal, read-only research tool for academic coursework on online
discourse analysis. Uses PRAW (Python Reddit API Wrapper) with OAuth2
script-type authentication.

Usage:
    python trends.py --days 7
    python trends.py --subreddits worldnews,science --days 3
    python trends.py --days 7 --output results.csv
"""

import argparse
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import praw
import yaml
from tabulate import tabulate

# Common English stop words to exclude from topic extraction
_STOP_WORDS = {
    'will', 'be', 'the', 'a', 'an', 'is', 'are', 'was', 'were', 'do', 'does',
    'did', 'has', 'have', 'had', 'can', 'could', 'would', 'should', 'may',
    'might', 'shall', 'to', 'of', 'in', 'for', 'on', 'at', 'by', 'or', 'and',
    'if', 'it', 'its', 'this', 'that', 'with', 'from', 'as', 'not', 'but',
    'what', 'which', 'who', 'when', 'where', 'how', 'than', 'before', 'after',
    'just', 'about', 'over', 'up', 'out', 'so', 'no', 'more', 'some', 'into',
    'new', 'they', 'he', 'she', 'we', 'you', 'my', 'our', 'your', 'their',
    'his', 'her', 'all', 'any', 'each', 'been', 'being', 'get', 'got', 'much',
    'also', 'back', 'first', 'last', 'like', 'make', 'made', 'many', 'most',
    'now', 'one', 'only', 'other', 'own', 'said', 'say', 'says', 'still',
    'take', 'tell', 'them', 'then', 'there', 'these', 'those', 'through',
    'time', 'two', 'very', 'well', 'why', 'here', 'even', 'way', 'too',
    'going', 'think', 'know', 'want', 'see', 'look', 'come', 'people',
    'year', 'years', 'day', 'days', 'week', 'month', 'ago', 'per', 'via',
}

DB_PATH = Path(__file__).parent / "dedup.db"


def load_config(config_path="config.yaml"):
    """Load configuration from YAML file."""
    path = Path(config_path)
    if not path.exists():
        print(f"Error: Config file '{config_path}' not found.")
        print("Copy config.example.yaml to config.yaml and fill in your credentials.")
        sys.exit(1)

    with open(path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def init_reddit(config):
    """Initialize PRAW Reddit client (read-only)."""
    reddit_cfg = config['reddit']
    client_id = reddit_cfg.get('client_id', '')
    client_secret = reddit_cfg.get('client_secret', '')

    if not client_id or not client_secret:
        print("Error: Reddit API credentials not configured.")
        print("Edit config.yaml with your client_id and client_secret.")
        sys.exit(1)

    return praw.Reddit(
        client_id=client_id,
        client_secret=client_secret,
        user_agent=reddit_cfg.get('user_agent', 'DiscussionTrends/1.0'),
    )


def init_dedup_db():
    """Initialize SQLite database for post ID deduplication."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS seen_posts (
            post_id TEXT PRIMARY KEY,
            subreddit TEXT,
            seen_at TEXT
        )
    """)
    conn.commit()
    return conn


def is_duplicate(conn, post_id):
    """Check if we've already processed this post."""
    row = conn.execute(
        "SELECT 1 FROM seen_posts WHERE post_id = ?", (post_id,)
    ).fetchone()
    return row is not None


def mark_seen(conn, post_id, subreddit):
    """Record a post ID to avoid processing it again."""
    conn.execute(
        "INSERT OR IGNORE INTO seen_posts (post_id, subreddit, seen_at) VALUES (?, ?, ?)",
        (post_id, subreddit, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()


def extract_keywords(title):
    """Extract meaningful keywords from a post title."""
    cleaned = re.sub(r'[^\w\s]', ' ', title)
    words = [
        w.lower() for w in cleaned.split()
        if w.lower() not in _STOP_WORDS and len(w) > 2
    ]
    return words


def get_subreddit_list(config, override=None):
    """Get flat list of subreddit names from config or override."""
    if override:
        return [s.strip() for s in override.split(',')]

    subs = []
    for category_subs in config.get('subreddits', {}).values():
        if isinstance(category_subs, list):
            subs.extend(category_subs)
    return subs


def fetch_posts(reddit, subreddit_name, time_filter, max_posts):
    """Fetch posts from a subreddit using the search/listing API."""
    try:
        subreddit = reddit.subreddit(subreddit_name)
        posts = []
        for post in subreddit.hot(limit=max_posts):
            posts.append({
                'id': post.id,
                'title': post.title,
                'score': post.score,
                'num_comments': post.num_comments,
                'created_utc': datetime.fromtimestamp(
                    post.created_utc, tz=timezone.utc
                ),
                'subreddit': subreddit_name,
            })
        return posts
    except Exception as e:
        print(f"  Warning: Failed to fetch r/{subreddit_name}: {e}")
        return []


def analyze_trends(all_posts, top_n=20):
    """Count keyword frequency across all post titles."""
    keyword_counter = Counter()
    subreddit_counter = Counter()
    total_score = 0
    total_comments = 0

    for post in all_posts:
        keywords = extract_keywords(post['title'])
        keyword_counter.update(keywords)
        subreddit_counter[post['subreddit']] += 1
        total_score += post['score']
        total_comments += post['num_comments']

    return {
        'top_keywords': keyword_counter.most_common(top_n),
        'posts_per_subreddit': subreddit_counter.most_common(),
        'total_posts': len(all_posts),
        'total_score': total_score,
        'total_comments': total_comments,
    }


def print_results(trends):
    """Print trend analysis results as formatted tables."""
    print()
    print("=" * 60)
    print("  Reddit Discussion Trends — Summary")
    print("=" * 60)
    print(f"  Total posts analyzed: {trends['total_posts']}")
    print(f"  Total score: {trends['total_score']:,}")
    print(f"  Total comments: {trends['total_comments']:,}")
    print()

    # Top keywords
    print("Top Trending Keywords:")
    kw_data = [
        [rank, kw, count]
        for rank, (kw, count) in enumerate(trends['top_keywords'], 1)
    ]
    print(tabulate(kw_data, headers=["#", "Keyword", "Mentions"], tablefmt="simple"))
    print()

    # Posts per subreddit
    print("Posts per Subreddit:")
    sub_data = [[sub, count] for sub, count in trends['posts_per_subreddit']]
    print(tabulate(sub_data, headers=["Subreddit", "Posts"], tablefmt="simple"))
    print()


def save_csv(trends, output_path):
    """Save keyword trends to a CSV file."""
    import csv
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['rank', 'keyword', 'mentions'])
        for rank, (kw, count) in enumerate(trends['top_keywords'], 1):
            writer.writerow([rank, kw, count])
    print(f"Results saved to {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Track trending discussion topics across Reddit subreddits."
    )
    parser.add_argument(
        '--config', default='config.yaml',
        help='Path to config file (default: config.yaml)',
    )
    parser.add_argument(
        '--days', type=int, default=7,
        help='Number of days to look back (default: 7)',
    )
    parser.add_argument(
        '--subreddits', type=str, default=None,
        help='Comma-separated list of subreddits (overrides config)',
    )
    parser.add_argument(
        '--top', type=int, default=20,
        help='Number of top keywords to show (default: 20)',
    )
    parser.add_argument(
        '--output', type=str, default=None,
        help='Save results to CSV file',
    )
    args = parser.parse_args()

    # Load config and initialize
    config = load_config(args.config)
    reddit = init_reddit(config)
    dedup_db = init_dedup_db()

    subreddits = get_subreddit_list(config, args.subreddits)
    search_cfg = config.get('search', {})
    time_filter = search_cfg.get('time_filter', 'week')
    max_posts = search_cfg.get('max_posts_per_sub', 50)

    print(f"Fetching posts from {len(subreddits)} subreddits...")
    print(f"Time window: last {args.days} days")
    print()

    # Fetch posts from all subreddits
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    all_posts = []

    for sub_name in subreddits:
        print(f"  Fetching r/{sub_name}...", end=" ", flush=True)
        posts = fetch_posts(reddit, sub_name, time_filter, max_posts)

        # Filter by date and deduplicate
        new_count = 0
        for post in posts:
            if post['created_utc'] < cutoff:
                continue
            if is_duplicate(dedup_db, post['id']):
                continue
            mark_seen(dedup_db, post['id'], sub_name)
            all_posts.append(post)
            new_count += 1

        print(f"{new_count} new posts (of {len(posts)} fetched)")

    dedup_db.close()

    if not all_posts:
        print("\nNo new posts found in the specified time window.")
        return

    # Analyze and display results
    trends = analyze_trends(all_posts, top_n=args.top)
    print_results(trends)

    if args.output:
        save_csv(trends, args.output)


if __name__ == '__main__':
    main()
