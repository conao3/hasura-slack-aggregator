# Stage 1 audit

Full review covers the Python executable, tests/test_cli.py, both SQL scripts, Compose, Hasura configuration and metadata, and CI. All 18 tests have observable failure conditions. No fixed sleeps or dead legacy input formats found. The legacy single-object day format has explicit test coverage. Findings await independent verification.

## 1. Validation bug

`bin/slack-aggregator-csv:405`

An empty object or array in user or bot_id is false in Python. The fallback discards it before scalar_row can reject it. With ts set to "1" and only one author field present, all four cases produce unknown. The scalar-column test covers a nonempty object only. Check both fields for containers before choosing the author.

## 2. Unused wrapper

`bin/slack-aggregator-csv:459-462`

write_dir_csv has no repository caller. convert_export already lists files and calls write_rows with directory_rows when the list is nonempty. A direct substitution would create files for empty channels.

## 3. Redundant wrapper

`bin/slack-aggregator-csv:438-441`

write_csv only passes parser(src_file) to write_rows. Its three callers at lines 470-472 can express this directly.

## 4. Duplicate parsing

`bin/slack-aggregator-csv:176,245,470-471`

Both master passes decode users.json and validate the entire record tree, including profiles. Any shared pass must preserve separate headers, missing-profile handling and real_name fallback.

## 5. Duplicate field filtering

`bin/slack-aggregator-csv:171,241,322,391`

Four parsers flatten mapping values to exclude known fields from misc and independently filter each record. Preserve the user-specific profile exclusion and empty object versus SQL NULL distinction.

## 6. Repetitive comments

`compose.yml:26-27`

Both comments restate how HASURA_GRAPHQL_ENABLE_CONSOLE toggles the console. The adjacent production warning for debug mode provides separate guidance.
