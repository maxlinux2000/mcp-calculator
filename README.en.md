🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md)

# MCP Calculator 🧮

## What it does

Language models, especially small ones, get arithmetic wrong. This MCP server gives them a calculator that
does the maths **for real**, with 60-digit decimal arithmetic: sums, powers, roots, logarithms,
trigonometry, rounding and factorials.

- **Safe:** it runs no code. It only understands numbers, operators and a fixed list of functions, with
  limits so that no calculation can make it hang.
- **Local:** it only listens on this computer (127.0.0.1), works offline and stores nothing.
- **In four languages:** Spanish, English, French and Italian, the same one KASAII uses.
- Works on Linux, macOS and Windows, on x64 and ARM64 processors.

Browser extensions (Page Assist, for example) can use it too. If you don't want that, turn on the token
(see "Initial setup").

## Screenshots

There are no screenshots yet.

## Installing from the KASAII store

In KASAII, open the MCP server store, look for **Calculator** and press **Install**. Nothing else is
needed: KASAII starts it by itself.

## Installing by hand

Download the code of the latest release and, from its folder:

| System | Command |
| --- | --- |
| Linux | `./install.sh` |
| macOS | `./install.sh` |
| Windows | double-click `install.bat` |

It installs into `~/IA/MCP/calculator/` (or `IA_DIR/MCP/calculator/`) without creating any service. When
it finishes, open KASAII or press ▶ in 🧠 → MCP servers.

Useful options: `-y` (no questions), `--status` (status), `--uninstall` (uninstall), `--lang es|en|fr|it`.
On Windows: `install.bat -Yes`, `-Status`, `-Uninstall`, `-Lang`. The full list is in
[docs/desarrollo.md](docs/desarrollo.md) (in Spanish).

## Initial setup

None is needed. Optionally you can require a token: install with `--token` (on Windows, `-Token`) and only
those who know it, such as KASAII, will be able to use it. The token is saved in `mcp-calculator.env`,
inside its folder.

## Tools

| Tool | What it does | Example question |
| --- | --- | --- |
| `calcular` | Evaluates a math expression with 60 digits of precision | "What is the square root of 2 to 20 decimal places?" |

It accepts `+ - * / ^ % //`, `sqrt`, `cbrt`, `exp`, `ln`, `log10`, `log2`, `log(x, base)`, `abs`, `floor`,
`ceil`, `round`, `factorial`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `sinh`, `cosh`, `tanh`,
`radians`, `degrees`, `min`, `max`, `pow` and the constants `pi` and `e`.

## Requirements

- **From KASAII:** nothing; KASAII provides Python.
- **By hand:** Python 3.10 or newer. On Debian and Ubuntu, also `python3-venv`. On macOS, Python from
  Homebrew (`brew install python`) or python.org; the one Apple ships does not work. On Windows, the one
  from python.org or the Microsoft Store.
- About 60 MB of disk and 50 MB of memory. It only uses the internet during installation, to download its
  Python libraries.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE) and, for the libraries downloaded during installation,
[THIRD_PARTY.md](THIRD_PARTY.md).
