#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""
Servidor MCP con una calculadora exacta, pensado para modelos pequeños.

- Una sola herramienta: `calcular(expresion, decimales=10)`.
- Aritmética decimal de 60 dígitos (sqrt, exp, ln, log10 y potencias exactas a esa precisión).
  La trigonometría usa coma flotante (~15 dígitos).
- Seguro: NO usa eval ni shell. Evalúa el árbol sintáctico con una lista blanca de operaciones.
- Transporte: HTTP streamable (MCP por HTTP) en 127.0.0.1.

Contrato de KASAII:
- Se ejecuta en primer plano desde start-mcp-calculator.sh / .bat; nada de servicios.
- Elige puerto libre (prefiere el de la vez anterior), lo abre y DESPUÉS escribe
  mcp.json con la url real, de forma atómica, conservando `enabled`, `icon` y las
  claves desconocidas.
- Una sola instancia por carpeta (cerrojo en .server.lock, PID en .server.pid).
- Termina limpio con SIGTERM/Ctrl+C; tolera taskkill /F en Windows.
- Idioma (es, en, fr, it): KASAII_LANG al arrancar; en cada llamada, las cabeceras
  X-Kasaii-Lang o Accept-Language. Afecta a los mensajes de error y a la descripción
  de la herramienta.
- Configuración opcional en mcp-calculator.env (CLAVE=valor) dentro de su carpeta:
    MCP_CALCULATOR_TOKEN=...   activa autenticación bearer
    MCP_PORT=10001             fuerza un puerto preferido
    MCP_HOST=127.0.0.1

