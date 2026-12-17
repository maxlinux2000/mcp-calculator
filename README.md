🇪🇸 [Español](README.md) · 🇬🇧 [English](README.en.md) · 🇫🇷 [Français](README.fr.md) · 🇮🇹 [Italiano](README.it.md)

# MCP Calculadora 🧮

## Qué hace

Los modelos de lenguaje, sobre todo los pequeños, se equivocan con las cuentas. Este servidor MCP les da una
calculadora que hace las operaciones **de verdad**, con aritmética decimal de 60 dígitos: sumas, potencias,
raíces, logaritmos, trigonometría, redondeo y factoriales.

- **Segura:** no ejecuta código. Solo entiende números, operadores y una lista cerrada de funciones, con límites
  para que ninguna cuenta la deje colgada.
- **Local:** solo escucha en este equipo (127.0.0.1), funciona sin conexión y no guarda nada.
- **En cuatro idiomas:** español, inglés, francés e italiano, el mismo que use KASAII.
- Funciona en Linux, macOS y Windows, con procesadores x64 y ARM64.

Las extensiones del navegador (por ejemplo, Page Assist) también pueden usarla. Si no lo quieres, activa el
token (ver «Configuración inicial»).

## Capturas

Todavía no hay capturas.

## Instalación desde la tienda de KASAII

En KASAII, abre la tienda de servidores MCP, busca **Calculadora** y pulsa **Instalar**. No hace falta nada más:
KASAII la arranca sola.

## Instalación a mano

Descarga el código de la última versión y, desde su carpeta:

| Sistema | Orden |
| --- | --- |
| Linux | `./install.sh` |
| macOS | `./install.sh` |
| Windows | doble clic en `install.bat` |

Se instala en `~/IA/MCP/calculator/` (o en `IA_DIR/MCP/calculator/`) sin crear ningún servicio. Al terminar,
abre KASAII o pulsa ▶ en 🧠 → Servidores MCP.

Opciones útiles: `-y` (sin preguntas), `--status` (estado), `--uninstall` (desinstalar), `--lang es|en|fr|it`.
En Windows: `install.bat -Yes`, `-Status`, `-Uninstall`, `-Lang`. La lista completa está en
[docs/desarrollo.md](docs/desarrollo.md) (en español).

## Configuración inicial

No necesita ninguna. De forma opcional puedes exigir un token: instala con `--token` (en Windows, `-Token`) y
solo podrán usarla quienes lo conozcan, como KASAII. El token se guarda en `mcp-calculator.env`, dentro de su
carpeta.

## Herramientas

| Herramienta | Qué hace | Ejemplo de pregunta |
| --- | --- | --- |
| `calcular` | Calcula una expresión matemática con 60 dígitos de precisión | «¿Cuánto es la raíz cuadrada de 2 con 20 decimales?» |

Admite `+ - * / ^ % //`, `sqrt`, `cbrt`, `exp`, `ln`, `log10`, `log2`, `log(x, base)`, `abs`, `floor`, `ceil`,
`round`, `factorial`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `sinh`, `cosh`, `tanh`, `radians`, `degrees`,
`min`, `max`, `pow` y las constantes `pi` y `e`.

## Requisitos

- **Desde KASAII:** nada; KASAII pone el Python.
- **A mano:** Python 3.10 o superior. En Debian y Ubuntu, también `python3-venv`. En macOS, el Python de Homebrew
  (`brew install python`) o de python.org; el que trae Apple no sirve. En Windows, el de python.org o la
  Microsoft Store.
- Unos 60 MB de disco y 50 MB de memoria. Solo usa internet durante la instalación, para descargar sus
  librerías de Python.

## Licencia

GPL-3.0-or-later. Ver [LICENSE](LICENSE) y, para las librerías que se descargan al instalar,
[THIRD_PARTY.md](THIRD_PARTY.md).
