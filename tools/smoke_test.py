#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 maxlinux2000
"""
Prueba de humo de una calculadora YA INSTALADA, en Linux, macOS o Windows.
Hace lo mismo que KASAII (kasaii mcp start / stop):

1. Ejecuta el lanzador como KASAII: `/bin/sh start-mcp-calculator.sh` en un grupo de procesos
   propio, o `cmd /c start-mcp-calculator.bat` en Windows; registro a un fichero.
2. Espera (máx. 25 s) a que mcp.json cambie y el puerto acepte conexiones.
3. Comprueba que el proceso sigue vivo unos segundos después.
4. Llama a la herramienta: «2+2», un error en italiano por cabecera y `round(1, 1e999999)`.
5. Comprueba que una segunda instancia sale con error.
6. Lo para como KASAII (SIGTERM al grupo / taskkill /T /F) y comprueba que no queda nada.

Uso:  python tools/smoke_test.py <carpeta instalada>      (sale con código 0 si todo va bien)
Sin dependencias: solo la biblioteca estándar.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

IS_WIN = os.name == "nt"


def fail(msg):
    print(f"FALLO: {msg}", flush=True)
    sys.exit(1)


def port_open(url):
    u = urlparse(url)
    try:
        socket.create_connection((u.hostname, u.port), 1).close()
        return True
    except OSError:
        return False


def call(url, expr, lang=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "calcular", "arguments": {"expresion": expr}}}).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if lang:
        headers["X-Kasaii-Lang"] = lang
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())["result"]["content"][0]["text"]


def launch(folder: Path, log):
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    if IS_WIN:
        return subprocess.Popen(["cmd", "/c", str(folder / "start-mcp-calculator.bat")], cwd=folder,
                                stdout=log, stderr=subprocess.STDOUT, env=env,
                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW)
    return subprocess.Popen(["/bin/sh", str(folder / "start-mcp-calculator.sh")], cwd=folder,
                            stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            env=env, start_new_session=True)


def stop(proc):
    if IS_WIN:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        return proc.wait(15)
    except subprocess.TimeoutExpired:
        if not IS_WIN:
            os.killpg(proc.pid, signal.SIGKILL)
        fail("no se paró en 15 s")


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    folder = Path(sys.argv[1]).resolve()
    mcp_json = folder / "mcp.json"
    log_path = folder.parent / f"smoke-{folder.name}.log"
    before = mcp_json.stat().st_mtime_ns if mcp_json.exists() else 0

    with open(log_path, "wb") as log:
        proc = launch(folder, log)
        t0 = time.monotonic()
        url = None
        while time.monotonic() - t0 < 25:
            if proc.poll() is not None:
                break
            if mcp_json.exists() and mcp_json.stat().st_mtime_ns != before:
                try:
                    url = json.loads(mcp_json.read_text(encoding="utf-8"))["url"]
                except (OSError, ValueError, KeyError):
                    url = None
                if url and port_open(url):
                    break
            time.sleep(0.2)
        else:
            stop(proc)
            fail("no estuvo listo en 25 s")
        if proc.poll() is not None or not url:
            fail(f"el servidor terminó al arrancar (código {proc.poll()}):\n{log_path.read_text(errors='replace')}")
        print(f"listo en {time.monotonic() - t0:.1f} s: {url}", flush=True)

        time.sleep(3)
        if proc.poll() is not None:
            fail(f"murió después de arrancar:\n{log_path.read_text(errors='replace')}")

        checks = [("2+2", None, "2+2 = 4"),
                  ("1/0", "it", "Errore: divisione per zero"),
                  ("1/0", "fr", "Erreur : division par zéro")]
        for expr, lang, expected in checks:
            got = call(url, expr, lang)
            if got != expected:
                fail(f"{expr!r} [{lang}] -> {got!r} (esperado {expected!r})")
        t1 = time.monotonic()
        got = call(url, "round(1, 1e999999)", "es")
        if time.monotonic() - t1 > 2 or not got.startswith("Error"):
            fail(f"round(1, 1e999999) -> {got!r} en {time.monotonic() - t1:.1f} s")
        print("herramienta OK", flush=True)

        launcher = ["cmd", "/c", str(folder / "start-mcp-calculator.bat")] if IS_WIN \
            else ["/bin/sh", str(folder / "start-mcp-calculator.sh")]
        second = subprocess.run(launcher, cwd=folder, capture_output=True, timeout=30)
        if second.returncode == 0:
            fail("una segunda instancia no dio error")
        print(f"segunda instancia rechazada (código {second.returncode})", flush=True)

        stop(proc)
        time.sleep(1)
        if port_open(url):
            fail("el puerto sigue abierto después de pararlo")
    print("parada OK; prueba de humo superada", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
