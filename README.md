# hasura-slack-aggregator

![Hasura](./blob/hasura.png)

Slack workspace exports produced by `kuuote/slack-aggregator` are stored as nested JSON files, making ad-hoc filtering across channels, users, and message threads slow and awkward. `hasura-slack-aggregator` converts those JSON exports into normalized CSV tables, loads them into PostgreSQL, and exposes the archive through a Hasura GraphQL API via Docker Compose.

## Installation

Clone the repository and make sure Python 3 and Docker Compose are available on your system:

```bash
git clone https://github.com/conao3/hasura-slack-aggregator.git
cd hasura-slack-aggregator
```

`bin/slack-aggregator-csv` uses only the Python 3 standard library and requires no external Python dependencies.

## Usage

Convert a `kuuote/slack-aggregator` export directory into PostgreSQL-ready CSV files:

```bash
python3 bin/slack-aggregator-csv \
  --input-dir /path/to/slack-export \
  --output-dir ./data/csv
```

Preview planned file conversions with `--dry-run`:

```bash
python3 bin/slack-aggregator-csv \
  --input-dir /path/to/slack-export \
  --output-dir ./data/csv \
  --dry-run
```

Generated output layout:

```text
data/csv/
  user.csv
  profile.csv
  channel.csv
  message/
    <channel-id>.csv
```

Start PostgreSQL and Hasura with Docker Compose, import the CSV files into PostgreSQL, and open the Hasura Console to query your Slack history over GraphQL:

```bash
docker compose up -d
```

## Input Mapping

- `users.json` -> `user.csv` and `profile.csv`
- `channels.json` -> `channel.csv`
- `messages/<channel-id>/<date>.json` -> `message/<channel-id>.csv`

## License

Apache-2.0. See [LICENSE](LICENSE) for details.
