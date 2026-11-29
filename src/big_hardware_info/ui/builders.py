"""Widget builders shared by the window's sections."""

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from big_hardware_info.i18n import _
from big_hardware_info.section_fields import usage_level


def card(
    vertical: bool = True, spacing: int = 12, css_classes: list[str] | None = None
) -> Gtk.Box:
    """Create a styled card container."""
    box = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL
        if vertical
        else Gtk.Orientation.HORIZONTAL,
        spacing=spacing,
    )
    box.add_css_class("card")
    for cls in css_classes or []:
        box.add_css_class(cls)
    return box


def label(
    text: str,
    css_classes: list[str] | None = None,
    halign: Gtk.Align = None,
    wrap: bool = False,
    selectable: bool = False,
    xalign: float | None = None,
    hexpand: bool = False,
) -> Gtk.Label:
    """Create a styled label."""
    lbl = Gtk.Label(label=text)
    for cls in css_classes or []:
        lbl.add_css_class(cls)
    if halign is not None:
        lbl.set_halign(halign)
    if xalign is not None:
        lbl.set_xalign(xalign)
    if wrap:
        lbl.set_wrap(True)
    if selectable:
        lbl.set_selectable(True)
    if hexpand:
        lbl.set_hexpand(True)
    return lbl


def title(text: str, level: int = 4) -> Gtk.Label:
    """Create a title label."""
    return label(text, css_classes=[f"title-{level}"], halign=Gtk.Align.START)


def dim_label(text: str, caption: bool = False) -> Gtk.Label:
    """Create a dim (secondary) label."""
    classes = ["dimmed"]
    if caption:
        classes.append("caption")
    return label(text, css_classes=classes, halign=Gtk.Align.START)


def heading(text: str, selectable: bool = True) -> Gtk.Label:
    """Create a heading label."""
    return label(
        text, css_classes=["heading"], halign=Gtk.Align.START, selectable=selectable
    )


def box(
    vertical: bool = True,
    spacing: int = 8,
    homogeneous: bool = False,
    margin_bottom: int = 0,
) -> Gtk.Box:
    """Create a generic box container."""
    b = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL
        if vertical
        else Gtk.Orientation.HORIZONTAL,
        spacing=spacing,
    )
    b.set_homogeneous(homogeneous)
    if margin_bottom:
        b.set_margin_bottom(margin_bottom)
    return b


def row(spacing: int = 12) -> Gtk.Box:
    """Create a horizontal row."""
    return box(vertical=False, spacing=spacing)


def icon(name: str, size: int = 24, css_class: str | None = None) -> Gtk.Image:
    """Create an icon image using bundled icons."""
    from big_hardware_info.bundled_icons import create_icon_image

    img = create_icon_image(name, size)
    if css_class:
        img.add_css_class(css_class)
    return img


def button(
    label_text: str | None = None,
    icon_name: str | None = None,
    css_classes: list[str] | None = None,
    tooltip: str | None = None,
    on_click: Callable | None = None,
) -> Gtk.Button:
    """Create a styled button."""
    if label_text:
        btn = Gtk.Button(label=label_text)
    else:
        btn = Gtk.Button()

    if icon_name:
        btn.set_icon_name(icon_name)

    for cls in css_classes or []:
        btn.add_css_class(cls)

    if tooltip:
        btn.set_tooltip_text(tooltip)

    if on_click:
        btn.connect("clicked", on_click)

    return btn


def flat_button(
    label_text: str | None = None,
    icon_name: str | None = None,
    tooltip: str | None = None,
    on_click: Callable | None = None,
) -> Gtk.Button:
    """Create a flat button."""
    return button(label_text, icon_name, ["flat"], tooltip, on_click)


# How long a copy button shows its check mark after copying.
_COPIED_SECONDS = 2


def copy_button(
    tooltip: str | None = None, on_click: Callable | None = None
) -> Gtk.Button:
    """A copy button that confirms the copy with a check mark for a moment."""
    tooltip = tooltip or _("Copy to clipboard")
    copy = flat_button(icon_name="edit-copy-symbolic", tooltip=tooltip)
    pending = [0]

    def restore(button: Gtk.Button) -> bool:
        pending[0] = 0
        button.set_icon_name("edit-copy-symbolic")
        button.set_tooltip_text(tooltip)
        button.remove_css_class("success")
        return GLib.SOURCE_REMOVE

    def clicked(button: Gtk.Button) -> None:
        if on_click:
            on_click(button)
        button.set_icon_name("object-select-symbolic")
        button.set_tooltip_text(_("Copied to clipboard"))
        button.add_css_class("success")
        if pending[0]:
            GLib.source_remove(pending[0])
        pending[0] = GLib.timeout_add_seconds(_COPIED_SECONDS, restore, button)

    copy.connect("clicked", clicked)
    return copy


