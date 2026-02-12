# Reddit Discussion Trends

A personal, read-only research tool that tracks trending discussion topics across Reddit subreddits for academic coursework on online discourse analysis.

## What This Tool Does

- Searches public posts across a curated set of subreddits using Reddit's search API
- Reads post titles and metadata (score, comment count, timestamp)
- Counts topic frequency to identify what subjects are being discussed most
- Outputs simple summary tables of trending topics over configurable time windows

## What This Tool Does NOT Do

- Does **not** post, comment, vote, moderate, or send any messages
- Does **not** collect or store any personal user data (usernames, profiles, etc.)
- Does **not** use Reddit data to train any AI or machine learning models
- Does **not** redistribute, resell, or publish Reddit content
- Does **not** perform sentiment analysis or natural language processing on post content
- Does **not** exceed standard rate limits (expected: fewer than 50 requests per day)

## Technical Details

- **Language**: Python 3.11+
- **Reddit Library**: [PRAW](https://praw.readthedocs.io/) 7.x (Python Reddit API Wrapper)
- **Authentication**: OAuth2 script-type (single personal user)
- **Access**: Read-only
- **Data retention**: Only post IDs and timestamps are cached locally in SQLite for deduplication; post content is **not** stored long-term

## Setup

### 1. Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Reddit API credentials

```bash
cp config.example.yaml config.yaml
# Edit config.yaml with your Reddit API credentials
```

To obtain Reddit API credentials:
1. Go to https://www.reddit.com/prefs/apps
2. Create a new application (select **script** type)
3. Note the Client ID (under the app name) and Client Secret

### 3. Run

```bash
# Search for trending topics in the last 7 days
python trends.py --days 7

# Search specific subreddits
python trends.py --subreddits worldnews,science,technology

# Save results to CSV
python trends.py --days 7 --output results.csv
```

## Subreddits Monitored

The tool searches the following public subreddits by default:

| Category | Subreddits |
|----------|-----------|
| News & World Events | r/worldnews, r/news, r/geopolitics |
| Technology | r/technology, r/science |
| Sports | r/sports, r/nba, r/soccer |
| Finance & Economics | r/economics, r/finance |

## License

MIT License - see [LICENSE](LICENSE) for details.
