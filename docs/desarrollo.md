# MCP Calculadora — documentación técnica

Cumple el *Contrato para servidores MCP* de KASAII. Este documento solo está en español.

## Estructura

Repositorio:

```text
kasaii.json             ficha de la tienda de KASAII
assets/icon.svg         icono de la ficha
install.sh              instalador Linux/macOS: busca Python (primero KASAII_PYTHON) y llama a installer/install.py
install.ps1 / .bat      instalador Windows (ídem)
installer/install.py    lógica común del instalador
i18n/en.json, fr.json, it.json   traducciones (el texto español es la clave)
requirements.txt        dependencias de Python
mcp.json                plantilla (solo se copia si no existe en el destino)
start-mcp-calculator.sh / .bat   lanzadores
src/server.py           el servidor
tools/check_i18n.py     comprueba las traducciones
tools/smoke_test.py     prueba de humo multiplataforma (arranca, llama y para como KASAII)
.github/workflows/test.yml   CI en Ubuntu x64 y ARM64, macOS y Windows
```

Carpeta instalada (`IA_DIR/MCP/calculator/`):

```text
mcp.json                  lo reescribe el servidor al arrancar
start-mcp-calculator.sh   lanzador Linux/macOS (lo usa KASAII)
start-mcp-calculator.bat  lanzador Windows (lo usa KASAII)
mcp-calculator.env        opcional: token y ajustes (CLAVE=valor)
kasaii.json               ficha (el servidor lee de aquí su versión)
i18n/                     traducciones
LICENSE, README.md
.venv/
src/server.py
```

## Opciones del instalador

| Linux / macOS | Windows | Qué hace |
| --- | --- | --- |
| `-y` | `-Yes` | No pregunta nada (también con `KASAII=1` en el entorno) |
| `--home DIR` | `-Target DIR` | Carpeta de destino (por defecto `IA_DIR/MCP/calculator`, o `KASAII_TARGET`) |
| `--token [T]` | `-Token` / `-TokenValue T` | Activa la autenticación bearer (genera un token si no se da) |
| `--service` | `-Service` | Además, arranque automático para usarlo sin KASAII (systemd `--user`, LaunchAgent o script de Inicio) |
| `--status` | `-Status` | Estado: lanzador, venv, url, si está en marcha, servicios |
| `--uninstall` | `-Uninstall` | Para el servidor y borra la carpeta y su arranque automático |
| `--dry-run` | `-DryRun` | Solo muestra qué haría |
| `--lang xx` | `-Lang xx` | Idioma de los mensajes: `es`, `en`, `fr` o `it` |
| `--ia-dir DIR` | `-IaDir DIR` | Carpeta base en lugar de `~/IA` |
| `--python RUTA` | `-Python RUTA` | Usa ese Python |

`--no-service` / `-NoService` se aceptan y no hacen nada. En Windows el parámetro es `-Target` porque
`$Home` es una variable reservada de PowerShell.

Python con el que se crea `.venv`: `--python`, si no `KASAII_PYTHON`, si no `PYTHON`, si no el primer
Python 3.10+ que encuentre (`py` en Windows; Homebrew y python.org en macOS).

El instalador es no interactivo con `-y` o `KASAII=1`, no usa `sudo`, quita los servicios de versiones
anteriores (`maple-calc-mcp.service`, LaunchAgents y tareas programadas con nombres conocidos), es
reinstalable encima (conserva `mcp.json`, `mcp-calculator.env` y `.kasaii-installed.json`) y termina con
código 0 solo si todo ha ido bien; si falla, la última línea dice por qué.

## Cómo arranca

- El lanzador ejecuta el servidor en primer plano (`exec` en el `.sh`). Registro por stdout/stderr; KASAII
  lo guarda en `IA_DIR/logs/mcp-calculator.log`.
- Puerto: el de la vez anterior (`mcp.json`); si está ocupado, el siguiente libre. Primero abre el puerto y
  después escribe `mcp.json` con la `url` real, de forma atómica, conservando `enabled`, `icon` y cualquier
  clave que no conozca.
- Una sola instancia por carpeta (`.server.lock`, con su PID en `.server.pid`): la segunda sale con código 2.
- Termina limpio con SIGTERM y tolera `taskkill /T /F`. No tiene procesos hijos ni guarda nada fuera de su
  carpeta.
