# Big Hardware Info

![The Summary page: export and share cards, memory and root partition usage, and the system's distribution, GPU, install date and kernel.](docs/screenshot.png)

A GTK 4 and libadwaita application for BigLinux that shows a computer's
hardware and shares it as one HTML report or a link. Someone asking for help
on a forum can show their machine in one step.

## Install

On BigLinux, install the `big-hardware-info` package from the repositories:

```sh
sudo pacman -S big-hardware-info
```

Then open **Big Hardware Info** from the applications menu.

## Use

- The sidebar lists the categories (processor, graphics, memory, storage,
  network, audio, battery, Bluetooth, USB, PCI, webcams, printers, sensors);
  the search field filters them.
- **Export** saves an HTML report; **Share** uploads it to filebin.net and
  gives a link that stays up for 6 days. Both leave out serial numbers, disk
  UUIDs and MAC and IP addresses unless you choose to include them when
  exporting.
- The lock button reads the fields only the administrator can see (serial
  numbers, UUIDs, memory module details) after asking for the password.
- **AI Help** has ready-made prompts for common problems, each filled with
  this machine's details, to paste into a chatbot.
- Every card has a copy button for its fields.

From a terminal, without opening the window and always without serial
numbers, disk UUIDs, MAC or IP addresses:

- `big-hardware-info --save-report FILE` writes the HTML report to FILE.
- `big-hardware-info --upload-report` prints the filebin.net link.

Both exit with status 1 and an error on stderr when they fail.

## Requirements

GTK 4, libadwaita, Python with PyGObject, inxi, pciutils, usbutils, polkit
(the lock button and an export with sensitive data run inxi through pkexec)
and curl (Share).
lm_sensors and efibootmgr add the sensor readings and boot entries when
installed.

## Build from source

```sh
cd pkgbuild
makepkg -si
```

The tests run with `python3 -m pytest tests`; the ones that build widgets
need a display.

## Translations

The catalogs live in `locale/`, one `.po` file per language;
`locale/big-hardware-info.pot` is the template. The package ships the compiled
catalogs committed under `usr/share/locale`; after editing a `.po` file,
rebuild its `.mo` with
`msgfmt -o usr/share/locale/LANG/LC_MESSAGES/big-hardware-info.mo locale/LANG.po`
(a test fails while one is stale).

## License

GPL-3.0-or-later; see [LICENSE](LICENSE).
