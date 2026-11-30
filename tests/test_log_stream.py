import unittest
from log_stream import approved
class LogStreamTests(unittest.TestCase):
    def test_allowlist(self):
        prefix = "2026-11-26 05:30:06,097 INFO "
        self.assertTrue(approved(prefix + "Runtime launch requested"))
        self.assertTrue(approved(prefix + "authorized command received"))
        self.assertFalse(approved(prefix + "token=secret"))
        self.assertFalse(approved(prefix + "Runtime launch requested secret"))
    def test_rotation_and_duplicates(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import entries
        with TemporaryDirectory() as d:
            folder = Path(d)
            row = '2026-11-26 05:30:06,097 INFO Runtime launch requested'
            later = '2026-11-26 05:30:07,097 INFO Runtime exited with code 0'
            (folder / 'runtime.log.1').write_text(row + '\n')
            (folder / 'runtime.log').write_text(row + '\n' + later + '\n')
            self.assertEqual([r[2] for r in entries(folder)], [row, later])

    def test_identical_events_in_same_file_are_distinct(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import entries
        with TemporaryDirectory() as d:
            folder = Path(d)
            row = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            (folder / "runtime.log").write_text((row + "\n") * 2)
            self.assertEqual(len(entries(folder)), 2)

    def test_file_record_identity_survives_rotation(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import scan_file_records
        with TemporaryDirectory() as d:
            active = Path(d) / "runtime.log"
            rotated = Path(d) / "runtime.log.1"
            row = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            active.write_bytes(((row + "\n") * 2).encode())
            original = list(scan_file_records(active))
            self.assertEqual(len(original), 2)
            self.assertNotEqual(original[0][:2], original[1][:2])
            active.rename(rotated)
            active.write_bytes((row + "\n").encode())
            self.assertEqual(list(scan_file_records(rotated)), original)
            self.assertNotEqual(list(scan_file_records(active))[0][:2], original[0][:2])

    def test_snapshot_distinguishes_identical_events_across_rotation(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import snapshot_records
        with TemporaryDirectory() as d:
            folder = Path(d)
            active = folder / "runtime.log"
            row = "2026-11-26 05:30:06,097 INFO Runtime launch requested\n"
            active.write_text(row)
            first = snapshot_records(folder)
            active.rename(folder / "runtime.log.1")
            active.write_text(row)
            second = snapshot_records(folder)
            self.assertEqual(len(second), 2)
            self.assertTrue(first.keys() <= second.keys())

    def test_snapshot_checkpoint_validation_and_migration(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import save_checkpoint, load_snapshot_checkpoint
        with TemporaryDirectory() as d:
            path = Path(d) / "checkpoint.json"
            base = {"team": "T_TEST", "channel": "C_TEST"}
            save_checkpoint(path, dict(base, cursor=["", "", ""]))
            self.assertIsNone(load_snapshot_checkpoint(path, "T_TEST", "C_TEST"))
            save_checkpoint(path, dict(base, version=2, consumed=["a" * 64]))
            self.assertEqual(load_snapshot_checkpoint(path, "T_TEST", "C_TEST"), {"a" * 64})
            with self.assertRaises(ValueError):
                load_snapshot_checkpoint(path, "T_OTHER", "C_TEST")
            save_checkpoint(path, dict(base, version=2, consumed=["invalid"]))
            with self.assertRaises(ValueError):
                load_snapshot_checkpoint(path, "T_TEST", "C_TEST")

    def test_checkpoint_capacity_fails_closed(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        from log_stream import save_checkpoint, load_snapshot_checkpoint
        with TemporaryDirectory() as d:
            path = Path(d) / "checkpoint.json"
            save_checkpoint(path, {"team": "T_TEST", "channel": "C_TEST", "version": 2, "consumed": ["a" * 64, "b" * 64]})
            with patch("log_stream.MAX_CONSUMED", 1):
                with self.assertRaises(ValueError):
                    load_snapshot_checkpoint(path, "T_TEST", "C_TEST")

    def test_checkpoint_replacement(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        from log_stream import save_checkpoint
        with TemporaryDirectory() as d:
            path = Path(d) / 'checkpoint.json'
            save_checkpoint(path, ('first', 'runtime.log', 'event'))
            save_checkpoint(path, ('second', 'runtime.log', 'event'))
            self.assertEqual(json.loads(path.read_text()), ['second', 'runtime.log', 'event'])
            self.assertFalse(path.with_suffix('.tmp').exists())

    def test_empty_checkpoint_is_durable(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        from log_stream import save_checkpoint, entries
        with TemporaryDirectory() as d:
            folder = Path(d)
            checkpoint = folder / "checkpoint.json"
            save_checkpoint(checkpoint, ("", "", ""))
            row = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            (folder / "runtime.log").write_text(row + "\n")
            previous = tuple(json.loads(checkpoint.read_text()))
            self.assertEqual(len([r for r in entries(folder) if r > previous]), 1)

    def test_privacy_failure_never_posts(self):
        from unittest.mock import Mock, patch
        from log_stream import start_log_stream
        for channel_info in (
            {"id": "C0CM8QC7601", "name": "phrex-logs", "is_private": True, "is_member": True, "is_archived": True},
            {"id": "C0CM8QC7601", "name": "phrex-logs", "is_private": False, "is_member": True},
            {"id": "C0CM8QC7601", "name": "phrex-logs", "is_private": True, "is_member": True, "is_ext_shared": True},
        ):
            client = Mock()
            client.auth_test.return_value = {"team_id": "T_TEST"}
            client.conversations_info.return_value = {"channel": channel_info}
            with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601", "LOCALAPPDATA": "."}), patch("log_stream.threading.Thread") as thread:
                start_log_stream(client, "T_TEST")
                thread.call_args.kwargs["target"]()
            client.chat_postMessage.assert_not_called()

    def test_missing_privacy_permission_never_posts(self):
        from unittest.mock import Mock, patch
        from log_stream import start_log_stream
        client = Mock()
        client.auth_test.return_value = {"team_id": "T_TEST"}
        client.conversations_info.side_effect = RuntimeError("missing_scope")
        with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601", "LOCALAPPDATA": "."}), patch("log_stream.threading.Thread") as thread, patch("log_stream.threading.Event") as event:
            event.return_value.is_set.side_effect = [False, True]
            start_log_stream(client, "T_TEST")
            thread.call_args.kwargs["target"]()
            event.return_value.wait.assert_called_once_with(30)
        client.chat_postMessage.assert_not_called()

    def test_rate_limit_retry_after(self):
        from unittest.mock import Mock, patch
        from log_stream import start_log_stream
        client = Mock()
        error = RuntimeError("rate limited")
        error.response = Mock(status_code=429, headers={"Retry-After": "47"})
        client.auth_test.side_effect = error
        with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601", "LOCALAPPDATA": "."}), patch("log_stream.threading.Thread") as thread, patch("log_stream.threading.Event") as event:
            event.return_value.is_set.side_effect = [False, True]
            start_log_stream(client, "T_TEST")
            thread.call_args.kwargs["target"]()
            event.return_value.wait.assert_called_once_with(47)
        client.chat_postMessage.assert_not_called()

    def test_delivery_checkpoint_on_rejection_or_ambiguity(self):
        from unittest.mock import Mock, patch
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        from log_stream import start_log_stream, save_checkpoint
        for status in (429, 503):
            with self.subTest(status=status), TemporaryDirectory() as d:
                root = Path(d)
                folder = root / "logs"
                folder.mkdir()
                checkpoint = folder / "slack-C0CM8QC7601.json"
                initial = ("", "", "")
                save_checkpoint(checkpoint, {"team": "T_TEST", "channel": "C0CM8QC7601", "version": 2, "consumed": []})
                line = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
                (folder / "runtime.log").write_text(line + "\n")
                client = Mock()
                client.auth_test.return_value = {"team_id": "T_TEST"}
                client.conversations_info.return_value = {"channel": {"id": "C0CM8QC7601", "name": "phrex-logs", "is_private": True, "is_member": True, "is_shared": False, "is_ext_shared": False, "is_archived": False}}
                error = RuntimeError("delivery failed")
                error.response = Mock(status_code=status, headers={"Retry-After": "47"})
                client.chat_postMessage.side_effect = error
                with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601"}), patch("log_stream.data_root", return_value=root), patch("log_stream.threading.Thread") as thread, patch("log_stream.threading.Event") as event:
                    event.return_value.is_set.side_effect = [False, False, True]
                    start_log_stream(client, "T_TEST")
                    thread.call_args.kwargs["target"]()
                client.chat_postMessage.assert_called_once()
                from log_stream import snapshot_records
                expected = set() if status == 429 else set(snapshot_records(folder))
                self.assertEqual(set(json.loads(checkpoint.read_text())["consumed"]), expected)

    def test_checkpoint_destination_binding(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import save_checkpoint, load_bound_checkpoint
        with TemporaryDirectory() as d:
            path = Path(d) / "checkpoint.json"
            cursor = ("", "", "")
            self.assertIsNone(load_bound_checkpoint(path, "T_TEST", "C_TEST"))
            save_checkpoint(path, cursor)
            with self.assertRaises(ValueError):
                load_bound_checkpoint(path, "T_TEST", "C_TEST")
            save_checkpoint(path, {"team": "T_TEST", "channel": "C_TEST", "cursor": cursor})
            self.assertEqual(load_bound_checkpoint(path, "T_TEST", "C_TEST"), cursor)
            for team, channel in (("T_OTHER", "C_TEST"), ("T_TEST", "C_OTHER")):
                with self.assertRaises(ValueError):
                    load_bound_checkpoint(path, team, channel)

    def test_malformed_retry_after_does_not_kill_worker(self):
        from unittest.mock import Mock, patch
        from log_stream import start_log_stream
        client = Mock()
        error = RuntimeError("rate limited")
        error.response = Mock(status_code=429, headers={"Retry-After": "invalid"})
        client.auth_test.side_effect = error
        with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601", "LOCALAPPDATA": "."}), patch("log_stream.threading.Thread") as thread, patch("log_stream.threading.Event") as event:
            event.return_value.is_set.side_effect = [False, True]
            start_log_stream(client, "T_TEST")
            thread.call_args.kwargs["target"]()
            event.return_value.wait.assert_called_once_with(30)
        client.chat_postMessage.assert_not_called()
    def test_privacy_revoked_before_send_preserves_cursor(self):
        from unittest.mock import Mock, patch
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import start_log_stream, save_checkpoint, load_snapshot_checkpoint
        with TemporaryDirectory() as d:
            root = Path(d)
            folder = root / "logs"
            folder.mkdir()
            checkpoint = folder / "slack-C0CM8QC7601.json"
            initial = ("", "", "")
            save_checkpoint(checkpoint, {"team": "T_TEST", "channel": "C0CM8QC7601", "version": 2, "consumed": []})
            (folder / "runtime.log").write_text("2026-11-26 05:30:06,097 INFO Runtime launch requested\n")
            client = Mock()
            client.auth_test.return_value = {"team_id": "T_TEST"}
            info = {"id": "C0CM8QC7601", "name": "phrex-logs", "is_private": True, "is_member": True, "is_shared": False, "is_ext_shared": False, "is_archived": False}
            client.conversations_info.side_effect = [{"channel": info}, {"channel": dict(info, is_private=False)}]
            with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601"}), patch("log_stream.data_root", return_value=root), patch("log_stream.threading.Thread") as thread:
                start_log_stream(client, "T_TEST")
                thread.call_args.kwargs["target"]()
            client.chat_postMessage.assert_not_called()
            self.assertEqual(load_snapshot_checkpoint(checkpoint, "T_TEST", "C0CM8QC7601"), set())

    def test_workspace_mismatch_never_posts_or_initializes(self):
        from unittest.mock import Mock, patch
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import start_log_stream
        with TemporaryDirectory() as d:
            root = Path(d)
            (root / "logs").mkdir()
            client = Mock()
            client.auth_test.return_value = {"team_id": "T_OTHER"}
            client.conversations_info.return_value = {"channel": {
                "id": "C0CM8QC7601", "name": "phrex-logs",
                "is_private": True, "is_member": True, "is_shared": False, "is_ext_shared": False, "is_archived": False}}
            with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601"}), patch("log_stream.data_root", return_value=root), patch("log_stream.threading.Thread") as thread:
                start_log_stream(client, "T_TEST")
                thread.call_args.kwargs["target"]()
            client.chat_postMessage.assert_not_called()
            self.assertFalse((root / "logs" / "slack-C0CM8QC7601.json").exists())

    def test_incomplete_record_is_not_consumed(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import entries
        with TemporaryDirectory() as d:
            folder = Path(d)
            path = folder / "runtime.log"
            row = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            path.write_text(row)
            self.assertEqual(entries(folder), [])
            path.write_text(row + " unexpected suffix\n")
            self.assertEqual(entries(folder), [])
            path.write_text(row + "\n")
            self.assertEqual([r[2] for r in entries(folder)], [row])

    def test_rotation_during_scan_rejects_snapshot(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        from log_stream import entries
        with TemporaryDirectory() as d:
            folder = Path(d)
            path = folder / "runtime.log"
            row = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            path.write_text(row + "\n")
            original = Path.read_text
            def rotate(current, *args, **kwargs):
                data = original(current, *args, **kwargs)
                if current == path:
                    current.rename(folder / "runtime.log.1")
                return data
            with patch.object(Path, "read_text", rotate):
                with self.assertRaisesRegex(RuntimeError, "snapshot changed"):
                    entries(folder)
            self.assertEqual([r[2] for r in entries(folder)], [row])

    def test_bound_checkpoint_rejects_invalid_event_cursor(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import save_checkpoint, load_bound_checkpoint
        with TemporaryDirectory() as d:
            path = Path(d) / "checkpoint.json"
            line = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            for cursor in ((line[:23], "other.log", line), ("wrong", "runtime.log", line), (line[:23], "runtime.log", line + " secret")):
                save_checkpoint(path, {"team": "T_TEST", "channel": "C_TEST", "cursor": cursor})
                with self.assertRaises(ValueError):
                    load_bound_checkpoint(path, "T_TEST", "C_TEST")
            cursor = (line[:23], "runtime.log", line)
            save_checkpoint(path, {"team": "T_TEST", "channel": "C_TEST", "cursor": cursor})
            self.assertEqual(load_bound_checkpoint(path, "T_TEST", "C_TEST"), cursor)

    def test_initialization_skips_historical_snapshot(self):
        from unittest.mock import Mock, patch
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import start_log_stream, load_snapshot_checkpoint, snapshot_records
        with TemporaryDirectory() as d:
            root = Path(d)
            folder = root / "logs"
            folder.mkdir()
            line = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            (folder / "runtime.log").write_text(line + "\n")
            client = Mock()
            client.auth_test.return_value = {"team_id": "T_TEST"}
            client.conversations_info.return_value = {"channel": {
                "id": "C0CM8QC7601", "name": "phrex-logs",
                "is_private": True, "is_member": True, "is_shared": False, "is_ext_shared": False, "is_archived": False}}
            with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601"}), patch("log_stream.data_root", return_value=root), patch("log_stream.threading.Thread") as thread, patch("log_stream.threading.Event") as event:
                event.return_value.is_set.side_effect = [False, True]
                start_log_stream(client, "T_TEST")
                thread.call_args.kwargs["target"]()
            client.chat_postMessage.assert_not_called()
            self.assertEqual(load_snapshot_checkpoint(folder / "slack-C0CM8QC7601.json", "T_TEST", "C0CM8QC7601"), set(snapshot_records(folder)))

    def test_cursor_identity_survives_rename_rotation(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import entries, save_checkpoint, load_bound_checkpoint
        with TemporaryDirectory() as d:
            folder = Path(d)
            active = folder / "runtime.log"
            first = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            second = "2026-11-26 05:30:07,097 INFO Runtime exited with code 0"
            active.write_text(first + "\n")
            cursor = entries(folder)[0]
            checkpoint = folder / "checkpoint.json"
            save_checkpoint(checkpoint, {"team": "T_TEST", "channel": "C_TEST", "cursor": cursor})
            active.rename(folder / "runtime.log.1")
            active.write_text(second + "\n")
            previous = load_bound_checkpoint(checkpoint, "T_TEST", "C_TEST")
            self.assertEqual(entries(folder)[0], previous)
            self.assertEqual([r[2] for r in entries(folder) if r > previous], [second])
            (folder / "runtime.log.1").rename(folder / "runtime.log.2")
            self.assertEqual([r[2] for r in entries(folder) if r > previous], [second])

    def test_legacy_unbound_checkpoint_never_replays_or_rebinds(self):
        from unittest.mock import Mock, patch
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from log_stream import start_log_stream, save_checkpoint
        with TemporaryDirectory() as d:
            root = Path(d)
            folder = root / "logs"
            folder.mkdir()
            checkpoint = folder / "slack-C0CM8QC7601.json"
            save_checkpoint(checkpoint, ("", "", ""))
            original = checkpoint.read_bytes()
            (folder / "runtime.log").write_text("2026-11-26 05:30:06,097 INFO Runtime launch requested\n")
            client = Mock()
            client.auth_test.return_value = {"team_id": "T_TEST"}
            client.conversations_info.return_value = {"channel": {
                "id": "C0CM8QC7601", "name": "phrex-logs",
                "is_private": True, "is_member": True, "is_shared": False, "is_ext_shared": False, "is_archived": False}}
            with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601"}), patch("log_stream.data_root", return_value=root), patch("log_stream.threading.Thread") as thread, patch("log_stream.threading.Event") as event:
                event.return_value.is_set.side_effect = [False, True]
                start_log_stream(client, "T_TEST")
                thread.call_args.kwargs["target"]()
                event.return_value.wait.assert_called_once_with(30)
            client.chat_postMessage.assert_not_called()
            self.assertEqual(checkpoint.read_bytes(), original)

    @unittest.skipUnless(__import__("os").name == "posix", "POSIX directory durability")
    def test_checkpoint_syncs_file_and_directory(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        import os
        import stat
        from log_stream import save_checkpoint
        with TemporaryDirectory() as d:
            path = Path(d) / "checkpoint.json"
            kinds = []
            original = os.fsync
            def sync(fd):
                kinds.append(stat.S_ISDIR(os.fstat(fd).st_mode))
                original(fd)
            with patch("log_stream.os.fsync", side_effect=sync):
                save_checkpoint(path, ("", "", ""))
            self.assertEqual(kinds, [False, True])
            self.assertTrue(path.exists())


    def test_checkpoint_replace_failure_preserves_previous_cursor(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        from log_stream import save_checkpoint, load_bound_checkpoint
        with TemporaryDirectory() as d:
            path = Path(d) / "checkpoint.json"
            initial = ("", "", "")
            line = "2026-11-26 05:30:06,097 INFO Runtime launch requested"
            save_checkpoint(path, {"team": "T_TEST", "channel": "C_TEST", "cursor": initial})
            with patch.object(Path, "replace", side_effect=OSError("replace failed")):
                with self.assertRaises(OSError):
                    save_checkpoint(path, {"team": "T_TEST", "channel": "C_TEST", "cursor": (line[:23], "runtime.log", line)})
            self.assertEqual(load_bound_checkpoint(path, "T_TEST", "C_TEST"), initial)
            save_checkpoint(path, {"team": "T_TEST", "channel": "C_TEST", "cursor": (line[:23], "runtime.log", line)})
            self.assertEqual(load_bound_checkpoint(path, "T_TEST", "C_TEST"), (line[:23], "runtime.log", line))
            self.assertFalse(path.with_suffix(".tmp").exists())

    def test_missing_channel_safety_flags_fail_closed(self):
        from unittest.mock import Mock, patch
        from log_stream import start_log_stream
        baseline = {"id": "C0CM8QC7601", "name": "phrex-logs", "is_private": True,
                    "is_member": True, "is_shared": False, "is_ext_shared": False, "is_archived": False}
        for flag in ("is_shared", "is_ext_shared", "is_archived"):
            for value in (None, True, 0):
                with self.subTest(flag=flag, value=value):
                    info = dict(baseline)
                    if value is None:
                        del info[flag]
                    else:
                        info[flag] = value
                    client = Mock()
                    client.auth_test.return_value = {"team_id": "T_TEST"}
                    client.conversations_info.return_value = {"channel": info}
                    with patch.dict("os.environ", {"PHREX_LOG_CHANNEL": "C0CM8QC7601"}), patch("log_stream.data_root"), patch("log_stream.threading.Thread") as thread, patch("log_stream.entries") as scan:
                        start_log_stream(client, "T_TEST")
                        thread.call_args.kwargs["target"]()
                    scan.assert_not_called()
                    client.chat_postMessage.assert_not_called()

    def test_capacity_warning_threshold(self):
        from unittest.mock import patch
        from log_stream import checkpoint_capacity
        with patch("log_stream.MAX_CONSUMED", 10):
            self.assertEqual(checkpoint_capacity(set(range(7))), "ok")
            self.assertEqual(checkpoint_capacity(set(range(8))), "warning")
            self.assertEqual(checkpoint_capacity(set(range(10))), "full")