def info_button(url: str, device: str, open_url: Callable[[str], None]) -> Gtk.Button:
    """The "info" button that opens a device's Linux Hardware Database page."""
    info = flat_button(
        label_text=_("info"),
        tooltip=_(
            "View device info on Linux Hardware Database\n"
            "See driver compatibility and troubleshooting tips"
        ),
        on_click=lambda _button: open_url(url),
    )
    info.set_valign(Gtk.Align.CENTER)
    # A screen reader lists every button "info" alike; the name tells them apart.
    # GtkButton names itself by its label through this relation, which wins over LABEL.
    info.reset_relation(Gtk.AccessibleRelation.LABELLED_BY)
    info.update_property(
        [Gtk.AccessibleProperty.LABEL],
        [_("{device} on the Linux Hardware Database").format(device=device)],
    )
    return info


def card_title(text: str, *widgets: Gtk.Widget, css_class: str = "heading") -> Gtk.Box:
    """A card's title with buttons (copy, info) at its end."""
    title_row = row(spacing=12)
    title_label = label(
        text, css_classes=[css_class], halign=Gtk.Align.START, wrap=True, hexpand=True
    )
    title_label.set_xalign(0)
    title_row.append(title_label)
    for widget in widgets:
        widget.set_valign(Gtk.Align.CENTER)
        title_row.append(widget)
    return title_row


def separator(
    vertical: bool = False, margins: tuple[int, int] | None = None
) -> Gtk.Separator:
    """Create a separator."""
    sep = Gtk.Separator(
        orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL
    )
    if margins:
        sep.set_margin_top(margins[0])
        sep.set_margin_bottom(margins[1])
    return sep


def meter(fraction: float, name: str, css_class: str) -> Gtk.ProgressBar:  # noqa: TID251 the owner
    """Create a bar showing a measured share, named for screen readers by what it measures."""
    bar = Gtk.ProgressBar()  # noqa: TID251 the owner
    bar.set_fraction(min(1.0, max(0.0, fraction)))
    bar.add_css_class(css_class)
    bar.update_property([Gtk.AccessibleProperty.LABEL], [name])
    return bar


def progress_bar(fraction: float, name: str) -> Gtk.Box:
    """Create a usage bar colored by its level, with its percentage beside it."""
    container = row(spacing=8)
    percent = fraction * 100
    bar = meter(fraction, name, usage_level(percent))
    bar.set_hexpand(True)
    container.append(bar)
    pct = Gtk.Label(label=f"{percent:.1f}%")
    pct.add_css_class("caption")
    pct.set_width_chars(6)
    container.append(pct)
    return container


def spec_item(label_text: str, value: str) -> Gtk.Box:
    """Create a spec item with label above value."""
    item = box(vertical=True, spacing=4)
    item.append(dim_label(label_text, caption=True))
    item.append(heading(str(value)))
    return item


def columns(
    left: list[tuple[str, str]],
    right: list[tuple[str, str]],
    item: Callable[[str, str], Gtk.Widget] | None = None,
) -> Gtk.Box:
    """Two columns of spec items split by a vertical separator.

    item builds each field's widget; spec_item when not given.
    """
    item = item or spec_item
    box_row = row(spacing=0)
    for index, fields in enumerate((left, right)):
        if not fields:
            continue
        if index and left:
            sep = separator(vertical=True)
            sep.set_margin_start(24)
            sep.set_margin_end(24)
            box_row.append(sep)
        column = box(vertical=True, spacing=12)
        column.set_hexpand(True)
        for label_text, value in fields:
            column.append(item(label_text, value))
        box_row.append(column)
    return box_row


def grid(row_spacing: int = 4, col_spacing: int = 16) -> Gtk.Grid:
    """Create a configured grid."""
    g = Gtk.Grid()
    g.set_row_spacing(row_spacing)
    g.set_column_spacing(col_spacing)
    return g


def device_card(
    name: str,
    left: list[tuple[str, str]],
    right: list[tuple[str, str]],
    *,
    on_copy: Callable[[], None],
    info_url: str = "",
    open_url: Callable[[str], None] | None = None,
    badges: tuple[Gtk.Widget, ...] = (),
    item: Callable[[str, str], Gtk.Widget] | None = None,
) -> Gtk.Box:
    """A device card: title, badges, info and copy buttons, two columns of fields."""
    buttons = list(badges)
    if info_url and open_url:
        buttons.append(info_button(info_url, name, open_url))
    buttons.append(
        copy_button(tooltip=_("Copy device info"), on_click=lambda _button: on_copy())
    )
    device = card()
    device.append(card_title(name, *buttons))
    if left or right:
        device.append(columns(left, right, item))
    return device


