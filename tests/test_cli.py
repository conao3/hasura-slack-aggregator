import csv
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "slack-aggregator-csv"
TEXT = 'Hello, 世界\n\\.\n"quoted"'


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def write_fixture(export):
    write_json(
        export / "users.json",
        [
            {
                "id": "U_SYNTH",
                "name": "sample",
                "real_name": "Élodie",
                "updated": 0,
                "unknown_key": {"label": "個人"},
                "profile": {
                    "fields": {"favorite": {"value": "海"}},
                    "status_emoji_display_info": [],
                    "status_expiration": 0,
                    "display_name": "",
                    "extra": True,
                },
            },
            {"id": "U_BOT", "name": "bot", "real_name": "Bot", "is_bot": True},
        ],
    )
    write_json(
        export / "channels.json",
        [
            {
                "id": "C_SAMPLE",
                "name": "sample",
                "created": 1,
                "updated": 1234,
                "previous_names": [],
                "properties": {},
                "topic": {"value": "会話"},
            }
        ],
    )
    channel = export / "messages" / "C_SAMPLE"
    write_json(
        channel / "2026-01-02.json",
        [
            {"ts": "2.000001", "bot_id": "B_TEST", "text": None},
            {"ts": "2.000002", "thread_ts": "1.000000", "hidden": False},
        ],
    )
    write_json(
        channel / "2026-01-01.json",
        [
            {
                "ts": "1.000000",
                "user": "U_SYNTH",
                "bot_id": "B_SECONDARY",
                "text": TEXT,
                "attachments": [],
                "edited": {},
                "saved": False,
                "type": "message",
            }
        ],
    )
    (channel / "notes.txt").write_text("not JSON", encoding="utf-8")
    (channel / "folder.json").mkdir()
    (export / "messages" / "C_EMPTY").mkdir()
    return channel


