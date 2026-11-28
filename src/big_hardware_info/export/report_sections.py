"""The body of each report section, from the collected hardware data.

Each takes its section's data and the whole report data, and returns HTML.
"""

from __future__ import annotations

import contextlib
from typing import Any

from big_hardware_info.export.report_markup import (
    collapse_repeats,
    device_card,
    expander,
    highlight,
    info_link,
    info_rows,
    no_data,
    spec_columns,
    spec_item,
    terminal_block,
    usage_bar,
)
from big_hardware_info.i18n import _, labeled, ngettext
from big_hardware_info.section_fields import (
    audio_device,
    battery,
    battery_charge,
    battery_status,
    bluetooth_device,
    charge_level,
    command_outputs,
    compilers,
    cpu_overview,
    cpu_technical,
    gpu_device,
    graphics_stack,
    is_pci_infrastructure,
    is_system_usb,
    lsusb_chip_id,
    lsusb_device,
    machine,
    memory_array,
    memory_module,
    monitor,
    mounted_partitions,
    network_device,
    network_groups,
    package_counts,
    pci_device,
    pci_inxi_lookup,
    repository_urls,
    swap_area,
    swap_settings,
    system_overview,
    top_processes,
    usage_level,
    usb_device,
    webcam,
    webcams,
    without_percent,
)
from big_hardware_info.section_fields import drive as drive_fields


