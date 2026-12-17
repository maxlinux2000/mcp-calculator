#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""
Comprueba las traducciones (i18n/en.json, fr.json, it.json). Falla (código 1) si:

- a algún idioma le falta una clave o le sobra una respecto a los demás;
- hay una traducción vacía;
- los {marcadores} de una traducción no coinciden con los del texto español;
- un texto que el código traduce no está en los ficheros (texto sin traducir);
- una clave de los ficheros ya no se usa en ningún sitio.

Textos que se buscan en el código (escritos en español):
  src/server.py         tr("…"), tr_table("…"), error_text(lang, "…"), CalcError("…"),
                        y las constantes DISPLAY_NAME, DESCRIPTION y TOOL_DOC
  installer/install.py  t("…")
  install.sh, install.ps1  el mensaje de «falta Python» (se busca el texto tal cual)

Uso:  python3 tools/check_i18n.py
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("en", "fr", "it")
PLACEHOLDER = re.compile(r"\{(\w*)\}")


def strings_in_python(path: Path, calls: dict, constants=()) -> set:
    """calls = {nombre_función: posición del argumento con el texto}."""
    found = set()
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
            pos = calls.get(name)
            if pos is not None and len(node.args) > pos:
                arg = node.args[pos]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    found.add(arg.value)
        elif isinstance(node, ast.Assign) and constants:
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(n in constants for n in names) and isinstance(node.value, ast.Constant) \
                    and isinstance(node.value.value, str):
                found.add(node.value.value)
    return found


def main() -> int:
    errors = []
    tables = {}
    for lang in LANGS:
        path = ROOT / "i18n" / f"{lang}.json"
        try:
            tables[lang] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            errors.append(f"{path.name}: no se puede leer ({e})")
            tables[lang] = {}

    all_keys = set().union(*(set(t) for t in tables.values()))
    for lang, table in tables.items():
        for key in sorted(all_keys - set(table)):
            errors.append(f"{lang}.json: falta la clave {key!r}")
        for key, value in table.items():
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{lang}.json: traducción vacía para {key!r}")
            elif set(PLACEHOLDER.findall(key)) != set(PLACEHOLDER.findall(value)):
                errors.append(f"{lang}.json: marcadores distintos en {key!r} -> {value!r}")

    used = set()
    used |= strings_in_python(ROOT / "src" / "server.py",
                              {"tr": 0, "tr_table": 0, "error_text": 1, "CalcError": 0},
                              constants=("DISPLAY_NAME", "DESCRIPTION", "TOOL_DOC"))
    used |= strings_in_python(ROOT / "installer" / "install.py", {"t": 0})
    shell = "".join((ROOT / f).read_text(encoding="utf-8-sig") for f in ("install.sh", "install.ps1"))
    used |= {k for k in all_keys if k in shell}

    for key in sorted(used - all_keys):
        errors.append(f"texto sin traducir (no está en i18n/): {key!r}")
    for key in sorted(all_keys - used):
        errors.append(f"clave que ya no se usa: {key!r}")

    if errors:
        print("\n".join(errors))
        print(f"\ni18n: {len(errors)} error(es)")
        return 1
    print(f"i18n OK: {len(all_keys)} textos en {', '.join(LANGS)} (y español como clave)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