def csv_records(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


class ConverterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = pathlib.Path(self.temp.name)
        self.export = self.work / "slack-aggregator" / "log"
        self.out = self.work / "slack-aggregator-csv"
        self.channel = write_fixture(self.export)

    def invoke(self, *args, **env):
        return subprocess.run(
            [sys.executable, CLI, *args],
            cwd=self.work,
            env={**os.environ, **env},
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def assert_success(self, *args, **env):
        result = self.invoke(*args, **env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def assert_failure(self, fragment, *args):
        result = self.invoke(*args)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(fragment, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_default_paths_and_table_headers(self):
        self.assert_success()
        ddl = (ROOT / "sql" / "001_create_table.sql").read_text(encoding="utf-8")
        paths = {
            "all_user_mst": "user.csv",
            "all_profile_mst": "profile.csv",
            "all_channel_mst": "channel.csv",
            "all_message": "message/C_SAMPLE.csv",
        }
        for table, relative in paths.items():
            with self.subTest(table=table):
                match = re.search(rf"create table {table} \((.*?)\n\);", ddl, re.DOTALL)
                self.assertIsNotNone(match)
                columns = [
                    line.split()[0]
                    for line in match[1].strip().splitlines()
                    if not line.strip().startswith("primary key")
                ]
                with (self.out / relative).open(encoding="utf-8", newline="") as source:
                    self.assertEqual(next(csv.reader(source)), columns)

    def test_custom_paths_and_bom(self):
        custom_export = self.work / "custom source"
        custom_out = self.work / "new folder" / "custom output"
        self.export.rename(custom_export)
        users = custom_export / "users.json"
        users.write_bytes(b"\xef\xbb\xbf" + users.read_bytes())
        self.assert_success("--input-dir", custom_export, "--output-dir", custom_out)
        self.assertEqual(len(csv_records(custom_out / "user.csv")), 2)
        self.assertFalse(self.out.exists())

    def test_dry_run_uses_same_parser_and_never_writes(self):
        result = self.assert_success("--dry-run", "--output-dir", self.work / "unmade")
        self.assertIn("no CSV files written", result.stdout)
        self.assertFalse((self.work / "unmade").exists())
        self.assertFalse(self.out.exists())
        self.out.mkdir()
        sentinel = self.out / "user.csv"
        sentinel.write_bytes(b"previous export")
        write_json(self.channel / "bad.json", [{"text": "missing ts"}])
        self.assert_failure("record 1: expected a nonempty string for ts", "--dry-run")
        self.assertEqual(sentinel.read_bytes(), b"previous export")
        self.assertEqual(list(self.out.iterdir()), [sentinel])

    def test_messages_are_ordered_and_text_is_not_rewritten(self):
        self.assert_success()
        messages = csv_records(self.out / "message" / "C_SAMPLE.csv")
        self.assertEqual([row["ts"] for row in messages], ["1.000000", "2.000001", "2.000002"])
        self.assertEqual([row["user_id"] for row in messages], ["U_SYNTH", "B_TEST", "unknown"])
        self.assertEqual([row["text"] for row in messages], [TEXT, "", ""])
        self.assertEqual(messages[-1]["thread_ts"], "1.000000")
        self.assertEqual(messages[-1]["hidden"], "False")
        self.assertEqual(json.loads(messages[0]["misc"]), {"type": "message"})
        self.assertFalse((self.out / "message" / "C_EMPTY.csv").exists())

    def test_json_fields_and_nullable_values(self):
        self.assert_success()
        profile, = csv_records(self.out / "profile.csv")
        self.assertEqual(profile["user_id"], "U_SYNTH")
        self.assertEqual(json.loads(profile["fields"]), {"favorite": {"value": "海"}})
        self.assertEqual(json.loads(profile["status_emoji_display_info"]), [])
        self.assertEqual(json.loads(profile["misc"]), {"extra": True})
        self.assertEqual(profile["status_expiration"], "")
        channel, = csv_records(self.out / "channel.csv")
        self.assertEqual(json.loads(channel["previous_names"]), [])
        self.assertEqual(json.loads(channel["properties"]), {})
        self.assertEqual(json.loads(channel["topic"]), {"value": "会話"})
        messages = csv_records(self.out / "message" / "C_SAMPLE.csv")
        self.assertEqual(json.loads(messages[0]["attachments"]), [])
        self.assertEqual(json.loads(messages[0]["edited"]), {})
        self.assertIs(json.loads(messages[0]["saved"]), False)
        self.assertEqual(messages[1]["saved"], "")
        user = csv_records(self.out / "user.csv")[0]
        self.assertEqual(json.loads(user["misc"]), {"unknown_key": {"label": "個人"}})

    def test_timestamps_are_utc_independent_of_process_timezone(self):
        self.assert_success(TZ="JST-9")
        user = csv_records(self.out / "user.csv")[0]
        channel, = csv_records(self.out / "channel.csv")
        self.assertEqual(user["updated"], "1970-01-01 00:00:00")
        self.assertEqual(channel["created"], "1970-01-01 00:00:01")
        self.assertEqual(channel["updated"], "1970-01-01 00:00:01.234000")

    def test_legacy_single_message_json_and_empty_day(self):
        write_json(self.channel / "2026-01-00.json", [])
        write_json(self.channel / "2026-01-03.json", {"ts": "3.000000", "text": "legacy"})
        self.assert_success()
        rows = csv_records(self.out / "message" / "C_SAMPLE.csv")
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[-1]["text"], "legacy")

    def test_missing_messages_directory_is_master_only(self):
        (self.export / "messages").rename(self.export / "unused")
        self.assert_success()
        self.assertTrue((self.out / "user.csv").is_file())
        self.assertEqual(list((self.out / "message").iterdir()), [])

    def test_invalid_json_does_not_replace_existing_csvs(self):
        self.assert_success()
        previous = {path: path.read_bytes() for path in self.out.rglob("*.csv")}
        bad = self.channel / "2026-01-03.json"
        bad.write_text("[\ninvalid", encoding="utf-8")
        self.assert_failure("2026-01-03.json:2:1: invalid JSON")
        self.assertEqual({path: path.read_bytes() for path in self.out.rglob("*.csv")}, previous)
        self.assertFalse(list(self.out.glob(".convert-*")))

    def test_invalid_shapes_are_reported_with_context(self):
        invalid_cases = [
            ({"not": "an array"}, "expected a JSON array"),
            ([None], "record 1: expected an object"),
            ([{"id": "U", "name": "user"}], "record 1: expected a string for real_name"),
            (
                [{"id": "U", "name": "user", "real_name": "Person", "updated": "bad"}],
                "record 1: invalid timestamp for updated",
            ),
            (
                [{"id": "U", "name": "user", "real_name": "Person", "profile": []}],
                "record 1: expected an object for profile",
            ),
        ]
        for value, message in invalid_cases:
            with self.subTest(message=message):
                write_json(self.export / "users.json", value)
                result = self.assert_failure(message)
                self.assertIn("users.json", result.stderr)

    def test_invalid_message_text_and_missing_export_file(self):
        write_json(self.channel / "bad.json", [{"ts": "3.000000", "text": ["bad"]}])
        self.assert_failure("bad.json: record 1: expected a string for text")
        (self.export / "channels.json").unlink()
        self.assert_failure("channels.json")

    def test_invalid_utf8_has_a_file_diagnostic(self):
        (self.export / "users.json").write_bytes(b"[\xff]")
        self.assert_failure("users.json: expected UTF-8 JSON")

    def test_unstorable_values_are_reported_with_context(self):
        path = self.channel / "bad.json"
        cases = [
            ('{"ts": "3", "text": "a\\u0000b"}', "NUL character in 'text'"),
            ('{"ts": "3", "extra": [{"a\\u0000": 1}]}', "NUL character in 'extra'"),
            ('{"ts": "3", "a\\u0000": 1}', "NUL character in 'a\\x00'"),
            ('{"ts": "3", "text": "\\ud83d"}', "unpaired surrogate in 'text'"),
            ('{"ts": "3", "saved": {"n": NaN}}', "non-finite number in 'saved'"),
            ('{"ts": "3", "saved": 1e999}', "non-finite number in 'saved'"),
        ]
        for record, message in cases:
            with self.subTest(record=record):
                path.write_text(f"[{record}]", encoding="utf-8")
                self.assert_failure(f"bad.json: record 1: {message}")

    def test_escaped_text_that_resembles_unstorable_values_is_kept(self):
        text = "\\u0000 \\ud83d NaN \U0001f600"
        write_json(self.channel / "2026-01-03.json", [{"ts": "3", "text": text, "extra": text}])
        self.assert_success()
        row = csv_records(self.out / "message" / "C_SAMPLE.csv")[-1]
        self.assertEqual(row["text"], text)
        self.assertEqual(json.loads(row["misc"]), {"extra": text})

    def test_json_beyond_interpreter_limits_has_a_file_diagnostic(self):
        path = self.channel / "bad.json"
        depth = 200_000
        for value in ("1" * 5000, "[" * depth + "]" * depth):
            with self.subTest(prefix=value[:1]):
                path.write_text(f'[{{"ts": "3", "extra": {value}}}]', encoding="utf-8")
                self.assert_failure("bad.json")

    def test_containers_in_scalar_columns_are_rejected(self):
        user = {"id": "U", "name": "user", "real_name": "Person"}
        cases = [
            ("users.json", {**user, "tz": {"a": 1}}, "tz"),
            ("users.json", {**user, "profile": {"title": ["x"]}}, "title"),
            ("channels.json", {"id": "C", "name": "c", "num_members": [1]}, "num_members"),
            ("messages/C_SAMPLE/bad.json", {"ts": "3", "user": {"id": "U"}}, "user_id"),
        ]
        for relative, record, column in cases:
            with self.subTest(column=column):
                path = self.export / relative
                previous = path.read_bytes() if path.exists() else b"[]"
                write_json(path, [record])
                self.assert_failure(f"{path.name}: record 1: expected a scalar for {column}")
                path.write_bytes(previous)

    def test_empty_author_containers_are_rejected_before_fallback(self):
        day = self.channel / "bad.json"
        error = "bad.json: record 1: expected a scalar for user_id"
        write_json(day, {"ts": "3", "user": [], "bot_id": "B"})
        self.assert_failure(error, "--dry-run")

        self.out.mkdir()
        existing = self.out / "user.csv"
        existing.write_bytes(b"previous")
        write_json(day, [{"ts": "3", "bot_id": {}}])
        self.assert_failure(error)
        self.assertEqual(existing.read_bytes(), b"previous")

    def test_real_name_falls_back_to_profile(self):
        write_json(
            self.export / "users.json",
            [
                {"id": "U1", "name": "gone", "profile": {"real_name": "Former Member"}},
                {"id": "U2", "name": "both", "real_name": "Top", "profile": {"real_name": "Nested"}},
            ],
        )
        self.assert_success()
        names = [row["real_name"] for row in csv_records(self.out / "user.csv")]
        self.assertEqual(names, ["Former Member", "Top"])

    def test_help_exposes_both_opt_in_features(self):
        help_text = self.assert_success("--help").stdout
        for option in ("--input-dir", "--output-dir", "--dry-run"):
            self.assertIn(option, help_text)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