def summary_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render summary section matching GTK layout."""
    html = []

    # Access full data for summary
    full_data = report
    memory = full_data.get("memory", {})
    system = full_data.get("system", {})
    kernel = full_data.get("kernel", {})
    gpu = full_data.get("gpu", {})
    disk_usage = full_data.get("disk_usage", {})
    install_date_data = full_data.get("install_date", {})

    # Calculate RAM percent safely
    ram_used_str = memory.get("used", "0")
    ram_total_str = memory.get("total", "0")
    ram_percent = memory.get("used_percent", 0)

    # Try to parse from string if not available
    if not ram_percent and "(" in ram_used_str and "%" in ram_used_str:
        with contextlib.suppress(ValueError):
            ram_percent = float(ram_used_str.split("(")[1].split("%")[0])

    # Parse partition usage
    partition = disk_usage.get("device", "") or disk_usage.get("mount_point", "/")
    part_size = disk_usage.get("size", "Unknown")
    part_used = disk_usage.get("used", "Unknown")
    part_free = disk_usage.get("available", "Unknown")
    part_percent_str = disk_usage.get("use_percent", "0%")
    part_percent = 0
    if part_percent_str:
        with contextlib.suppress(ValueError):
            part_percent = float(str(part_percent_str).replace("%", "").strip())

    # Get Video info
    gpu_devices = gpu.get("devices", [])
    gpu_name = gpu_devices[0].get("name", "") if gpu_devices else ""

    # Get Install Date
    install_date = ""
    if isinstance(install_date_data, dict):
        install_date = install_date_data.get("estimate", "")
    if not install_date:
        install_date = system.get("install_date", "")

    # Get Kernel info
    kernel_version = ""
    if isinstance(kernel, dict):
        kernel_version = kernel.get("version", "")
    if not kernel_version:
        kernel_version = system.get("kernel", "")

    html.append(f"""
    <div class="box-horizontal" style="margin-bottom: 24px; gap: 16px;">
        <!-- Usage Overview Card (RAM + Partition) -->
        <div class="card" style="flex: 1;">
            <div class="title-4" style="margin-bottom: 12px;">{_("Usage Overview")}</div>
            
            <!-- Memory RAM -->
            <div class="box-vertical" style="margin-bottom: 12px;">
                <div class="box-horizontal" style="justify-content: space-between;">
                    <div class="dim-label">{labeled(_("Memory RAM"))}</div>
                    <div class="heading">{ram_total_str}</div>
                </div>
                <div class="box-horizontal" style="font-size: 0.85em; gap: 12px; margin-top: 4px;">
                    <span class="dim-label">{labeled(_("Used"))} {ram_used_str.split("(")[0].strip() if "(" in str(ram_used_str) else ram_used_str}</span>
                </div>
                <div style="margin-top: 6px;">{usage_bar(ram_percent, usage_level(ram_percent))}</div>
                <div class="caption dim-label" style="text-align: right; margin-top: 2px;">{ram_percent:.1f}%</div>
            </div>
            
            <div class="separator-horizontal"></div>
            
            <!-- Root Partition -->
            <div class="box-vertical" style="margin-top: 12px;">
                <div class="box-horizontal" style="justify-content: space-between;">
                    <div class="dim-label">{labeled(_("Root Partition"))}</div>
                    <div class="heading">{partition}</div>
                </div>
                <div class="box-horizontal" style="font-size: 0.85em; gap: 12px; margin-top: 4px;">
                    <span class="dim-label">{labeled(_("Size"))} {part_size}</span>
                    <span class="dim-label">{labeled(_("Used"))} {part_used}</span>
                    <span class="dim-label">{labeled(_("Free"))} {part_free}</span>
                </div>
                <div style="margin-top: 6px;">{usage_bar(part_percent, usage_level(part_percent))}</div>
                <div class="caption dim-label" style="text-align: right; margin-top: 2px;">{part_percent:.1f}%</div>
            </div>
        </div>
        
        <!-- System Info Card -->
        <div class="card" style="flex: 1;">
            <div class="title-4" style="margin-bottom: 12px;">{_("System Info")}</div>
            {spec_item(_("Distro"), system.get("distro", ""))}
            {spec_item(_("Video"), gpu_name) if gpu_name else ""}
            {spec_item(_("Install Date"), install_date) if install_date else ""}
            {spec_item(_("Kernel"), kernel_version)}
        </div>
    </div>
    """)

    return "\n".join(html)


def cpu_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render CPU section with complete information matching GTK."""
    model = data.get("model", "Unknown")
    html = []
    html.append(f"""
    <div class="card hero-card">
        <div class="hero-title">{model}</div>
        {spec_columns(*cpu_overview(data))}
    </div>
    """)

    # Cache Section
    cache_l1 = data.get("cache_l1", "")
    cache_l2 = data.get("cache_l2", "")
    cache_l3 = data.get("cache_l3", "")

    if cache_l1 or cache_l2 or cache_l3:
        cache_items = []
        for name, val in [("L1", cache_l1), ("L2", cache_l2), ("L3", cache_l3)]:
            if val:
                cache_items.append(f"""
                    <div class="card stat-card" style="text-align: center; padding: 12px;">
                        <div class="dim-label caption">{name}</div>
                        <div class="heading">{val}</div>
                    </div>
                """)

        html.append(f"""
        <div class="title-4" style="margin-top: 16px; margin-bottom: 8px;">{_("Cache")}</div>
        <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;">
            {"".join(cache_items)}
        </div>
        """)

    # Advanced Information (collapsed)
    core_speeds = data.get("core_speeds", {})
    flags = data.get("flags", "")
    vulnerabilities = data.get("vulnerabilities", [])

    tech_items = cpu_technical(data)

    has_advanced = core_speeds or flags or vulnerabilities or tech_items

    if has_advanced:
        adv_content = []

        # Technical Details
        if tech_items:
            tech_rows = "".join(
                [
                    f"""
                <div class="box-vertical" style="margin-bottom: 8px;">
                    <div class="caption dim-label">{k}</div>
                    <div>{v}</div>
                </div>
            """
                    for k, v in tech_items
                ]
            )
            adv_content.append(f"""
                <div style="margin-bottom: 16px;">
                    <div class="heading" style="margin-bottom: 8px;">{_("Technical Details")}</div>
                    <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px;">
                        {tech_rows}
                    </div>
                </div>
            """)

        # Thread Speeds
        if core_speeds:
            speeds_html = "".join(
                [
                    f"""
                <div class="core-box" style="text-align: center; padding: 8px; background: var(--surface-sunken); border-radius: 6px;">
                    <div class="caption dim-label">{_("Thread")} {num}</div>
                    <div class="core-speed">{speed} MHz</div>
                </div>
            """
                    for num, speed in sorted(core_speeds.items())
                ]
            )
            adv_content.append(f"""
                <div style="margin-bottom: 16px;">
                    <div class="heading" style="margin-bottom: 8px;">{_("Thread Speeds")} ({len(core_speeds)})</div>
                    <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(80px, 1fr)); gap: 8px;">
                        {speeds_html}
                    </div>
                </div>
            """)

        # CPU Flags
        if flags:
            flags_list = flags.split()
            adv_content.append(f"""
                <div style="margin-bottom: 16px;">
                    <div class="heading" style="margin-bottom: 8px;">{_("CPU Flags")} ({len(flags_list)})</div>
                    <div class="dim-label" style="font-family: monospace; font-size: 0.85em; word-wrap: break-word;">{flags}</div>
                </div>
            """)

        # Vulnerabilities
        if vulnerabilities:
            vuln_rows = ""
            for vuln in vulnerabilities:
                vuln_type = vuln.get("type", "")
                vuln_status = vuln.get("status", "")
                vuln_mitigation = vuln.get("mitigation", "")
                status_text = vuln_mitigation if vuln_mitigation else vuln_status
                status_class = (
                    "success-color"
                    if vuln_status == "Not affected"
                    else "warning-color"
                    if vuln_mitigation
                    else ""
                )
                vuln_rows += f"""
                    <div class="box-horizontal" style="gap: 12px; margin-bottom: 4px;">
                        <div style="width: 200px;">{vuln_type}</div>
                        <div style="flex: 1; color: var(--{status_class});" class="dim-label">{status_text}</div>
                    </div>
                """
            adv_content.append(f"""
                <div>
                    <div class="heading" style="margin-bottom: 8px;">{_("CPU Vulnerabilities")} ({len(vulnerabilities)})</div>
                    {vuln_rows}
                </div>
            """)

        html.append(expander(_("Advanced Information"), "".join(adv_content)))

    return "\n".join(html)


