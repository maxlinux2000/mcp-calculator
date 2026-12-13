# MCP Calculadora (60 dígitos) 🧮

Servidor **Model Context Protocol** con una calculadora exacta (aritmética decimal de 60 dígitos).
Sirve para que el modelo **no calcule de cabeza** y no cometa errores aritméticos.

Funciona en **Linux, macOS y Windows**, en **español, inglés, francés e italiano**, y cumple el
*Contrato para servidores MCP* de KASAII: KASAII lo instala desde su tienda, lo arranca al abrirse
y lo para con ⏻ Apagar. No usa servicios en segundo plano.

## Requisitos del sistema

| Programa | Notas |
| --- | --- |
| **Python 3.10 o superior** | No lo trae el paquete. El instalador lo busca y, si falta, dice cómo instalarlo. |
| Debian/Ubuntu: **python3-venv** | Sin él, Python no puede crear el entorno virtual: `sudo apt install python3-venv`. |
| macOS | El `python3` de Apple (3.9) no sirve: `brew install python` o python.org. |
| Windows | python.org (marca «Add python.exe to PATH») o la Microsoft Store. |

Ocupa unos 60 MB (casi todo, el entorno virtual) y unos 50 MB de RAM en marcha.
Solo usa internet durante la instalación, para descargar sus dependencias de Python (`mcp`).

## Instalación

**Desde KASAII:** en la tienda de servidores MCP, botón *Instalar*. KASAII ejecuta, sin preguntas:

```sh
bash install.sh --home <IA_DIR>/MCP/calculator --no-service -y                  # Linux y macOS
powershell -ExecutionPolicy Bypass -File install.ps1 -Home <...> -NoService -Yes # Windows
```

**A mano:**

| Sistema | Orden |
| --- | --- |
| Linux y macOS | `./install.sh` |
| Windows | doble clic en `install.bat` (o `install.bat` en una consola) |

El instalador:

1. Copia el servidor y los dos lanzadores a `~/IA/MCP/calculator/` (o a la carpeta de `--home`; respeta `IA_DIR`).
2. Crea `.venv` e instala `requirements.txt`.
3. **No** crea ningún servicio ni arranca el servidor.
4. Si encuentra el servicio de una versión anterior (`maple-calc-mcp.service`, un LaunchAgent o una tarea programada), lo para y lo quita.
5. Si ya estaba instalado, actualiza el código y **conserva** `mcp.json`, `mcp-calculator.env` (token) y `.kasaii-installed.json`.

Termina con código 0 solo si todo ha ido bien; si falla, la última línea dice por qué.
Al terminar: **abre KASAII o pulsa ▶ en 🧠 → Servidores MCP**.

### Opciones

| Linux / macOS | Windows | Qué hace |
| --- | --- | --- |
| `-y` | `-Yes` | No pregunta nada (también con `KASAII=1` en el entorno) |
| `--home DIR` | `-Home DIR` | Carpeta de destino (por defecto `IA_DIR/MCP/calculator`, o `KASAII_TARGET`) |
| `--token [T]` | `-Token` / `-TokenValue T` | Activa la autenticación bearer (genera un token si no se da) |
| `--service` | `-Service` | Además, arranque automático **para usarlo sin KASAII** (systemd `--user`, LaunchAgent o script de Inicio) |
| `--status` | `-Status` | Estado: lanzador, venv, url, si está en marcha, servicios |
| `--uninstall` | `-Uninstall` | Para el servidor y borra la carpeta y su arranque automático |
| `--dry-run` | `-DryRun` | Solo muestra qué haría |
| `--lang xx` | `-Lang xx` | Idioma de los mensajes: `es`, `en`, `fr` o `it` |
| `--ia-dir DIR` | `-IaDir DIR` | Carpeta base en lugar de `~/IA` |
| `--python RUTA` | `-Python RUTA` | Usa ese Python |

`--no-service` / `-NoService` se aceptan y no hacen nada (ya es lo normal).

## Idioma

| Dónde | Cómo se elige |
| --- | --- |
| Mensajes del instalador | `--lang`, si no `KASAII_LANG`, si no el idioma del sistema, si no inglés |
| Errores de la herramienta | en cada llamada, cabecera `X-Kasaii-Lang` o `Accept-Language`; si no, `KASAII_LANG` al arrancar |
| Descripción de la herramienta (la lee el modelo) | `KASAII_LANG` al arrancar (KASAII reinicia el servidor al cambiar de idioma) |
| `display_name` y `description` de `mcp.json` | tabla con los cuatro idiomas |

