# Cambios

## 1.1.0 — contrato de KASAII del 17 de diciembre

- Licencia GPL-3.0-or-later: `LICENSE`, cabeceras SPDX, `THIRD_PARTY.md` y `license` en `kasaii.json`.
- El entorno `.venv` se crea con `KASAII_PYTHON` cuando KASAII lo indica.
- Python ya no figura en `requirements.programs` (lo pone KASAII), así que la calculadora no va al grupo «extra».
- Windows: el parámetro del instalador es `-Target` (antes `-Home`, reservado en PowerShell).
- Traducciones en `i18n/en.json`, `fr.json` e `it.json` con el español como clave, y `tools/check_i18n.py`,
  que falla si falta o sobra una clave. Un idioma desconocido se trata como inglés; sin `KASAII_LANG`, inglés.
- «Erreur : …» con el espacio del francés.
- README en español, inglés, francés e italiano; documentación técnica en `docs/desarrollo.md`.
- `.gitattributes` (LF en `.sh`, CRLF en `.bat`/`.ps1`), prueba de humo multiplataforma (`tools/smoke_test.py`)
  y CI en Ubuntu x64 y ARM64, macOS y Windows.
- `install.bat` ya no hace `pause` cuando lo llama otro programa.

## 1.0.0 — primera versión para la tienda de KASAII

- Ficha de la tienda (`kasaii.json`) e icono (`assets/icon.svg`).
- Español, inglés, francés e italiano: mensajes del instalador, errores de la herramienta
  (según `X-Kasaii-Lang` / `Accept-Language` en cada llamada) y descripción para el modelo.
- `mcp.json` con `icon` y `display_name` / `description` por idioma.
- Instalador común en Python para Linux, macOS y Windows (`install.sh`, `install.ps1`, `install.bat`):
  `--home` / `-Home`, no interactivo con `-y` o `KASAII=1`, reinstalable encima.
- Sin servicios por defecto; quita `maple-calc-mcp.service` y los de versiones anteriores.
- Lanzadores `start-mcp-calculator.sh` / `.bat`; el servidor abre el puerto antes de escribir `mcp.json`.
- Autenticación bearer opcional con `MCP_CALCULATOR_TOKEN` en `mcp-calculator.env`.
- Corregido antes de publicar: el servidor se caía al arrancar con el `mcp.json` por idiomas
  (`TypeError: unhashable type: 'dict'`); `round(x, 1e999999)` lo bloqueaba unos 40 s.
  La herramienta se ejecuta en otro hilo y `--selftest` (que lanza el instalador) comprueba
  ahora la reescritura de `mcp.json`, una llamada real a la herramienta y que las expresiones
  extremas respondan al momento.