def gpu_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render GPU section with complete information matching GTK."""
    devices = data.get("devices", [])
    if not devices:
        return no_data(_("No GPU devices found"))

    html = []
    for device in devices:
        left, right = gpu_device(device, data)
        html.append(f"""
        <div class="card hero-card" style="margin-bottom: 16px;">
            <div class="box-horizontal" style="justify-content: space-between;">
                <div class="hero-title">{device.get("name", _("Unknown GPU"))}</div>
                <div style="display: flex; gap: 8px; align-items: center;">
                    {info_link(device.get("chip_id", ""), "pci")}
                    <div class="device-badge accent-badge">{device.get("vendor", "")}</div>
                </div>
            </div>
            {spec_columns(left, right)}
        </div>
        """)

    monitors = data.get("monitors", [])
    if monitors:
        html.append(
            f'<div class="title-4" style="margin-top: 16px; margin-bottom: 8px;">{_("Monitors")}</div>'
        )
    for monitor_data in monitors:
        name, fields = monitor(monitor_data)
        html.append(f"""
        <div class="card device-card" style="margin-bottom: 8px;">
            <div class="device-title" style="margin-bottom: 8px;">{name}</div>
            {info_rows(fields)}
        </div>
        """)

    sections = graphics_stack(data)
    if sections:
        html.append(
            expander(
                _("Advanced Information"),
                "".join(
                    f'<div style="margin-bottom: 16px;"><div class="heading" style="margin-bottom: 8px;">{title}</div>{info_rows(fields)}</div>'
                    for title, fields in sections
                ),
            )
        )
    return "\n".join(html)


def memory_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Memory section matching GTK layout."""
    html = []

    # Data extraction
    total = data.get("total", _("N/A"))
    used = data.get("used", _("N/A"))
    percent = data.get("used_percent", 0)

    # 1. Usage Bar Section
    html.append(f"""
    <div class="card" style="margin-bottom: 24px;">
        <div class="box-horizontal" style="justify-content: space-between; margin-bottom: 8px;">
            <div class="title-4">{_("Memory Usage")}</div>
            <div class="heading">{percent}%</div>
        </div>
        
        <div style="margin-bottom: 12px;">{usage_bar(percent, usage_level(percent), 12)}</div>
        
        <div class="box-horizontal" style="gap: 16px; font-size: 0.9em;">
            <span class="dim-label">{labeled(_("Total"))} <span style="color: var(--text-primary);">{total}</span></span>
            <span class="dim-label">{labeled(_("Used"))} <span style="color: var(--text-primary);">{used}</span></span>
        </div>
    </div>
    """)

    array = memory_array(data)
    if array:
        middle = (len(array) + 1) // 2
        html.append(f"""
        <div class="card" style="margin-bottom: 24px;">
            <div class="title-4">{_("General Information")}</div>
            {spec_columns(array[:middle], array[middle:])}
        </div>
        """)

    modules = [
        memory_module(module)
        for module in data.get("modules", [])
        if isinstance(module, dict)
    ]
    if modules:
        cards = "".join(
            f"""
            <div class="card memory-slot" style="border-left: 3px solid var(--accent-color);">
                <div class="heading" style="margin-bottom: 8px;">{title}</div>
                {info_rows(fields)}
            </div>
            """
            for title, fields in modules
        )
        html.append(
            expander(
                _("Memory Modules") + f" ({len(modules)})",
                f'<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px;">{cards}</div>',
            )
        )

    html.append(swap_cards(report.get("disk", {})))
    return "\n".join(html)


