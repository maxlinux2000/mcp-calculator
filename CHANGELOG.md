# Cambios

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
