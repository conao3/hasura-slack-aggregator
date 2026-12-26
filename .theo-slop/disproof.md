# Stage 2 independent disproof

Reviewed `de45f2095c6bae9ab81ed907f726002ad487c830`. Static review via GitHub and independent recalculation from Stage 1 timings. Cloud provisioning failed, so no Python tests or benchmarks were rerun.

Three survived, four disproved and none vetoed. The six numbered findings come from audit.json. The seventh is the separate performance candidate in 10wh.md. ci-wins.md proposes no changes. Disproved means the evidence does not justify the proposed edit.

## 1. Validation bug (survived)

`bin/slack-aggregator-csv:405`

The README rejects objects and arrays in scalar columns. With {"ts":"1","user":[]} the ID check only requires ts, check_storable traverses an empty list, and Python's or selects "unknown". The same holds for {} and for either container in bot_id alone. Neither field reaches misc. scalar_row sees a string, so even dry-run succeeds. The scalar-column test only supplies a nonempty user object. Reject containers before fallback with the existing user_id diagnostic. Preserve valid user precedence, bot fallback and unknown for missing authors. Check both day formats and staged output preservation.

## 2. Unused wrapper (survived)

`bin/slack-aggregator-csv:459-462`

The only occurrence of write_dir_csv is its definition in the extensionless executable. There is no Python package, export registry or dynamic dispatch. The README, workflow and subprocess tests invoke the CLI. Both modes call convert_export, which lists files once and guards write_rows with if files. Calling the wrapper unconditionally would open an empty CSV for C_EMPTY, contradicting test_messages_are_ordered_and_text_is_not_rewritten. Only the unused definition qualifies. Keep Parser, json_files and directory_rows.

## 3. Redundant wrapper (disproved)

`bin/slack-aggregator-csv:438-441`

convert_export uses write_csv three times for users, profiles and channels in both modes. It consistently adapts a Parser and path to write_rows. Inlining repeats the call pattern without correcting behavior or demonstrating a measurable win.

## 4. Duplicate parsing (disproved)

`bin/slack-aggregator-csv:176,245,470-471`

The second read is real. The two generators have different headers and validation order. parse_users can source real_name from a profile while parse_profiles skips absent profiles and rejects malformed ones. Combining passes could change which error appears first. No master-heavy measurement supports a rewrite. The long-message benchmark has empty masters.

## 5. Duplicate field filtering (disproved)

`bin/slack-aggregator-csv:171,241,322,391`

Each exclusion set is built once per generator, outside the record loop. The user parser additionally excludes profile and emits {} for empty misc. The other three emit SQL NULL. Messages map two author keys to one column. The JSON and nullable values test checks field preservation. Extracting a common helper is discretionary and has no measured benefit.

## 6. Repetitive comments (disproved)

`compose.yml:26-27`

The first comment identifies the server-hosted console, distinct from the README's Hasura CLI console. The inline note explains disabling it. Removing a short toggle hint alone is low-value churn. Keep the separate production debug warning and all service settings.

## 10wh. Compiled surrogate search (survived)

`bin/slack-aggregator-csv:86`

Recomputing the 12 paired log ratios in 10wh.md gives a 3.112047x geometric mean, a 2.879827x lower 95% endpoint (t = 2.201) and a 2.588813x minimum. The compiled character class covers exactly U+D800 through U+DFFF in Python str, leaving valid astral characters alone. Keep the string guard, earlier NUL diagnostic and nested key/value traversal. The unstorable and escaped-text tests exercise these distinctions. Fixed A then B order may bias timing. Limit the claim to conversion of 256 messages of 16,384 ASCII characters each, excluding startup and database work.

## Public interfaces and CI

Preserve CLI flags, exit codes, legacy single-object days, sorted files, single headers, UTC and CSV quoting. The API snapshot matches the DDL. COPY consumes columns in order. Hasura links messages to channels and users, and users to profiles. Keep all relationships and public names.

No victim sleeps or deterministic test speedups found in the 18 subprocess tests. Keep Compose readiness intervals and CI timeout. Direct --help checks the shebang and permissions while the Python test checks options. The three interpreter versions provide distinct coverage. Workflow action versions match actions.lock. The 2.150874 s baseline median is local only.

WORKFLOW_ACTIONS_LOCK_NEEDED: no