def swap_cards(disk: dict[str, Any]) -> str:
    """The kernel's swap settings and one card per swap area, as in the window."""
    settings = swap_settings(disk.get("swap_kernel", {}))
    areas = disk.get("swap", [])
    if not settings and not areas:
        return ""
    html = [
        f'<div class="title-4" style="margin: 16px 0 8px;">{_("Swap / ZRAM")}</div>'
    ]
    if settings:
        html.append(f"""
        <div class="card" style="margin-bottom: 8px;">
            <div class="device-title" style="margin-bottom: 8px;">{_("Kernel Settings")}</div>
            {info_rows(settings)}
        </div>
        """)
    for swap in areas:
        title, details = swap_area(swap)
        size = swap.get("size", "")
        size_badge = f'<div class="device-badge">{size}</div>' if size else ""
        percent = swap.get("used_percent", 0)
        usage = ""
        if isinstance(percent, (int, float)):
            used = without_percent(swap.get("used", ""))
            usage = f"""
            <div class="box-horizontal" style="align-items: center; gap: 12px; margin: 8px 0;">
                {usage_bar(percent, usage_level(percent))}
                <div class="dim-label">{labeled(_("Used"))} {used} ({percent:.1f}%)</div>
            </div>
            """
        html.append(f"""
        <div class="card" style="margin-bottom: 8px;">
            <div class="box-horizontal" style="justify-content: space-between; align-items: center;">
                <div class="device-title">{title}</div>
                {size_badge}
            </div>
            {usage}
            {info_rows(details)}
        </div>
        """)
    return "\n".join(html)


def disk_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Storage section with complete info matching GTK."""
    html = []
    drives = data.get("drives", [])

    partitions = mounted_partitions(data.get("partitions", []))

    if not drives and not partitions:
        return no_data(_("No storage drives found"))

    # Total Storage Summary
    total_size = data.get("total_size", "")
    used = data.get("used", "")
    used_percent = data.get("used_percent", 0)

    if total_size or used:
        html.append(f"""
        <div class="card" style="margin-bottom: 24px;">
            <div class="title-4" style="margin-bottom: 8px;">{labeled(_("Total Storage"))} {total_size}</div>
            <div class="box-horizontal" style="align-items: center; gap: 12px; margin-bottom: 4px;">
                {usage_bar(used_percent, usage_level(used_percent))}
                <div class="heading">{used_percent:.0f}%</div>
            </div>
            <div class="dim-label">{labeled(_("Used"))} {used}</div>
        </div>
        """)

    if drives:
        html.append(
            f'<div class="title-4" style="margin-bottom: 12px; margin-top: 16px;">{_("Storage Devices")}</div>'
        )

    for drive in drives:
        model = drive.get("model", _("Unknown Drive"))
        drive_type = drive.get("type", "")

        type_badge_class = (
            "success-badge"
            if "ssd" in drive_type.lower() or "nvme" in drive_type.lower()
            else ""
        )
        badge = (
            f'<div class="device-badge {type_badge_class}">{drive_type.upper()}</div>'
            if drive_type
            else ""
        )

        left, right = drive_fields(drive)

        html.append(f"""
        <div class="card" style="margin-bottom: 16px;">
            <div class="box-horizontal" style="justify-content: space-between; align-items: center; margin-bottom: 12px;">
                <div class="title-4">{model}</div>
                {badge}
            </div>
            
            {spec_columns(left, right)}
        </div>
        """)

    if partitions:
        html.append(
            expander(
                _("Mounted Partitions"),
                "\n".join(partition_item(part) for part in partitions),
            )
        )

    return "\n".join(html)


def system_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render System section with complete info matching GTK."""
    html = []

    distro = data.get("distro", "Linux")
    html.append(f"""
    <div class="card hero-card" style="margin-bottom: 16px;">
        <div class="hero-title">{distro}</div>
        {spec_columns(*system_overview(data, report.get("kernel", {})))}
    </div>
    """)

    compilers_text = compilers(data)
    if compilers_text:
        html.append(
            f'<div class="card">{spec_item(_("Compilers"), compilers_text)}</div>'
        )

    process_lists = top_processes(report.get("processes", {}))
    if process_lists:
        html.append(
            expander(
                _("Top Processes"),
                "".join(
                    f'<div class="heading" style="margin: 8px 0;">{title}</div>'
                    + info_rows(processes)
                    for title, processes in process_lists
                ),
            )
        )

    repos = report.get("repos", {})
    packages = package_counts(repos)
    urls = repository_urls(repos)
    if packages or urls:
        url_list = "".join(
            f'<div class="caption dim-label">{url}</div>' for url in urls
        )
        repository_list = (
            f'<div class="heading" style="margin: 8px 0;">{_("Active Repositories")}</div>{url_list}'
            if urls
            else ""
        )
        html.append(
            expander(
                _("Packages & Repositories"), info_rows(packages) + repository_list
            )
        )

    return "\n".join(html)


