# hasura-slack-aggregator

A tool for importing Slack workspace export data into PostgreSQL, with a Hasura GraphQL API for flexible querying.

![Hasura Console](./blob/hasura.png)

## Overview

This project provides infrastructure to:

- Import Slack export data (users, channels, messages) into a relational database
- Convert Slack JSON exports to CSV format for efficient bulk loading
- Expose the data through Hasura's GraphQL API for flexible querying and exploration

## Prerequisites

- Docker and Docker Compose
- Python 3.11+
- [slack-aggregator](https://github.com/kuuote/slack-aggregator) for collecting Slack data
- psql (version 18 or later, or a server-side load, for messages; see [Load the Data](#4-load-the-data))
- Hasura CLI (for applying metadata and console access)

## Quick Start

### 1. Start the Services

```bash
docker compose up -d
```

This starts PostgreSQL (port 15432) and Hasura GraphQL Engine (port 8080).

### 2. Prepare the Data

Link your slack-aggregator output directory and run the CSV converter:

```bash
ln -s /path/to/slack-aggregator slack-aggregator
./bin/slack-aggregator-csv
```

This reads `users.json` and `channels.json` from `slack-aggregator/log/` and
writes `user.csv`, `profile.csv`, `channel.csv`, and one
`message/<channel-id>.csv` per channel with JSON files. The optional
`messages/<channel-id>/` folders are read in filename order. Day files may
contain a JSON array of messages or a single object from older collectors.

Pass paths explicitly to convert a different export or keep conversions separate:

```bash
./bin/slack-aggregator-csv --input-dir /path/to/collector/log --output-dir ./import-csv
```

If you choose a different output directory, update the CSV paths in the psql
commands below (including in `sql/010_load_files.sql`). An existing output
directory is not cleaned: use a fresh destination if channels were removed from
the source.

To check the input and CSV serialization without writing any output files:

```bash
./bin/slack-aggregator-csv --input-dir /path/to/collector/log --dry-run
```

Input must be UTF-8 JSON. The converter preserves message text and structured
fields, writes date/time columns in UTC, and reports malformed input with the
file and record or line number. Values that PostgreSQL cannot store (NUL
characters, unpaired surrogates, non-finite numbers) and objects or arrays in
scalar columns are also errors. A user without a top-level `real_name` takes it
from the profile. Missing profiles do not produce profile rows;
missing message text becomes an empty string. The converter finishes parsing
before replacing any existing CSVs. A dry run does not check database
constraints or load anything into PostgreSQL.

### 3. Create Database Tables

Connect to PostgreSQL and execute the table creation script:

```bash
PGPASSWORD='postgrespassword' psql -h localhost -p 15432 -d postgres -U postgres
```

Inside psql:

```sql
\i sql/001_create_table.sql
```

### 4. Load the Data

For master data (users, channels, profiles):

```sql
\i sql/010_load_files.sql
```

For messages (split across multiple files), generate the load script:

```bash
ls -1 slack-aggregator-csv/message/*.csv | perl -nle 'print "\\copy all_message from '"'"'" . $_ . "'"'"' csv header;"' > load_message.sql
```

Then load in psql:

```sql
\i load_message.sql
```

Use psql 18 or later for this step. Older versions of `\copy` treat a line
containing only `\.` inside a message as the end of the file and abort the load.
With an older psql, run the load on the server instead, which accepts such
messages:

```bash
docker compose cp slack-aggregator-csv/message postgres:/tmp/message
ls -1 slack-aggregator-csv/message/*.csv | perl -nle 's{.*/}{}; print "copy all_message from '"'"'/tmp/message/" . $_ . "'"'"' csv header;"' > load_message.sql
```

### 5. Access the GraphQL API

Track the tables and relationships defined in `metadata/`:

```bash
hasura metadata apply
```

Open the Hasura console:

```bash
hasura console
```

Or visit http://localhost:8080 directly.

## Database Schema

| Table | Description |
|-------|-------------|
| `all_user_mst` | Slack user accounts |
| `all_profile_mst` | User profile details |
| `all_channel_mst` | Slack channels and groups |
| `all_message` | Channel messages with metadata |

## Configuration

The default configuration uses the following credentials:

| Service | Port | Credentials |
|---------|------|-------------|
| PostgreSQL | 15432 | postgres / postgrespassword |
| Hasura | 8080 | No admin secret (dev mode) |

The published ports accept connections on every host interface, so run the
default configuration only on a trusted network.

For production deployments, update `compose.yml` to set `HASURA_GRAPHQL_ADMIN_SECRET` and change database credentials.

## Offline Tests

The converter and its tests use only the Python standard library. Run:

```bash
python3 -m unittest discover -s tests -v
```

The tests exercise the executable against synthetic exports. They do not
require Slack, Hasura, PostgreSQL, or Docker.

## License

Apache License 2.0. See [LICENSE](LICENSE).