Uso:  python -X utf8 src/server.py [--selftest | --version]
Requisitos:  Python >= 3.10,  pip install -r requirements.txt  (mcp>=1.10,<2)
"""
import ast
import hmac
import json
import locale
import math
import os
import re
import socket
import sys
import time
from decimal import (ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal,
                     DecimalException, localcontext)
from pathlib import Path

PRECISION = 60
MAX_LEN = 400          # caracteres de la expresión
MAX_NODES = 300        # nodos del árbol
MAX_EXP = 100_000      # |exponente| máximo en potencias
MAX_FACTORIAL = 1000
PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459")

# ---------------------------------------------------------------- idioma
# Los textos se escriben en español en el código; las traducciones están en
# i18n/en.json, fr.json e it.json, con el texto español como clave.
LANGS = ("es", "en", "fr", "it")
I18N_DIR = Path(__file__).resolve().parent.parent / "i18n"


def _load_i18n() -> dict:
    tables = {}
    for lang in LANGS[1:]:
        try:
            tables[lang] = json.loads((I18N_DIR / f"{lang}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            tables[lang] = {}
    return tables


I18N = _load_i18n()


def tr(text: str, lang: str, **kw) -> str:
    """Traduce `text` (español). Si falta la traducción: inglés y, si tampoco, español."""
    if lang != "es":
        text = I18N.get(lang, {}).get(text) or I18N["en"].get(text) or text
    return text.format(**kw) if kw else text


def tr_table(text: str) -> dict:
    """{"es": ..., "en": ..., "fr": ..., "it": ...} para mcp.json."""
    return {lang: tr(text, lang) for lang in LANGS}


def norm_lang(value, default=None):
    """'fr-FR,fr;q=0.9' -> 'fr'. Un idioma que no es uno de los cuatro se trata como inglés."""
    if not value or not str(value).strip():
        return default
    first = str(value).split(",")[0].strip().lower()[:2]
    return first if first in LANGS else "en"


def default_lang() -> str:
    """KASAII_LANG al arrancar; sin ella, inglés."""
    return norm_lang(os.environ.get("KASAII_LANG"), "en")


def lang_from_headers(headers):
    """X-Kasaii-Lang o Accept-Language de la llamada; None si no viene ninguna."""
    if headers is None:
        return None
    return norm_lang(headers.get("x-kasaii-lang")) or norm_lang(headers.get("accept-language"))


class CalcError(Exception):
    """Error de cálculo; el mensaje se escribe en español y se traduce al responder."""

    def __init__(self, msg, **kw):
        super().__init__(msg)
        self.msg = msg
        self.kw = kw

    def text(self, lang):
        return tr(self.msg, lang, **self.kw)


def error_text(lang, msg, **kw):
    return tr("Error: {msg}", lang, msg=tr(msg, lang, **kw))


# ---------------------------------------------------------------- funciones
def _f(fn):
    """Aplica una función de math (float) y devuelve Decimal."""
    def wrapper(x):
        try:
            return Decimal(repr(fn(float(x))))
        except (ValueError, OverflowError):
            raise CalcError("valor fuera del dominio de la función")
    return wrapper


def _sqrt(x):
    if x < 0:
        raise CalcError("raíz cuadrada de un número negativo")
    return x.sqrt()


def _cbrt(x):
    if x == 0:
        return Decimal(0)
    r = abs(x) ** (Decimal(1) / Decimal(3))
    return r if x > 0 else -r


def _ln(x):
    if x <= 0:
        raise CalcError("el logaritmo exige un número positivo")
    return x.ln()


def _log10(x):
    if x <= 0:
        raise CalcError("el logaritmo exige un número positivo")
    return x.log10()


def _log2(x):
    return _ln(x) / _ln(Decimal(2))


def _log(x, base=None):
    if base is None:
        return _ln(x)
    if base <= 0 or base == 1:
        raise CalcError("base de logaritmo no válida")
    return _ln(x) / _ln(base)


MAX_ROUND_DIGITS = 1000


def _round(x, n=Decimal(0)):
    # Limitar ANTES de int(): int(1e999999) crea un entero de un millón de cifras (~40 s).
    if abs(n) > MAX_ROUND_DIGITS:
        raise CalcError("expresión demasiado compleja")
    return x.quantize(Decimal(1).scaleb(-int(n)), rounding=ROUND_HALF_UP)


def _factorial(x):
    if x != x.to_integral_value() or x < 0:
        raise CalcError("el factorial exige un entero no negativo")
    if x > MAX_FACTORIAL:
        raise CalcError("factorial limitado a {n}", n=MAX_FACTORIAL)
    return Decimal(math.factorial(int(x)))


def _pow(x, y):
    if abs(y) > MAX_EXP:
        raise CalcError("exponente demasiado grande")
    try:
        return x ** y
    except DecimalException:
        raise CalcError("potencia no válida (¿base negativa con exponente no entero?)")


FUNCS = {
    "sqrt": _sqrt, "cbrt": _cbrt,
    "exp": lambda x: x.exp(), "ln": _ln, "log10": _log10, "log2": _log2, "log": _log,
    "abs": abs,
    "floor": lambda x: x.to_integral_value(rounding=ROUND_FLOOR),
    "ceil": lambda x: x.to_integral_value(rounding=ROUND_CEILING),
    "round": _round, "factorial": _factorial,
    "sin": _f(math.sin), "cos": _f(math.cos), "tan": _f(math.tan),
    "asin": _f(math.asin), "acos": _f(math.acos), "atan": _f(math.atan),
    "sinh": _f(math.sinh), "cosh": _f(math.cosh), "tanh": _f(math.tanh),
    "radians": lambda x: x * PI / 180, "degrees": lambda x: x * 180 / PI,
    "min": min, "max": max, "pow": _pow,
}


# ---------------------------------------------------------------- evaluador
class _Eval:
    def __init__(self, source: str):
        self.src = source
        self.nodes = 0

    def visit(self, node):
        self.nodes += 1
        if self.nodes > MAX_NODES:
            raise CalcError("expresión demasiado compleja")

        if isinstance(node, ast.Expression):
            return self.visit(node.body)

        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise CalcError("solo se admiten números")
            text = ast.get_source_segment(self.src, node) or str(node.value)
            try:
                return Decimal(text.replace("_", ""))
            except DecimalException:
                return Decimal(str(node.value))

        if isinstance(node, ast.Name):
            if node.id == "pi":
                return PI
            if node.id == "e":
                return Decimal(1).exp()
            raise CalcError("nombre desconocido: {name}", name=node.id)

        if isinstance(node, ast.UnaryOp):
            v = self.visit(node.operand)
            if isinstance(node.op, ast.USub):
                return -v
            if isinstance(node.op, ast.UAdd):
                return +v
            raise CalcError("operador no admitido")

        if isinstance(node, ast.BinOp):
            a, b = self.visit(node.left), self.visit(node.right)
            op = node.op
            if isinstance(op, ast.Add):
                return a + b
            if isinstance(op, ast.Sub):
                return a - b
            if isinstance(op, ast.Mult):
                return a * b
            if isinstance(op, (ast.Div, ast.FloorDiv, ast.Mod)) and b == 0:
                raise CalcError("división por cero")
            if isinstance(op, ast.Div):
                return a / b
            if isinstance(op, ast.FloorDiv):
                return (a / b).to_integral_value(rounding=ROUND_FLOOR)
            if isinstance(op, ast.Mod):
                return a % b
            if isinstance(op, ast.Pow):
                return _pow(a, b)
            raise CalcError("operador no admitido")

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.keywords:
                raise CalcError("llamada no admitida")
            fn = FUNCS.get(node.func.id)
            if fn is None:
                raise CalcError("función desconocida: {name}", name=node.func.id)
            args = [self.visit(a) for a in node.args]
            try:
                return fn(*args)
            except TypeError:
                raise CalcError("número de argumentos incorrecto en {name}()", name=node.func.id)

        raise CalcError("expresión no admitida")


def _normalize(expr: str) -> str:
    expr = expr.strip().rstrip("=? ").strip()   # tolera "sqrt(2) =" o "sqrt(2)?"
    expr = (expr.replace("×", "*").replace("÷", "/").replace("−", "-")
                .replace("π", "pi").replace("^", "**"))
    expr = re.sub(r"√\s*\(", "sqrt(", expr)
    expr = re.sub(r"√\s*([0-9.]+)", r"sqrt(\1)", expr)
    return expr


def _format(x: Decimal, decimals: int) -> str:
    if x.is_nan() or x.is_infinite():
        raise CalcError("resultado no finito")
    if x == x.to_integral_value() and abs(x) < Decimal(10) ** 59:
        return str(int(x))          # enteros exactos (hasta 59 dígitos)
    ax = abs(x)
    if ax >= Decimal("1e15") or ax < Decimal("1e-6"):
        mant, exp = format(x, ".15E").split("E")
        mant = mant.rstrip("0").rstrip(".") if "." in mant else mant
        return f"{mant}e{int(exp):+d}"
    q = x.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    s = format(q, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def evaluar(expresion: str, decimales: int = 10, lang: str = "es") -> str:
    """Núcleo testeable: devuelve 'expresión = resultado' o '<Error>: ...' en `lang`."""
    lang = lang if lang in LANGS else "en"
    try:
        if not isinstance(expresion, str) or not expresion.strip():
            raise CalcError("expresión vacía")
        if len(expresion) > MAX_LEN:
            raise CalcError("expresión demasiado larga")
        decimales = max(0, min(30, int(decimales)))
        src = _normalize(expresion)
        try:
            tree = ast.parse(src, mode="eval")
        except SyntaxError:
            raise CalcError("expresión mal formada (usa punto decimal y paréntesis)")
        with localcontext() as ctx:
            ctx.prec = PRECISION
            ctx.Emax = 1_000_000
            ctx.Emin = -1_000_000
            result = _Eval(src).visit(tree)
            if not isinstance(result, Decimal):
                result = Decimal(result)
            shown = expresion.strip().rstrip("=? ").strip()
            # Page Assist interpreta los asteriscos como cursiva (Markdown) y los "come":
            # 48*25*0.96 se ve como "48250.96". Se muestra con × y ^ (la herramienta los acepta).
            shown = shown.replace("**", "^").replace("*", "×")
            return f"{shown} = {_format(result, decimales)}"   # dentro del contexto de precisión
    except CalcError as e:
        return tr("Error: {msg}", lang, msg=e.text(lang))
    except (DecimalException, ValueError, ArithmeticError):
        return error_text(lang, "operación no válida o resultado fuera de rango")


# ---------------------------------------------------------------- Origin de extensiones
# El SDK de MCP rechaza (403) cualquier cabecera Origin que no sea localhost/127.0.0.1.
# Las extensiones de navegador (p. ej. Page Assist) envían moz-extension://<uuid> o
# chrome-extension://<id>, que además cambian por perfil y no admiten comodines.
# Esta capa quita la cabecera Origin SOLO en esos casos; cualquier otra web sigue bloqueada
# y la comprobación del Host se mantiene.
EXTENSION_ORIGINS = ("moz-extension://", "chrome-extension://",
                     "safari-web-extension://", "ms-browser-extension://")


class AllowExtensionOrigin:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            origin = next((v for k, v in scope["headers"] if k == b"origin"), b"").decode("latin-1")
            if origin.startswith(EXTENSION_ORIGINS):
                scope = dict(scope)
                scope["headers"] = [(k, v) for k, v in scope["headers"] if k != b"origin"]
        await self.app(scope, receive, send)


# ---------------------------------------------------------------- autenticación opcional
class BearerAuth:
    """Exige 'Authorization: Bearer <token>' si hay token configurado.
    Deja pasar OPTIONS para que el preflight CORS funcione."""

    def __init__(self, app, token: str):
        self.app = app
        self.token = token.encode("utf-8")

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("method") != "OPTIONS":
            raw = next((v for k, v in scope["headers"] if k == b"authorization"), b"")
            scheme, _, value = raw.partition(b" ")
            if scheme.lower() != b"bearer" or not hmac.compare_digest(value.strip(), self.token):
                from starlette.responses import JSONResponse
                resp = JSONResponse({"error": "unauthorized"}, status_code=401,
                                    headers={"WWW-Authenticate": "Bearer"})
                await resp(scope, receive, send)
                return
        await self.app(scope, receive, send)


# ---------------------------------------------------------------- arranque (contrato KASAII)
SERVER_DIR = Path(__file__).resolve().parent.parent      # ~/IA/MCP/calculator
CONFIG_PATH = SERVER_DIR / "mcp.json"
ENV_PATH = SERVER_DIR / "mcp-calculator.env"
LOCK_PATH = SERVER_DIR / ".server.lock"
PID_PATH = SERVER_DIR / ".server.pid"
TOKEN_VAR = "MCP_CALCULATOR_TOKEN"
DEFAULT_PORT = 10001
PORT_TRIES = 20          # si el preferido está ocupado: preferido+1 … preferido+20, luego uno al azar
MCP_PATH = "/mcp"
ICON = "🧮"
DISPLAY_NAME = "Calculadora"
DESCRIPTION = "Calculadora exacta de 60 dígitos: aritmética, raíces, logaritmos y trigonometría sin alucinaciones"
# Valores que escribían versiones anteriores: se sustituyen por las tablas por idioma.
LEGACY = {"display_name": {DISPLAY_NAME}, "description": {DESCRIPTION}}


def log(msg: str) -> None:
    print(f"[calculator] {msg}", flush=True)


def version() -> str:
    try:
        return json.loads((SERVER_DIR / "kasaii.json").read_text(encoding="utf-8-sig"))["version"]
    except Exception:
        return "?"


def load_env_file(path: Path) -> None:
    """Lee CLAVE=valor. No pisa variables que ya estén en el entorno."""
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError as e:
        log(f"AVISO: no pude leer {path.name}: {e}")
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, value = (p.strip() for p in line.split("=", 1))
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def read_config() -> dict:
    if not CONFIG_PATH.is_file():
        return {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError) as e:
        log(f"AVISO: mcp.json ilegible ({e}); se regenera")
        return {}


def _valid_port(value):
    try:
        p = int(value)
    except (TypeError, ValueError):
        return None
    return p if 1024 <= p <= 65535 else None


def preferred_port(cfg: dict) -> int:
    """MCP_PORT (entorno o .env) > puerto de la vez anterior (mcp.json) > 10001."""
    for candidate in (os.environ.get("MCP_PORT"), cfg.get("port")):
        p = _valid_port(candidate)
        if p:
            return p
    m = re.search(r":(\d+)(?:/|$)", str(cfg.get("url", "")))
    return (_valid_port(m.group(1)) if m else None) or DEFAULT_PORT


def acquire_lock():
    """Cerrojo de instancia única. El sistema lo suelta solo si el proceso muere (incluso con taskkill /F)."""
    f = open(LOCK_PATH, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def try_bind(host: str, port: int):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # tolera restos en TIME_WAIT
        s.bind((host, port))
        s.listen(128)
    except OSError:
        s.close()
        return None
    return s


def open_port(host: str, preferred: int):
    candidates = [preferred] + [p for p in range(preferred + 1, preferred + 1 + PORT_TRIES) if p <= 65535]
    for p in candidates:
        s = try_bind(host, p)
        if s:
            if p != preferred:
                log(f"puerto {preferred} ocupado; uso {p}")
            return s
    s = try_bind(host, 0)
    if s:
        log(f"puertos {preferred}-{candidates[-1]} ocupados; uso {s.getsockname()[1]}")
    return s


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name("." + path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    for _ in range(50):            # en Windows puede fallar si alguien lo tiene abierto en ese instante
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.1)
    os.replace(tmp, path)


def merge_config(cfg: dict, host: str, port: int, token: str) -> dict:
    """mcp.json nuevo a partir del anterior. Conserva `enabled`, `icon` y cualquier clave desconocida."""
    data = dict(cfg)
    data.setdefault("name", "calculator")
    for key, table in (("display_name", DISPLAY_NAME), ("description", DESCRIPTION)):
        # Solo se sustituyen los textos simples que escribían versiones anteriores;
        # una tabla por idioma (dict) se deja como está.
        if key not in data or (isinstance(data[key], str) and data[key] in LEGACY[key]):
            data[key] = tr_table(table)
    data.setdefault("icon", ICON)
    data.setdefault("enabled", True)
    url_host = "127.0.0.1" if host in ("", "0.0.0.0") else host
    url = f"http://{url_host}:{port}{MCP_PATH}"
    data.update({"transport": "streamable-http", "port": port, "path": MCP_PATH, "url": url})
    if token:
        data["auth"] = {"type": "bearer", "token_env": TOKEN_VAR}
    else:
        data.pop("auth", None)
    return data


def write_mcp_json(cfg: dict, host: str, port: int, token: str) -> str:
    """Escritura atómica (temporal + os.replace)."""
    data = merge_config(cfg, host, port, token)
    _atomic_write(CONFIG_PATH, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return data["url"]


# Lo que lee el modelo: se elige al arrancar según KASAII_LANG (KASAII reinicia al cambiar de idioma).
TOOL_DOC = ("Calculadora exacta. Úsala SIEMPRE para cualquier cuenta (sumas, raíces, potencias, logaritmos…) en l"
    "ugar de calcular de cabeza. Operadores: + - * / ** ^ % //. Funciones: sqrt cbrt exp ln log10 log2 lo"
    "g(x,base) abs floor ceil round factorial sin cos tan asin acos atan (radianes) radians degrees min m"
    "ax pow. Constantes: pi, e. Punto decimal.")


def build_mcp(host: str, port: int, lang: str):
    from typing import Annotated

    import anyio
    from mcp.server.fastmcp import Context, FastMCP
    from pydantic import Field

    text = {
        "doc": tr(TOOL_DOC, lang),
        "expr": tr("Expresión matemática, p. ej. sqrt(123) o 2^10/3", lang),
        "dec": tr("Decimales del resultado (0-30)", lang),
    }

    async def calcular(
        expresion: Annotated[str, Field(description=text["expr"])],
        decimales: Annotated[int, Field(description=text["dec"])] = 10,
        ctx: Context = None,
    ) -> str:
        call_lang = lang
        try:
            request = getattr(ctx.request_context, "request", None) if ctx else None
            call_lang = lang_from_headers(getattr(request, "headers", None)) or lang
        except Exception:
            pass
        # En otro hilo: una cuenta lenta no bloquea el bucle del servidor ni las demás llamadas.
        return await anyio.to_thread.run_sync(evaluar, expresion, decimales, call_lang)

    mcp = FastMCP("calculadora", host=host, port=port, stateless_http=True, json_response=True)
    # solo texto: evita el duplicado {"result": ...}
    mcp.tool(name="calcular", description=text["doc"], structured_output=False)(calcular)
    return mcp


def build_app(host: str, port: int, token: str, lang: str):
    from starlette.middleware.cors import CORSMiddleware

    app = build_mcp(host, port, lang).streamable_http_app()
    if token:
        app.add_middleware(BearerAuth, token=token)   # la más interna: tras CORS y Origin
    app.add_middleware(AllowExtensionOrigin)          # el SDK no verá el Origin de extensiones
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                       allow_headers=["*"], expose_headers=["Mcp-Session-Id"])
    return app


async def serve(app, sock, cfg: dict, host: str, port: int, token: str) -> int:
    import asyncio

    import uvicorn

    config = uvicorn.Config(app, log_level="warning", timeout_graceful_shutdown=5)
    server = uvicorn.Server(config)        # atiende SIGINT/SIGTERM (y Ctrl+Break en Windows)
    task = asyncio.create_task(server.serve(sockets=[sock]))
    while not server.started:
        if task.done():
            await task
            log("ERROR: el servidor HTTP no llegó a arrancar")
            return 1
        await asyncio.sleep(0.05)
    # El puerto ya acepta conexiones: ahora sí, mcp.json con la url real.
    url = write_mcp_json(cfg, host, port, token)
    log(f"MCP Calculadora en {url}  (auth: {'bearer' if token else 'ninguna'}; Ctrl+C para parar)")
    await task
    return 0


def selftest() -> int:
    casos = [
        ("2+2", "es", "2+2 = 4"),
        ("48*25*0.96", "es", "48×25×0.96 = 1152"),
        ("sqrt(2)", "es", "sqrt(2) = 1.4142135624"),
        ("2^10/4", "es", "2^10/4 = 256"),
        ("1/0", "es", "Error: división por cero"),
        ("1/0", "en", "Error: division by zero"),
        ("1/0", "fr", "Erreur : division par zéro"),
        ("1/0", "it", "Errore: divisione per zero"),
        ("sqrt(-1)", "fr", "Erreur : racine carrée d'un nombre négatif"),
        ("__import__('os')", "en", "Error: unknown function: __import__"),
        ("asin(2)", "it", "Errore: valore fuori dal dominio della funzione"),
    ]
    fallos = 0
    for expr, lang, esperado in casos:
        obtenido = evaluar(expr, 10, lang)
        if obtenido != esperado:
            fallos += 1
            print(f"FALLO: {expr!r} [{lang}] -> {obtenido!r} (esperado {esperado!r})")
    for lang in LANGS[1:]:
        if not I18N.get(lang):
            fallos += 1
            print(f"FALLO: no se pudo leer {I18N_DIR / (lang + '.json')}")
    # Expresiones que podrían dejar el servidor colgado: deben responder al momento.
    lentas = ["round(1, 1e999999)", "round(1, -1e999999)", "round(1e999999, 5)", "9^9^9^9",
              "factorial(1e999999)", "exp(1e999999)", "1e999999 % 7", "1e999999 // 3",
              "sqrt(1e999999)", "ln(1e-999999)", "pow(2, 1e999999)", "cbrt(1e999999)",
              "((((((((((1))))))))))" * 1, "sin(1e999999)", "floor(1e999999)"]
    for expr in lentas:
        t0 = time.perf_counter()
        evaluar(expr, 30, "es")
        dt = time.perf_counter() - t0
        if dt > 1.0:
            fallos += 1
            print(f"FALLO: {expr!r} tarda {dt:.1f} s")

    # El mcp.json de la carpeta (o la plantilla) y uno de una versión antigua se pueden reescribir.
    muestras = [read_config(),
                {"name": "calculator", "display_name": "Calculadora", "description": DESCRIPTION,
                 "enabled": False, "auth": {"type": "none"}, "extra": 1},
                {"display_name": {"es": "Mi calc"}, "description": ["raro"], "icon": "🔢"}]
    for cfg in muestras:
        try:
            data = merge_config(cfg, "127.0.0.1", 10001, "")
            json.dumps(data, ensure_ascii=False)
            assert data["url"] == "http://127.0.0.1:10001/mcp"
            assert data.get("enabled", True) == cfg.get("enabled", True)
        except Exception as e:
            fallos += 1
            print(f"FALLO: no se puede reescribir mcp.json {cfg!r}: {type(e).__name__}: {e}")

    # La herramienta registrada de verdad, por el mismo camino que una llamada MCP.
    try:
        import asyncio

        import mcp.server.fastmcp  # noqa: F401
        import uvicorn  # noqa: F401

        async def _llamar():
            m = build_mcp("127.0.0.1", 0, "it")
            res = await m.call_tool("calcular", {"expresion": "1/0"})
            content = res[0] if isinstance(res, tuple) else res
            return content[0].text
        texto = asyncio.run(_llamar())
        if texto != "Errore: divisione per zero":
            fallos += 1
            print(f"FALLO: la herramienta devolvió {texto!r}")
    except ImportError as e:
        print(f"FALLO: falta una dependencia: {e}")
        fallos += 1
    except Exception as e:
        print(f"FALLO: la herramienta no funciona: {type(e).__name__}: {e}")
        fallos += 1
    print("selftest OK" if not fallos else f"selftest: {fallos} fallo(s)")
    return 1 if fallos else 0


def main() -> int:
    if sys.version_info < (3, 10):
        log(f"ERROR: hace falta Python 3.10 o superior (este es {sys.version.split()[0]})")
        return 1
    if "--version" in sys.argv[1:]:
        print(version())
        return 0
    if "--selftest" in sys.argv[1:]:
        return selftest()

    load_env_file(ENV_PATH)
    token = os.environ.get(TOKEN_VAR, "").strip()
    host = os.environ.get("MCP_HOST", "127.0.0.1").strip() or "127.0.0.1"
    lang = default_lang()

    lock = acquire_lock()
    if lock is None:
        cfg = read_config()
        log(f"ERROR: ya hay otra instancia de la calculadora en marcha desde {SERVER_DIR}"
            f" ({cfg.get('url', 'url desconocida')}). Párala antes de arrancar otra.")
        return 2
    try:
        _atomic_write(PID_PATH, f"{os.getpid()}\n")
    except OSError as e:
        log(f"AVISO: no pude escribir {PID_PATH.name}: {e}")

    cfg = read_config()
    sock = open_port(host, preferred_port(cfg))
    if sock is None:
        log(f"ERROR: no hay ningún puerto libre en {host}")
        return 1
    port = sock.getsockname()[1]
    log(f"versión {version()}, idioma {lang}")

    import asyncio
    import signal

    def _stop(signum, _frame):
        raise SystemExit(0)
    # uvicorn captura SIGTERM, cierra con calma y luego lo reenvía: así sale con código 0.
    signal.signal(signal.SIGTERM, _stop)
    try:
        return asyncio.run(serve(build_app(host, port, token, lang), sock, cfg, host, port, token))
    except (KeyboardInterrupt, SystemExit):
        return 0
    finally:
        log("parado")
        try:
            PID_PATH.unlink()
        except OSError:
            pass
        lock.close()


if __name__ == "__main__":
    sys.exit(main())