def machine_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Motherboard/Machine section."""
    html = []

    title, left, right = machine(data)
    html.append(f"""
    <div class="card hero-card" style="margin-bottom: 24px;">
        <div class="hero-title">{title}</div>
        {spec_columns(left, right)}
    </div>
    """)
    return "\n".join(html)


def audio_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Audio section."""
    devices = data.get("devices", [])
    if not devices:
        return no_data(_("No audio devices found"))
    return "\n".join(device_card(*audio_device(device), device) for device in devices)


def network_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Network section."""
    physical, virtual = network_groups(data)
    if not physical and not virtual:
        return no_data(_("No network devices found"))
    html = [network_card(device) for device in physical]
    if virtual:
        html.append(
            expander(
                _("Virtual Networks ({count})").format(count=len(virtual)),
                "\n".join(network_card(device) for device in virtual),
            )
        )
    return "\n".join(html)


def battery_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Battery section with two-column layout matching GTK."""
    html = []

    found = data.get("batteries", [])
    if not found:
        return no_data(_("No battery detected (Desktop system)"))

    for battery_data in found:
        title, left, right = battery(battery_data)
        charge = battery_charge(battery_data)
        status_text, status_style = battery_status(battery_data.get("status", ""))
        badge_class = f"{status_style}-badge" if status_style else ""
        badge = (
            f'<div class="device-badge {badge_class}">{status_text}</div>'
            if status_text
            else ""
        )
        html.append(f"""
        <div class="card" style="margin-bottom: 16px;">
            <div class="box-horizontal" style="justify-content: space-between; align-items: center; margin-bottom: 12px;">
                <div class="title-4">{title}</div>
                {badge}
            </div>
            <div class="box-horizontal" style="align-items: center; gap: 12px; margin-bottom: 12px;">
                {usage_bar(charge, charge_level(charge))}
                <div class="stat-value">{charge:.0f}%</div>
            </div>
            {spec_columns(left, right)}
        </div>
        """)

    return "\n".join(html)


def bluetooth_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Bluetooth section."""
    devices = data.get("devices", [])
    if not devices:
        return no_data(_("No Bluetooth devices detected"))
    return "\n".join(
        device_card(*bluetooth_device(device), {**device, "type": "USB"})
        for device in devices
    )


def usb_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render USB section preferring inxi data."""
    usb_inxi = report.get("usb_inxi", {})
    if usb_inxi.get("devices") or usb_inxi.get("hubs"):
        devices, hubs = usb_inxi.get("devices", []), usb_inxi.get("hubs", [])
        html = []
        if devices:
            html.append(
                f'<div class="title-4" style="margin-bottom: 12px;">{_("Connected Devices")}</div>'
            )
        html += [usb_card(*usb_device(device), device) for device in devices]
        if hubs:
            html.append(
                expander(
                    f"{_('USB Hubs & Controllers')} ({len(hubs)})",
                    "\n".join(usb_card(*usb_device(hub), hub) for hub in hubs),
                )
            )
        return "\n".join(html)

    devices = data.get("devices", [])
    if not devices:
        return no_data(_("No USB devices found"))
    regular = [device for device in devices if not is_system_usb(device)]
    system = [device for device in devices if is_system_usb(device)]
    html = [usb_card(*lsusb_device(device), device) for device in regular]
    if system:
        html.append(
            expander(
                ngettext(
                    "System USB Controllers ({count} device)",
                    "System USB Controllers ({count} devices)",
                    len(system),
                ).format(count=len(system)),
                "\n".join(usb_card(*lsusb_device(device), device) for device in system),
            )
        )
    return "\n".join(html)