- Cada cálculo va en su propio hilo: uno lento no frena a los demás.

## Idioma

| Dónde | Cómo se elige |
| --- | --- |
| Mensajes del instalador | `--lang`, si no `KASAII_LANG`, si no inglés |
| Errores de la herramienta | cabecera `X-Kasaii-Lang` o `Accept-Language` de cada llamada; si no viene, `KASAII_LANG` |
| Descripción de la herramienta (la lee el modelo) | `KASAII_LANG` al arrancar |
| `display_name` y `description` de `mcp.json` | tabla con los cuatro idiomas |

Un idioma que no es uno de los cuatro se trata como inglés. Si falta una traducción, se usa el inglés y
luego el español.

**Traducciones:** el código está escrito en español y las traducciones van en `i18n/en.json`, `fr.json` e
`it.json`, con el texto español como clave. Para añadir o cambiar un texto, cámbialo en el código y en los
tres ficheros, y ejecuta `python3 tools/check_i18n.py`: falla si a un idioma le falta o le sobra una clave,
si hay textos sin traducir o claves que ya no se usan, o si no coinciden los `{marcadores}`.

**Números:** el resultado de la herramienta usa siempre punto decimal (`sqrt(2) = 1.4142135624`), aunque el
contrato pide coma en `es`, `fr` e `it`. Es a propósito: el resultado lo lee el modelo y a menudo lo vuelve a
usar en otra cuenta, y la calculadora solo entiende el punto (la coma separa los argumentos, como en
`log(8, 2)`). El modelo se encarga de mostrarlo al usuario con el formato de su idioma.

## Seguridad

- No ejecuta código: analiza el árbol sintáctico de la expresión y solo admite números, operadores y una
  lista cerrada de funciones; rechaza nombres, atributos, listas, textos y lambdas.
- Límites de longitud (400 caracteres), complejidad (300 nodos), exponente (100 000), factorial (1000) y
  decimales de `round` (1000).
- Solo escucha en 127.0.0.1. Las peticiones con `Origin` de una web reciben 403; las de extensiones del
  navegador (`moz-extension://`, `chrome-extension://`…) se aceptan, para Page Assist. Con token, solo entra
  quien lo conoce.

## Configuración (`mcp-calculator.env`)

| Clave | Uso |
| --- | --- |
| `MCP_CALCULATOR_TOKEN` | Si existe, exige `Authorization: Bearer <token>`, y `mcp.json` declara `"auth": {"type": "bearer", "token_env": "MCP_CALCULATOR_TOKEN"}`. La WebUI de KASAII lo lee de aquí. |
| `MCP_PORT` | Puerto preferido (si no, el de la vez anterior; por defecto 10001). |
| `MCP_HOST` | Por defecto `127.0.0.1`. |

Las variables de entorno tienen prioridad sobre el fichero.

## Pruebas

```sh
python3 tools/check_i18n.py                         # traducciones
.venv/bin/python src/server.py --selftest           # cuentas, mcp.json, herramienta, expresiones extremas
python3 tools/smoke_test.py ~/IA/MCP/calculator     # arranque, llamadas y parada como KASAII
```

El instalador ejecuta `--selftest` al terminar. El CI (`.github/workflows/test.yml`) instala como la tienda,
pasa la prueba de humo, reinstala encima y desinstala en Ubuntu x64 y ARM64, macOS (con el `bash` 3.2 de
Apple) y Windows (con Windows PowerShell 5.1). No cubre macOS con Intel.

Con KASAII:

```sh
kasaii mcp list                         # "managed": true
kasaii mcp start calculator             # ✅ MCP … en http://127.0.0.1:<puerto>/mcp
kasaii mcp stop calculator
pgrep -fa "MCP/calculator"              # no debe quedar nada
kasaii services list                    # no debe aparecer ningún servicio suyo
```

## Publicar una versión

1. Cambia `version` en `kasaii.json` y añade la entrada en `CHANGELOG.md`.
2. Comprueba que el CI pasa en los cuatro sistemas.
3. Crea la etiqueta igual, con `v`: `git tag v1.1.0 && git push --tags`.
4. Cambia `ref` en el `catalog.json` de KASAII.
