#!/usr/bin/env python3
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
LANGS = ("es", "en", "fr", "it")

MSG = {
    "error":        {"es": "Error", "en": "Error", "fr": "Erreur", "it": "Errore"},
    "domain":       {"es": "valor fuera del dominio de la función",
                     "en": "value outside the function's domain",
                     "fr": "valeur hors du domaine de la fonction",
                     "it": "valore fuori dal dominio della funzione"},
    "sqrt_neg":     {"es": "raíz cuadrada de un número negativo",
                     "en": "square root of a negative number",
                     "fr": "racine carrée d'un nombre négatif",
                     "it": "radice quadrata di un numero negativo"},
    "log_pos":      {"es": "el logaritmo exige un número positivo",
                     "en": "the logarithm needs a positive number",
                     "fr": "le logarithme exige un nombre positif",
                     "it": "il logaritmo richiede un numero positivo"},
    "log_base":     {"es": "base de logaritmo no válida",
                     "en": "invalid logarithm base",
                     "fr": "base de logarithme non valide",
                     "it": "base del logaritmo non valida"},
    "fact_int":     {"es": "el factorial exige un entero no negativo",
                     "en": "factorial needs a non-negative integer",
                     "fr": "la factorielle exige un entier positif ou nul",
                     "it": "il fattoriale richiede un intero non negativo"},
    "fact_max":     {"es": "factorial limitado a {n}",
                     "en": "factorial is limited to {n}",
                     "fr": "factorielle limitée à {n}",
                     "it": "fattoriale limitato a {n}"},
    "pow_big":      {"es": "exponente demasiado grande",
                     "en": "exponent too large",
                     "fr": "exposant trop grand",
                     "it": "esponente troppo grande"},
    "pow_invalid":  {"es": "potencia no válida (¿base negativa con exponente no entero?)",
                     "en": "invalid power (negative base with a non-integer exponent?)",
                     "fr": "puissance non valide (base négative avec un exposant non entier ?)",
                     "it": "potenza non valida (base negativa con esponente non intero?)"},
    "too_complex":  {"es": "expresión demasiado compleja",
                     "en": "expression too complex",
                     "fr": "expression trop complexe",
                     "it": "espressione troppo complessa"},
    "only_numbers": {"es": "solo se admiten números",
                     "en": "only numbers are allowed",
                     "fr": "seuls les nombres sont acceptés",
                     "it": "sono ammessi solo numeri"},
    "unknown_name": {"es": "nombre desconocido: {name}",
                     "en": "unknown name: {name}",
                     "fr": "nom inconnu : {name}",
                     "it": "nome sconosciuto: {name}"},
    "op_unsupported": {"es": "operador no admitido",
                       "en": "operator not supported",
                       "fr": "opérateur non pris en charge",
                       "it": "operatore non supportato"},
    "div_zero":     {"es": "división por cero",
                     "en": "division by zero",
                     "fr": "division par zéro",
                     "it": "divisione per zero"},
    "call_unsupported": {"es": "llamada no admitida",
                         "en": "call not supported",
                         "fr": "appel non pris en charge",
                         "it": "chiamata non supportata"},
    "unknown_func": {"es": "función desconocida: {name}",
                     "en": "unknown function: {name}",
                     "fr": "fonction inconnue : {name}",
                     "it": "funzione sconosciuta: {name}"},
    "nargs":        {"es": "número de argumentos incorrecto en {name}()",
                     "en": "wrong number of arguments in {name}()",
                     "fr": "nombre d'arguments incorrect dans {name}()",
                     "it": "numero di argomenti errato in {name}()"},
    "unsupported":  {"es": "expresión no admitida",
                     "en": "expression not supported",
                     "fr": "expression non prise en charge",
                     "it": "espressione non supportata"},
    "non_finite":   {"es": "resultado no finito",
                     "en": "result is not finite",
                     "fr": "résultat non fini",
                     "it": "risultato non finito"},
    "empty":        {"es": "expresión vacía",
                     "en": "empty expression",
                     "fr": "expression vide",
                     "it": "espressione vuota"},
    "too_long":     {"es": "expresión demasiado larga",
                     "en": "expression too long",
                     "fr": "expression trop longue",
                     "it": "espressione troppo lunga"},
    "malformed":    {"es": "expresión mal formada (usa punto decimal y paréntesis)",
                     "en": "malformed expression (use a decimal point and parentheses)",
                     "fr": "expression mal formée (utilisez le point décimal et des parenthèses)",
                     "it": "espressione malformata (usa il punto decimale e le parentesi)"},
    "invalid_op":   {"es": "operación no válida o resultado fuera de rango",
                     "en": "invalid operation or result out of range",
                     "fr": "opération non valide ou résultat hors limites",
                     "it": "operazione non valida o risultato fuori intervallo"},
}

