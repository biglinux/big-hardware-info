"""What SystemCollector and LogsCollector put into a report."""

from __future__ import annotations

from unittest.mock import patch

from big_hardware_info.collectors.logs_collector import JOURNAL_MAX_LINES, LogsCollector

def test_journal_read_is_bounded() -> None:
    collector = LogsCollector()
    with patch.object(collector, "command_exists", return_value=True), \
         patch.object(collector, "run_command", return_value=(True, "line", "")) as run:
        collector.collect_journal_errors()

    argv = run.call_args.args[0]
    assert argv[argv.index("-n") + 1] == str(JOURNAL_MAX_LINES)
