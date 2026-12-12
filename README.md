> [!WARNING]
> # WORK IN PROGRESS. DO NOT USE WITH REAL FUNDS.
>
> This is an unfinished port of Krux to ESP32-P4 touch boards. It is not a Krux release. It is here for testing and review only.
>
> - Seeds stored on the board are not protected from someone who has the board and a USB cable. Flash encryption and secure boot are not set up yet.
> - Do not use a mnemonic made with these boards' cameras. The randomness checks are not finished for every camera.
> - Use test mnemonics and testnet only. Krux starts on mainnet, so choose testnet under Settings, Default Wallet, Network first.

# Krux on ESP32-P4 touch boards

[Krux](https://github.com/selfcustody/krux) is open source firmware that turns off the shelf boards into airgapped bitcoin signing devices. Krux itself runs on Kendryte K210 boards. This branch runs the same Krux code, from version 26.11.0, on boards with an ESP32-P4 chip and a touch screen, with new looking pages.

For Krux on a K210 board, and for how Krux works, go to [selfcustody/krux](https://github.com/selfcustody/krux) and its [documentation](https://selfcustody.github.io/krux/). Nothing on this page applies to those boards.

<p align="center">
<img src="docs/img/esp32p4/pages.png" alt="The opening menu, the wallet menu, a 24 word test mnemonic and the page after signing">
</p>

## Boards

| Board | Name to build it with | Screen | Camera | State |
| --- | --- | --- | --- | --- |
| Waveshare ESP32-P4-WIFI6-Touch-LCD-3.5 | `KRUX_P4_WS35` | 320x480 | OV5647 | Runs, tested by hand |
| Guition JC4880P443C, 4.3 inch | `KRUX_P4_GUITION43` | 480x800 | OV02C10 | Runs, being tested |
| Waveshare ESP32-P4-WIFI6-Touch-LCD-4.3 | `KRUX_P4_WS43` | 480x800 | OV5647 | Builds, never run on a board |
| Waveshare ESP32-P4-WIFI6-Touch-LCD-5 | `KRUX_P4_WS5` | 720x1280 | OV5647 | Builds, never run on a board |

An image only fits the board it was built for. The images are for ESP32-P4 chips older than revision 3.

These boards also carry a Wi-Fi and Bluetooth chip. Krux does not use it. The firmware holds that chip in reset from the start, and the build fails if any network code ends up in the image.

## What is different from Krux on a K210

- Every page is laid out for touch.
- The languages are English, German, Spanish, French, Dutch, Portuguese, Russian, Turkish and Vietnamese. Text that is new in this port is in English only.

Not there yet

- Flash encryption and secure boot
- The tamper check, and firmware updates from an SD card
- Scanning a Tinyseed, OneKey KeyTag or binary grid with the camera
- Battery level on the 4.3 and 5 inch boards
- Japanese, Korean and Chinese

Printers are not supported on these boards.

## Build

You need git and Docker. The build has only been run on a Mac so far.

```bash
git clone --recurse-submodules -b p4/port https://github.com/kkdao/krux krux-p4
cd krux-p4
./firmware/esp32p4/build.sh KRUX_P4_WS35
```

The first build of a board takes about 20 minutes, later ones a few. It runs in a fixed ESP-IDF 6.1 image, so nothing else has to be installed. The files end up in `firmware/esp32p4/micropython/ports/esp32/build-KRUX_P4_WS35`.

## Flash

Flashing replaces the firmware that is on the board now. Connect the board with a USB cable and find its port, for example with `ls /dev/cu.usb* /dev/cu.wch*` on a Mac. [esptool](https://github.com/espressif/esptool) does the rest. This runs it through [uv](https://docs.astral.sh/uv/). Put your board's port in place of `PORT`.

```bash
cd firmware/esp32p4/micropython/ports/esp32/build-KRUX_P4_WS35
uvx esptool --chip esp32p4 -p PORT -b 460800 write-flash --flash-mode dio --flash-freq 80m --flash-size 16MB 0x2000 bootloader/bootloader.bin 0x8000 partition_table/partition-table.bin 0x10000 micropython.bin
```

Settings and encrypted mnemonics stored on the board stay there when you flash a newer image. Tools, Erase User's Data wipes them.

## Tests

The tests run on a computer, without a board. [uv](https://docs.astral.sh/uv/) installs what they need, and the second line needs a C compiler and `make`.

```bash
uv sync --frozen
uv run poe secp256k1-build
uv run poe test
```

The scripts in [firmware/esp32p4/boardtests](firmware/esp32p4/boardtests) run on a connected board. This one checks the signing code against known answers.

```bash
uv run --no-project --with pyserial python firmware/esp32p4/tools/run_on_board.py PORT firmware/esp32p4/boardtests/test_crypto.py
```

## Where things are

| Folder | What is in it |
| --- | --- |
| [src/krux](src/krux) | Krux. The new pages are in the files ending in `_p4.py` |
| [firmware/esp32p4/boards](firmware/esp32p4/boards) | What each board has and how it is built |
| [firmware/esp32p4/components](firmware/esp32p4/components) | Screens, power and cameras |
| [firmware/esp32p4/cmodules](firmware/esp32p4/cmodules) | The C modules Krux calls. `portable` holds the ones it shares with K210 boards |
| [firmware/esp32p4/patches](firmware/esp32p4/patches) | What is changed in MicroPython |
| [firmware/esp32p4/fonts](firmware/esp32p4/fonts) and [icons](firmware/esp32p4/icons) | Fonts and icons, and the scripts that make them |

# Powered by
- [Krux](https://github.com/selfcustody/krux) and everything it is built on
- [embit](https://embit.rocks/), a bitcoin library for Python 3 and MicroPython
- [MicroPython](https://github.com/micropython/micropython) on Espressif's [ESP-IDF](https://github.com/espressif/esp-idf)
- [LVGL](https://github.com/lvgl/lvgl), which draws the screen
- [kiss-signer](https://github.com/DIYbitcoin/kiss-signer), where the board files come from

The code is under the [MIT license](LICENSE.md), like Krux.

# Contributing
Issues and pull requests welcome! Let's make this as good as it can be.

Feel free to start a [new discussion](https://github.com/selfcustody/krux/discussions) or an [issue](https://github.com/selfcustody/krux/issues) for work. When making your pull request, explain what it solves, ideally each PR should focus on solving one issue (exceptions can be made if the work is related or tightly coupled).

**Note for PR's**: Checkout and branch off of the `develop` branch, please also make sure to explicitly target `develop`; `main` is the default branch for the latest version and also for downloading and installing Krux from source.

# Support
For technical support installing or using Krux, you can join our [Telegram chat](https://t.me/KruxDIY). Follow us on [X (Twitter)](https://x.com/selfcustodykrux) or send a message to the [Bitcoin Forum](https://bitcointalk.org/index.php?topic=5489022.0). Also check out the [DIYbitcoin chat](https://t.me/diybitcoin) on Telegram, a broader community of tinkerers, builders and hackers!

Please do not use issues for support requests. If necessary, you can use our [Discussions](https://github.com/selfcustody/krux/discussions) to post your question here on GitHub.