def pci_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render PCI section using lspci data enriched with pci_inxi (same as GTK)."""
    html = []

    inxi_lookup = pci_inxi_lookup(report)
    devices = report.get("pci", {}).get("devices", [])

    if not devices:
        return no_data(_("No PCI devices detected"))

    important_devices = [d for d in devices if not is_pci_infrastructure(d)]
    infrastructure_devices = [d for d in devices if is_pci_infrastructure(d)]

    # Render important devices as standard cards
    if important_devices:
        for device in important_devices:
            html.append(pci_item(device, inxi_lookup))

    # Render infrastructure devices in a collapsible expander
    if infrastructure_devices:
        infra_html = []
        for device in infrastructure_devices:
            infra_html.append(pci_item(device, inxi_lookup))
        html.append(
            expander(
                ngettext(
                    "System Controllers & Bridges ({count} device)",
                    "System Controllers & Bridges ({count} devices)",
                    len(infrastructure_devices),
                ).format(count=len(infrastructure_devices)),
                "\n".join(infra_html),
            )
        )

    return "\n".join(html)


def webcam_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Webcam section."""
    cameras = webcams(report)
    if not cameras:
        return no_data(_("No webcams detected"))
    return "\n".join(
        device_card(*webcam(camera), {**camera, "type": "USB"}) for camera in cameras
    )


def printer_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Printers section with GTK-like display."""
    html = []
    queues = data.get("queues", [])
    raw = "\n".join(
        text for text in (data.get("printers", ""), data.get("status", "")) if text
    )

    if not queues and not raw:
        return no_data(_("No printers configured"))

    for printer in queues:
        status_text, status_class = {
            "printing": (_("Printing"), "warning-badge"),
            "disabled": (_("Disabled"), ""),
        }.get(printer["state"], (_("Idle"), "success-badge"))

        default_badge = ""
        if printer["name"] == data.get("default"):
            default_badge = f'<div class="device-badge success-badge" style="margin-left: 8px;">{_("Default")}</div>'

        html.append(f"""
        <div class="card device-card" style="margin-bottom: 8px;">
            <div class="box-horizontal" style="align-items: center; gap: 16px;">
                <div class="box-vertical" style="flex: 1;">
                    <div class="device-title">{printer["name"]}</div>
                </div>
                {default_badge}
                <div class="device-badge {status_class}">{status_text}</div>
            </div>
        </div>
        """)

    if raw:
        html.append(terminal_block(_("Printer Details"), raw))

    return "\n".join(html)


def sensors_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render Sensors section with complete info matching GTK."""
    html = []
    temps = data.get("temps", [])
    fans = data.get("fans", [])
    sensors_cmd = data.get("sensors_cmd", "")

    if not temps and not fans and not sensors_cmd:
        return no_data(_("No sensor data available"))

    if temps:
        html.append(
            f'<div class="title-4" style="margin-bottom: 12px;">{_("System Temperatures")}</div>'
        )
        html.append(
            '<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px; margin-bottom: 24px;">'
        )

        for temp in temps:
            val = temp.get("temp", temp.get("value", 0))
            if isinstance(val, str):
                try:
                    val = float(val.replace("°C", "").replace("C", "").strip())
                except ValueError:
                    val = 0

            color = "accent-color"
            if val > 80:
                color = "error-color"
            elif val > 60:
                color = "warning-color"

            # The parser names its own readings (CPU, Motherboard, GPU) with catalog
            # words; a sensor chip's name is not in the catalog and passes through.
            name = _(temp.get("name", temp.get("device", "Sensor")))

            html.append(f"""
            <div class="card stat-card">
                <div class="stat-label">{name}</div>
                <div class="stat-value" style="color: var(--{color});">{val}°C</div>
            </div>
            """)
        html.append("</div>")

    if fans:
        html.append(
            f'<div class="title-4" style="margin-bottom: 12px;">{_("Fan Speeds")}</div>'
        )
        html.append(
            '<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px; margin-bottom: 24px;">'
        )
        for fan in fans:
            speed = fan.get("speed", fan.get("value", _("N/A")))
            speed_str = (
                f"{speed} RPM" if isinstance(speed, (int, float)) else str(speed)
            )
            name = fan.get("name", "Fan")

            html.append(f"""
            <div class="card stat-card">
                <div class="stat-label">{name}</div>
                <div class="stat-value">{speed_str}</div>
            </div>
            """)
        html.append("</div>")

    # Detailed Sensor Data (sensors command output)
    if sensors_cmd:
        html.append(
            terminal_block(
                _("Detailed Sensor Data (sensors)"),
                highlight(sensors_cmd),
            )
        )

    return "\n".join(html)


