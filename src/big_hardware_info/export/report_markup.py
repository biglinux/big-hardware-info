"""HTML building blocks shared by the report's sections."""

from __future__ import annotations

import html as html_utils
import re
from collections import Counter
from typing import Any

from big_hardware_info.i18n import _
from big_hardware_info.linux_hardware import linux_hardware_url
from big_hardware_info.section_fields import database_kind
from big_hardware_info.terminal_syntax import winning_tags

# report.css colors these one-letter classes; a log carries thousands of spans.
_SPAN_CLASSES = {
    "path": "p",
    "number": "n",
    "keyword": "k",
    "comment": "c",
    "success": "s",
    "warning": "w",
    "error": "e",
    "osname": "o",
}


def highlight(text: str) -> str:
    """Return escaped command output with terminal_syntax's colors as spans."""
    parts = []
    for run, tag in winning_tags(html_utils.unescape(text)):
        escaped = html_utils.escape(run, quote=False)
        parts.append(
            f"<span class={_SPAN_CLASSES[tag]}>{escaped}</span>" if tag else escaped
        )
    return "".join(parts)


# What differs between repeats of one log message: the journal's time and
# host columns ("Nov 27 14:16:00 host ") and process ids ("unit[123]").
_LOG_TIME_HOST_RE = re.compile(r"^[A-Z][a-z]{2} [ \d]\d \d{2}:\d{2}:\d{2} \S+ ")
_LOG_PID_RE = re.compile(r"\[\d+\]")


def collapse_repeats(log: str) -> str:
    """Keep the latest line of each repeated message, followed by its count.

    A looping service fills the journal with one message: on the measured
    host 1000 lines held 284 messages.
    """
    latest: dict[str, str] = {}
    counts: Counter = Counter()
    for line in log.splitlines():
        message = _LOG_PID_RE.sub("", _LOG_TIME_HOST_RE.sub("", line))
        counts[message] += 1
        latest.pop(message, None)
        latest[message] = line
    return "\n".join(
        line if counts[message] == 1 else f"{line}  (×{counts[message]})"
        for message, line in latest.items()
    )


def spec_item(label: str, value: str) -> str:
    if not value:
        return ""
    return f"""
    <div class="box-vertical" style="margin-bottom: 8px;">
        <div class="caption dim-label">{label}</div>
        <div class="heading">{value}</div>
    </div>
    """


def spec_columns(left: list[tuple[str, str]], right: list[tuple[str, str]]) -> str:
    """Two columns of spec items split by a separator."""
    columns = [
        '<div class="box-vertical" style="flex: 1;">'
        + "".join(spec_item(label, value) for label, value in fields)
        + "</div>"
        for fields in (left, right)
        if fields
    ]
    return (
        '<div class="box-horizontal" style="margin-top: 12px;">'
        + '<div class="separator"></div>'.join(columns)
        + "</div>"
    )


def usage_bar(percent: float, level: str, height: int = 8) -> str:
    """A bar filled to percent in level's color ("success", "warning", "error")."""
    return (
        f'<div class="usage-bar" style="flex: 1; height: {height}px;">'
        f'<div class="progress" style="width: {percent}%; height: 100%; '
        f'background: var(--{level}-color);"></div></div>'
    )


def info_rows(fields: list[tuple[str, str]]) -> str:
    """One "label  value" line per field."""
    return "".join(
        f'<div class="box-horizontal" style="margin-bottom: 4px;"><div class="dim-label" style="width: 120px;">{label}</div><div>{value}</div></div>'
        for label, value in fields
    )


def no_data(message: str) -> str:
    """Render empty state."""
    return f'<div class="card"><div class="dim-label" style="text-align: center; padding: 20px;">{message}</div></div>'


def info_link(chip_id: str, dev_type: str, device_name: str) -> str:
    """Return an "info" link to the device's Linux Hardware page, or "" without an id.

    device_name arrives escaped for text; the link's accessible name repeats it,
    since a page of links all named "info" tells a screen reader nothing.
    """
    url = linux_hardware_url(dev_type, chip_id)
    if not url:
        return ""
    hint = html_utils.escape(
        _(
            "View device info on Linux Hardware Database\n"
            "See driver compatibility and troubleshooting tips"
        )
    )
    label = html_utils.escape(
        _("{device} on the Linux Hardware Database").format(
            device=html_utils.unescape(device_name)
        )
    )
    return f'<a href="{url}" class="info-btn" target="_blank" title="{hint}" aria-label="{label}">{_("info")}</a>'


def expander(
    title: str, content: str, expanded: bool = False, flat: bool = False
) -> str:
    """Create a collapsible details/summary element."""
    cls = "flat-expander" if flat else ""
    open_attr = "open" if expanded else ""
    return f"""
    <details class="{cls}" {open_attr}>
        <summary>{html_utils.escape(title, quote=False)}</summary>
        <div>{content}</div>
    </details>
    """


def terminal_block(title: str, content: str) -> str:
    """A titled block of command output, keyboard-scrollable."""
    return f"""
            <div class="card terminal-card">
                <div class="terminal-title">{title}</div>
                <div class="terminal-text" tabindex="0" role="region" aria-label="{title}">{content}</div>
            </div>
            """


def device_card(
    name: str,
    left: list[tuple[str, str]],
    right: list[tuple[str, str]],
    device: dict[str, Any],
    badge: str = "",
) -> str:
    """A device card: title, badge, database link and two columns."""
    link = info_link(device.get("chip_id", ""), database_kind(device), name)
    return f"""
    <div class="card" style="margin-bottom: 16px;">
        <div class="box-horizontal" style="justify-content: space-between; align-items: center;">
            <h3 class="title-4">{name}</h3>
            <div style="display: flex; gap: 8px; align-items: center;">
                {badge}
                {link}
            </div>
        </div>
        {spec_columns(left, right)}
    </div>
    """