## Estructura

Repositorio:

```text
kasaii.json             ficha de la tienda de KASAII
assets/icon.svg         icono de la ficha
install.sh              instalador Linux/macOS (busca Python y llama a installer/install.py)
install.ps1 / .bat      instalador Windows (ídem)
installer/install.py    lógica común del instalador y sus mensajes en 4 idiomas
requirements.txt        dependencias de Python
mcp.json                plantilla (solo si no existe en el destino)
start-mcp-calculator.sh / .bat   lanzadores
src/server.py           el servidor
```

Carpeta instalada:

```text
~/IA/MCP/calculator/
├── mcp.json                  lo reescribe el servidor al arrancar
├── start-mcp-calculator.sh   lanzador Linux/macOS (lo usa KASAII)
├── start-mcp-calculator.bat  lanzador Windows (lo usa KASAII)
├── mcp-calculator.env        opcional: token y ajustes (CLAVE=valor)
├── kasaii.json               ficha (el servidor lee de aquí su versión)
├── .venv/
└── src/server.py
```

## Cómo arranca

- El lanzador ejecuta el servidor **en primer plano** (`exec` en el `.sh`). Registro por stdout/stderr; KASAII lo guarda en `~/IA/logs/mcp-calculator.log`.
- Puerto: el de la vez anterior (`mcp.json`); si está ocupado, el siguiente libre. **Primero abre el puerto y después escribe `mcp.json`** con la `url` real, de forma atómica, conservando `enabled`, `icon` y cualquier clave que no conozca.
- Una sola instancia por carpeta (`.server.lock`, con su PID en `.server.pid`): la segunda sale con un error claro.
- Termina limpio con SIGTERM / Ctrl+C y tolera `taskkill /T /F` en Windows. No tiene procesos hijos.
- No guarda nada fuera de su carpeta.

Comprobación rápida sin arrancar: `.venv/bin/python src/server.py --selftest`.

## Seguridad

- **No ejecuta código.** Analiza la expresión y solo admite números, operadores y una lista cerrada de funciones; rechaza nombres, atributos, listas, textos y lambdas.
- **Límites** de longitud (400 caracteres), complejidad (300 nodos), exponente (100 000), factorial (1000) y decimales de `round` (1000), para que ninguna cuenta lo deje colgado. Además, cada cálculo va en su propio hilo: uno lento no frena a los demás.
- **Solo escucha en 127.0.0.1.** Una web cualquiera que intente llamarlo desde el navegador recibe 403.
- **Extensiones del navegador:** sí pueden llamarlo (`moz-extension://`, `chrome-extension://`…). Es a propósito, para que funcione con Page Assist. Para una calculadora el riesgo es mínimo; si no lo quieres, activa el token (`--token`): entonces solo entra quien lo conoce, como KASAII.

## Configuración (`mcp-calculator.env`)

Una línea `CLAVE=valor` por ajuste. Las variables de entorno tienen prioridad.

| Clave | Uso |
| --- | --- |
| `MCP_CALCULATOR_TOKEN` | Si existe, exige `Authorization: Bearer <token>` y el servidor declara en `mcp.json` `"auth": {"type": "bearer", "token_env": "MCP_CALCULATOR_TOKEN"}`. La WebUI de KASAII lo lee de aquí. |
| `MCP_PORT` | Puerto preferido (si no, el de la vez anterior; por defecto 10001). |
| `MCP_HOST` | Por defecto `127.0.0.1`. |

## Herramienta expuesta

- `calcular(expresion, decimales=10)` — operadores `+ - * / ** ^ % //`, funciones `sqrt cbrt exp ln log10 log2 log abs floor ceil round factorial sin cos tan asin acos atan sinh cosh tanh radians degrees min max pow`, constantes `pi`, `e`.

## Comprobarlo con KASAII

```sh
kasaii mcp list                         # "managed": true
kasaii mcp start calculator             # ✅ MCP … en http://127.0.0.1:<puerto>/mcp
tail -f ~/IA/logs/mcp-calculator.log
kasaii mcp stop calculator
pgrep -fa "MCP/calculator"              # no debe quedar nada
kasaii services list                    # no debe aparecer ningún servicio suyo
```

## Publicar una versión

1. Cambia `version` en `kasaii.json` (p. ej. `1.0.1`) y añade la entrada en `CHANGELOG.md`.
2. Crea la etiqueta igual, con `v`: `git tag v1.0.1 && git push --tags`.
3. Cambia `ref` en el `catalog.json` de KASAII.