def more_info_section(data: dict[str, Any], report: dict[str, Any]) -> str:
    """Render More Info section with all raw outputs matching GTK."""
    blocks = [
        terminal_block(title, highlight(collapse_repeats(text) if is_log else text))
        for title, text, is_log in command_outputs(report)
    ]
    if not blocks:
        return no_data(_("No additional information available"))
    return "\n".join(blocks)


def partition_item(part: dict[str, Any]) -> str:
    """One mounted partition: device, badges, mount points and usage bar."""
    dev, label, fs, size = part["dev"], part["label"], part["fs"], part["size"]
    used_clean, used_percent = part["used"], part["used_percent"]
    mount_display = ""
    if part["mount_points"]:
        mount_display = f'<div class="box-horizontal" style="margin-top: 4px;"><span class="caption dim-label" style="margin-right: 8px;">{labeled(_("Mounted on"))}</span><span>{", ".join(part["mount_points"])}</span></div>'

    # Build badges HTML
    badges_html = ""
    if label:
        badges_html += f'<div class="device-badge accent-badge">{label}</div>'
    if fs:
        badges_html += f'<div class="device-badge">{fs}</div>'

    # Build usage display string
    usage_display = (
        f"{labeled(_('Used'))} {used_clean} ({used_percent:.1f}%)"
        if used_clean
        else f"{used_percent:.1f}%"
    )

    return f"""
    <div class="card" style="margin-bottom: 8px;">
        <div class="box-horizontal" style="justify-content: space-between; align-items: center; margin-bottom: 8px;">
            <div class="heading" style="font-family: monospace;">{dev}</div>
            <div style="display: flex; gap: 8px; align-items: center;">
                {badges_html}
                <div class="dim-label" style="font-weight: 500;">{size}</div>
            </div>
        </div>
        
        <!-- Mount point -->
        {mount_display}
        
        <!-- Usage bar -->
        <div class="box-horizontal" style="align-items: center; gap: 12px;">
            {usage_bar(used_percent, usage_level(used_percent), 6)}
            <div class="dim-label" style="min-width: 100px; text-align: right;">{usage_display}</div>
        </div>
    </div>
    """


def network_card(device: dict[str, Any]) -> str:
    state = device.get("state", "")
    badge = ""
    if state:
        badge_class = "success-badge" if "up" in state.lower() else ""
        badge = f'<div class="device-badge {badge_class}">{state}</div>'
    return device_card(*network_device(device), device, badge)


def usb_card(name: str, left: list, right: list, device: dict[str, Any]) -> str:
    chip_id = device.get("chip_id") or lsusb_chip_id(device)
    return device_card(name, left, right, {"chip_id": chip_id, "type": "USB"})


def pci_item(device: dict[str, Any], inxi_lookup: dict[str, Any]) -> str:
    """Render a single PCI device card with driver from inxi_lookup (same as GTK)."""
    fields = pci_device(device, inxi_lookup.get(device.get("slot", ""), {}))
    return f"""
    <div class="card" style="margin-bottom: 12px;">
        <div class="box-horizontal" style="justify-content: space-between;">
            <div class="heading">{fields.name}</div>
            {info_link(fields.chip_id, "pci")}
        </div>
        {spec_columns(fields.left, fields.right)}
    </div>
    """


SECTION_BODIES = {
    "summary": summary_section,
    "cpu": cpu_section,
    "gpu": gpu_section,
    "memory": memory_section,
    "disk": disk_section,
    "system": system_section,
    "machine": machine_section,
    "audio": audio_section,
    "network": network_section,
    "battery": battery_section,
    "bluetooth": bluetooth_section,
    "usb": usb_section,
    "pci": pci_section,
    "webcam": webcam_section,
    "printer": printer_section,
    "sensors": sensors_section,
    "more_info": more_info_section,
}