def compact_device_row(
    icon_name: str,
    name: str,
    details: list[str],
    *,
    on_copy: Callable[[], None],
    info_url: str = "",
    open_url: Callable[[str], None] | None = None,
) -> Gtk.Box:
    """One line per device for long lists (bridges, hubs): icon, name, details."""
    device_row = row(spacing=12)
    device_icon = icon(icon_name, 20)
    device_icon.add_css_class("dimmed")
    device_row.append(device_icon)

    text = box(vertical=True, spacing=4)
    text.set_hexpand(True)
    name_label = heading(name)
    name_label.set_wrap(True)
    name_label.set_xalign(0)
    text.append(name_label)
    if details:
        detail_label = label(
            " • ".join(details),
            css_classes=["dimmed", "caption"],
            halign=Gtk.Align.START,
            wrap=True,
        )
        detail_label.set_xalign(0)
        text.append(detail_label)
    device_row.append(text)

    device_row.append(
        copy_button(tooltip=_("Copy device info"), on_click=lambda _button: on_copy())
    )
    if info_url and open_url:
        device_row.append(info_button(info_url, name, open_url))
    return device_row


def action_card(
    icon_name: str,
    title_text: str,
    description: str,
    button_text: str,
    on_click: Callable,
) -> Gtk.Box:
    """Create an action card with icon, title, description and button."""
    card_box = card()
    card_box.add_css_class("lifted")

    # Header
    header = row(spacing=12)
    header.append(icon(icon_name, size=32, css_class="accent"))
    header.append(heading(title_text, selectable=False))
    header.get_last_child().set_hexpand(True)
    card_box.append(header)

    # Description
    desc = label(description, css_classes=["dimmed"], halign=Gtk.Align.START, wrap=True)
    desc.set_xalign(0)
    card_box.append(desc)

    # Pinned to the card's bottom: cards in one row share a height, and their
    # buttons line up even when the descriptions wrap to different lengths.
    btn_row = row()
    btn_row.set_vexpand(True)
    btn_row.set_valign(Gtk.Align.END)
    btn_row.set_halign(Gtk.Align.END)
    btn_row.append(
        button(button_text, css_classes=["suggested-action"], on_click=on_click)
    )
    card_box.append(btn_row)

    return card_box


def badge(text: str, style: str | None = None) -> Gtk.Label:
    """Create a badge/pill label."""
    b = Gtk.Label(label=text.upper())
    b.add_css_class("device-badge")
    b.add_css_class("caption")
    if style:
        b.add_css_class(f"{style}-badge")
    return b


def expander(title: str) -> Gtk.Expander:  # noqa: TID251 the owner
    """Create an expander that a screen reader names by its title alone."""
    widget = Gtk.Expander(label=title)  # noqa: TID251 the owner
    # Expanded, GTK would name it from all the text inside it.
    widget.update_property([Gtk.AccessibleProperty.LABEL], [title])
    return widget


def flow_box(
    max_per_line: int = 4,
    min_per_line: int = 2,
    row_spacing: int = 12,
    col_spacing: int = 12,
) -> Gtk.FlowBox:
    """Create a responsive flow box grid."""
    fb = Gtk.FlowBox()
    fb.set_selection_mode(Gtk.SelectionMode.NONE)
    fb.set_homogeneous(True)
    fb.set_max_children_per_line(max_per_line)
    fb.set_min_children_per_line(min_per_line)
    fb.set_row_spacing(row_spacing)
    fb.set_column_spacing(col_spacing)
    return fb


def progress_dialog(heading: str, body: str, close_label: str) -> Adw.AlertDialog:
    """A dialog with a spinner for work the person waits on.

    Its one response, close_label, closes it; the caller decides whether that
    cancels the work or only hides the dialog.
    """
    dialog = Adw.AlertDialog(heading=heading, body=body)
    spinner = Adw.Spinner()
    spinner.set_size_request(48, 48)
    spinner.set_margin_top(12)
    dialog.set_extra_child(spinner)
    dialog.add_response("close", close_label)
    dialog.set_close_response("close")
    return dialog


def no_data_label(message: str) -> Gtk.Label:
    """Create a centered 'no data' message."""
    lbl = dim_label(message)
    lbl.set_margin_top(32)
    lbl.set_margin_bottom(32)
    return lbl