# Lo que lee el modelo: se elige al arrancar según KASAII_LANG (KASAII reinicia al cambiar de idioma).
TOOL_TEXT = {
    "es": {
        "doc": ("Calculadora exacta. Úsala SIEMPRE para cualquier cuenta (sumas, raíces, potencias, logaritmos…) "
                "en lugar de calcular de cabeza. Operadores: + - * / ** ^ % //. Funciones: sqrt cbrt exp ln log10 log2 "
                "log(x,base) abs floor ceil round factorial sin cos tan asin acos atan (radianes) radians degrees min max pow. "
                "Constantes: pi, e. Punto decimal."),
        "expr": "Expresión matemática, p. ej. sqrt(123) o 2^10/3",
        "dec": "Decimales del resultado (0-30)",
    },
    "en": {
        "doc": ("Exact calculator. ALWAYS use it for any calculation (sums, roots, powers, logarithms…) "
                "instead of computing in your head. Operators: + - * / ** ^ % //. Functions: sqrt cbrt exp ln log10 log2 "
                "log(x,base) abs floor ceil round factorial sin cos tan asin acos atan (radians) radians degrees min max pow. "
                "Constants: pi, e. Use a decimal point."),
        "expr": "Math expression, e.g. sqrt(123) or 2^10/3",
        "dec": "Decimal places in the result (0-30)",
    },
    "fr": {
        "doc": ("Calculatrice exacte. Utilisez-la TOUJOURS pour tout calcul (sommes, racines, puissances, logarithmes…) "
                "au lieu de calculer de tête. Opérateurs : + - * / ** ^ % //. Fonctions : sqrt cbrt exp ln log10 log2 "
                "log(x,base) abs floor ceil round factorial sin cos tan asin acos atan (radians) radians degrees min max pow. "
                "Constantes : pi, e. Point décimal (pas de virgule)."),
        "expr": "Expression mathématique, par ex. sqrt(123) ou 2^10/3",
        "dec": "Nombre de décimales du résultat (0-30)",
    },
    "it": {
        "doc": ("Calcolatrice esatta. Usala SEMPRE per qualsiasi calcolo (somme, radici, potenze, logaritmi…) "
                "invece di calcolare a mente. Operatori: + - * / ** ^ % //. Funzioni: sqrt cbrt exp ln log10 log2 "
                "log(x,base) abs floor ceil round factorial sin cos tan asin acos atan (radianti) radians degrees min max pow. "
                "Costanti: pi, e. Punto decimale (non la virgola)."),
        "expr": "Espressione matematica, ad es. sqrt(123) o 2^10/3",
        "dec": "Cifre decimali del risultato (0-30)",
    },
}


def norm_lang(value) -> str | None:
    """'fr-FR,fr;q=0.9' -> 'fr'. None si no es uno de los cuatro idiomas."""
    if not value:
        return None
    first = str(value).split(",")[0].strip().lower()[:2]
    return first if first in LANGS else None


def system_lang() -> str | None:
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        lang = norm_lang(os.environ.get(var))
        if lang:
            return lang
    if os.name == "nt":
        try:
            import ctypes
            primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
            return {0x0A: "es", 0x09: "en", 0x0C: "fr", 0x10: "it"}.get(primary)
        except Exception:
            pass
    try:
        return norm_lang(locale.getlocale()[0])
    except Exception:
        return None


def default_lang() -> str:
    """KASAII_LANG > idioma del sistema > inglés."""
    return norm_lang(os.environ.get("KASAII_LANG")) or system_lang() or "en"


def lang_from_headers(headers) -> str | None:
    if headers is None:
        return None
    return norm_lang(headers.get("x-kasaii-lang")) or norm_lang(headers.get("accept-language"))


class CalcError(Exception):
    def __init__(self, key, **kw):
        super().__init__(key)
        self.key = key
        self.kw = kw

    def text(self, lang):
        return MSG[self.key].get(lang, MSG[self.key]["en"]).format(**self.kw)


def _err(lang, key, **kw):
    return f"{MSG['error'][lang]}: {CalcError(key, **kw).text(lang)}"


# ---------------------------------------------------------------- funciones
def _f(fn):
    """Aplica una función de math (float) y devuelve Decimal."""
    def wrapper(x):
        try:
            return Decimal(repr(fn(float(x))))
        except (ValueError, OverflowError):
            raise CalcError("domain")
    return wrapper


def _sqrt(x):
    if x < 0:
        raise CalcError("sqrt_neg")
    return x.sqrt()


def _cbrt(x):
    if x == 0:
        return Decimal(0)
    r = abs(x) ** (Decimal(1) / Decimal(3))
    return r if x > 0 else -r


def _ln(x):
    if x <= 0:
        raise CalcError("log_pos")
    return x.ln()


def _log10(x):
    if x <= 0:
        raise CalcError("log_pos")
    return x.log10()


def _log2(x):
    return _ln(x) / _ln(Decimal(2))


def _log(x, base=None):
    if base is None:
        return _ln(x)
    if base <= 0 or base == 1:
        raise CalcError("log_base")
    return _ln(x) / _ln(base)


MAX_ROUND_DIGITS = 1000


