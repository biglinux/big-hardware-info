"""AI Help section: a searchable list of ready-made chatbot prompts.

An intro, a search entry that filters by title, keyword and category, and
one preferences group per category; a row opens an editor to adjust and
copy the prompt.
"""

from __future__ import annotations

import gi

gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, GLib, Gtk

from big_hardware_info.ai_prompts import (
    CATEGORIES,
    Prompt,
    build_full_check_prompt,
    build_prompts,
    detect_reply_language,
)
from big_hardware_info.i18n import _
from big_hardware_info.ui import builders as ui
from big_hardware_info.ui.renderers.base import SectionRenderer


class AiHelpRenderer(SectionRenderer):
    """Render didactic intro + searchable, grouped list of prompts."""

    def render(self) -> None:
        lang = detect_reply_language()
        cached = self.window.ai_prompts
        if cached is None or cached[0] is not self.data:
            cached = (
                self.data,
                build_prompts(self.data),
                build_full_check_prompt(self.data),
            )
            self.window.ai_prompts = cached
        _data, prompts, full_check_prompt = cached

        self.container.append(self._build_intro(lang, len(prompts)))
        full_check = Adw.PreferencesGroup()
        full_check.add(self._build_row(full_check_prompt))
        self.container.append(full_check)
        search_entry = self._build_search_entry()
        self.container.append(search_entry)

        groups, rows = self._build_groups(prompts)
        groups_box = ui.box(vertical=True, spacing=24)
        for group in groups.values():
            groups_box.append(group)

        expander = ui.expander(_("Show prompt list (%d available)") % len(prompts))
        expander.set_expanded(False)
        expander.set_child(groups_box)
        self.container.append(expander)

        search_entry.connect(
            "search-changed",
            lambda entry: self._on_search_changed(
                groups,
                rows,
                expander,
                entry.get_text(),
            ),
        )

    def _on_search_changed(
        self,
        groups: dict[str, Adw.PreferencesGroup],
        rows: list[tuple[str, Adw.ActionRow, str]],
        expander: Gtk.Expander,  # noqa: TID251 a type, built by ui.expander
        query: str,
    ) -> None:
        needle = query.strip().lower()
        shown_categories = set()
        for category, row, search_text in rows:
            visible = needle in search_text
            row.set_visible(visible)
            if visible:
                shown_categories.add(category)
        for category, group in groups.items():
            group.set_visible(category in shown_categories)
        if needle:
            expander.set_expanded(True)

    # intro

    def _build_intro(self, lang: str, count: int) -> Gtk.Widget:
        wrapper = ui.box(vertical=True, spacing=8)
        wrapper.set_margin_bottom(8)

        heading = ui.heading(_("AI Help: ready prompts"), selectable=False)
        heading.set_xalign(0)

        subtitle = ui.label(
            _(
                "%(n)d ready prompts for common Linux desktop issues "
                "(Wi-Fi, suspend, GPU, audio, updates…). Click a row to "
                "review and copy. Replies in %(lang)s; sensitive data "
                "(MAC, IP, serial) is removed before sharing."
            )
            % {"n": count, "lang": lang},
            css_classes=["dimmed"],
            selectable=True,
            wrap=True,
        )
        subtitle.set_xalign(0)

        wrapper.append(heading)
        wrapper.append(subtitle)
        return wrapper

    def _build_search_entry(self) -> Gtk.SearchEntry:
        entry = Gtk.SearchEntry()
        hint = _("Filter prompts (e.g. wifi, suspend, nvidia, pacman)…")
        entry.set_placeholder_text(hint)
        entry.update_property([Gtk.AccessibleProperty.LABEL], [hint])
        return entry

    # groups

    def _build_groups(
        self,
        prompts: list[Prompt],
    ) -> tuple[dict[str, Adw.PreferencesGroup], list[tuple[str, Adw.ActionRow, str]]]:
        """One group per category, and each row with its category and search text."""
        groups: dict[str, Adw.PreferencesGroup] = {}
        for cat in CATEGORIES:
            group = Adw.PreferencesGroup()
            group.set_title(GLib.markup_escape_text(cat.title))
            group.set_description(GLib.markup_escape_text(cat.description))
            groups[cat.key] = group

        rows = []
        for prompt in prompts:
            group = groups.get(prompt.category)
            if group is None:
                continue
            row = self._build_row(prompt)
            group.add(row)
            search_text = " ".join(
                (prompt.title, prompt.summary, prompt.category, *prompt.keywords)
            ).lower()
            rows.append((prompt.category, row, search_text))

        filled = {category for category, _row, _text in rows}
        for category, group in groups.items():
            group.set_visible(category in filled)
        return groups, rows

    def _build_row(self, prompt: Prompt) -> Adw.ActionRow:
        row = Adw.ActionRow()
        row.set_use_markup(False)
        row.set_title(prompt.title)
        row.set_subtitle(prompt.summary)
        row.set_activatable(True)

        copy_btn = ui.copy_button(
            tooltip=_("Copy prompt to clipboard"),
            on_click=lambda _b, p=prompt: self.copy_to_clipboard(p.body),
        )
        copy_btn.set_valign(Gtk.Align.CENTER)
        row.add_suffix(copy_btn)

        edit_btn = Gtk.Button.new_from_icon_name("document-edit-symbolic")
        edit_btn.set_tooltip_text(_("Open editor / preview"))
        edit_btn.set_valign(Gtk.Align.CENTER)
        edit_btn.add_css_class("flat")
        edit_btn.connect(
            "clicked",
            lambda _b, p=prompt: self._open_dialog(p),
        )
        row.add_suffix(edit_btn)

        row.connect("activated", lambda _r, p=prompt: self._open_dialog(p))

        return row

    # dialog

    def _open_dialog(self, prompt: Prompt) -> None:
        dialog = Adw.Dialog()
        dialog.set_title(prompt.title)
        dialog.set_content_width(720)
        dialog.set_content_height(560)

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle.new(prompt.title, prompt.summary))
        toolbar.add_top_bar(header)

        body_box = ui.box(vertical=True, spacing=8)
        body_box.set_margin_top(12)
        body_box.set_margin_bottom(12)
        body_box.set_margin_start(12)
        body_box.set_margin_end(12)

        hint = ui.label(
            _("Edit the <fill in> placeholders, then press Copy. Reply in %(lang)s.")
            % {"lang": detect_reply_language()},
            css_classes=["dimmed"],
            wrap=True,
        )
        hint.set_xalign(0)
        body_box.append(hint)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)

        text_view = Gtk.TextView()
        text_view.set_monospace(True)
        text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        text_view.set_top_margin(8)
        text_view.set_bottom_margin(8)
        text_view.set_left_margin(8)
        text_view.set_right_margin(8)
        buffer = text_view.get_buffer()
        buffer.set_text(prompt.body)

        scrolled.set_child(text_view)
        body_box.append(scrolled)

        action_row = ui.row(spacing=8)
        reset_btn = Gtk.Button.new_with_label(_("Reset"))
        reset_btn.set_tooltip_text(_("Restore the original template"))
        reset_btn.connect(
            "clicked",
            lambda _b, b=buffer, body=prompt.body: b.set_text(body),
        )
        action_row.append(reset_btn)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        action_row.append(spacer)

        close_btn = Gtk.Button.new_with_label(_("Close"))
        close_btn.connect("clicked", lambda _b: dialog.close())
        action_row.append(close_btn)

        copy_btn = Gtk.Button.new_with_label(_("Copy"))
        copy_btn.add_css_class("suggested-action")

        pending = [0]

        def restore(button: Gtk.Button) -> bool:
            pending[0] = 0
            button.set_label(_("Copy"))
            return GLib.SOURCE_REMOVE

        def copy_and_confirm(button: Gtk.Button, b=buffer) -> None:
            self._copy_buffer(b)
            button.set_label(_("Copied to clipboard"))
            if pending[0]:
                GLib.source_remove(pending[0])
            pending[0] = GLib.timeout_add_seconds(ui.COPIED_SECONDS, restore, button)

        copy_btn.connect("clicked", copy_and_confirm)
        action_row.append(copy_btn)
        body_box.append(action_row)

        toolbar.set_content(body_box)
        dialog.set_child(toolbar)

        dialog.present(self.window)

    def _copy_buffer(self, buffer: Gtk.TextBuffer) -> None:
        start, end = buffer.get_bounds()
        text = buffer.get_text(start, end, True)
        self.copy_to_clipboard(text)