def _round(x, n=Decimal(0)):
    # Limitar ANTES de int(): int(1e999999) crea un entero de un millón de cifras (~40 s).
    if abs(n) > MAX_ROUND_DIGITS:
        raise CalcError("too_complex")
    return x.quantize(Decimal(1).scaleb(-int(n)), rounding=ROUND_HALF_UP)


def _factorial(x):
    if x != x.to_integral_value() or x < 0:
        raise CalcError("fact_int")
    if x > MAX_FACTORIAL:
        raise CalcError("fact_max", n=MAX_FACTORIAL)
    return Decimal(math.factorial(int(x)))


def _pow(x, y):
    if abs(y) > MAX_EXP:
        raise CalcError("pow_big")
    try:
        return x ** y
    except DecimalException:
        raise CalcError("pow_invalid")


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
            raise CalcError("too_complex")

        if isinstance(node, ast.Expression):
            return self.visit(node.body)

        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise CalcError("only_numbers")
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
            raise CalcError("unknown_name", name=node.id)

        if isinstance(node, ast.UnaryOp):
            v = self.visit(node.operand)
            if isinstance(node.op, ast.USub):
                return -v
            if isinstance(node.op, ast.UAdd):
                return +v
            raise CalcError("op_unsupported")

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
                raise CalcError("div_zero")
            if isinstance(op, ast.Div):
                return a / b
            if isinstance(op, ast.FloorDiv):
                return (a / b).to_integral_value(rounding=ROUND_FLOOR)
            if isinstance(op, ast.Mod):
                return a % b
            if isinstance(op, ast.Pow):
                return _pow(a, b)
            raise CalcError("op_unsupported")

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.keywords:
                raise CalcError("call_unsupported")
            fn = FUNCS.get(node.func.id)
            if fn is None:
                raise CalcError("unknown_func", name=node.func.id)
            args = [self.visit(a) for a in node.args]
            try:
                return fn(*args)
            except TypeError:
                raise CalcError("nargs", name=node.func.id)

        raise CalcError("unsupported")


def _normalize(expr: str) -> str:
    expr = expr.strip().rstrip("=? ").strip()   # tolera "sqrt(2) =" o "sqrt(2)?"
    expr = (expr.replace("×", "*").replace("÷", "/").replace("−", "-")
                .replace("π", "pi").replace("^", "**"))
    expr = re.sub(r"√\s*\(", "sqrt(", expr)
    expr = re.sub(r"√\s*([0-9.]+)", r"sqrt(\1)", expr)
    return expr


def _format(x: Decimal, decimals: int) -> str:
    if x.is_nan() or x.is_infinite():
        raise CalcError("non_finite")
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
            raise CalcError("empty")
        if len(expresion) > MAX_LEN:
            raise CalcError("too_long")
        decimales = max(0, min(30, int(decimales)))
        src = _normalize(expresion)
        try:
            tree = ast.parse(src, mode="eval")
        except SyntaxError:
            raise CalcError("malformed")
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
        return f"{MSG['error'][lang]}: {e.text(lang)}"
    except (DecimalException, ValueError, ArithmeticError):
        return _err(lang, "invalid_op")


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
DISPLAY_NAME = {"es": "Calculadora", "en": "Calculator", "fr": "Calculatrice", "it": "Calcolatrice"}
DESCRIPTION = {
    "es": "Calculadora exacta de 60 dígitos: aritmética, raíces, logaritmos y trigonometría sin alucinaciones",
    "en": "Exact 60-digit calculator: arithmetic, roots, logarithms and trigonometry without hallucinations",
    "fr": "Calculatrice exacte à 60 chiffres : arithmétique, racines, logarithmes et trigonométrie sans hallucinations",
    "it": "Calcolatrice esatta a 60 cifre: aritmetica, radici, logaritmi e trigonometria senza allucinazioni",
}
# Valores que escribían versiones anteriores: se sustituyen por las tablas por idioma.
LEGACY = {"display_name": {"Calculadora"}, "description": {DESCRIPTION["es"]}}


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
            data[key] = table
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


def build_mcp(host: str, port: int, lang: str):
    from typing import Annotated

    import anyio
    from mcp.server.fastmcp import Context, FastMCP
    from pydantic import Field

    text = TOOL_TEXT[lang]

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
        ("1/0", "fr", "Erreur: division par zéro"),
        ("1/0", "it", "Errore: divisione per zero"),
        ("sqrt(-1)", "fr", "Erreur: racine carrée d'un nombre négatif"),
        ("__import__('os')", "en", "Error: unknown function: __import__"),
        ("asin(2)", "it", "Errore: valore fuori dal dominio della funzione"),
    ]
    fallos = 0
    for expr, lang, esperado in casos:
        obtenido = evaluar(expr, 10, lang)
        if obtenido != esperado:
            fallos += 1
            print(f"FALLO: {expr!r} [{lang}] -> {obtenido!r} (esperado {esperado!r})")
    for key, table in MSG.items():
        missing = [lg for lg in LANGS if lg not in table]
        if missing:
            fallos += 1
            print(f"FALLO: faltan traducciones de {key}: {missing}")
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
                {"name": "calculator", "display_name": "Calculadora", "description": DESCRIPTION["es"],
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
