"""Revisión adversarial 2026-11-30 — hallazgos P2.

Transporte:
- **T-P2-4:** la CLI daba `ok: true` aunque la tool no emitiera envelope.
- **T-P2-5:** el hijo heredaba un stdin abierto; `vault_ingest --stdin` se
  colgaba hasta el timeout (MCP) o esperaba al terminal (CLI).
- **S-P2-1:** un `lector` ejecutaba `vault_tokens --reset`, que borra el log.

Seguridad:
- **S-P2-3:** `vault_ingest --url` dejaba pasar el CGNAT y resolvía el DNS dos
  veces (validación y conexión): un DNS de TTL 0 llevaba la descarga a loopback.
"""

import socket
import subprocess
from types import SimpleNamespace

import pytest
import vault_ingest

from cli import runner
from cli.scheduler import Operation
from test_mcp_instalado import _entorno, _instalacion, _sesion, requiere_node


# --- T-P2-4 / T-P2-5 (CLI) --------------------------------------------------

@pytest.fixture
def salida_falsa(monkeypatch):
    """Sustituye el subproceso: devuelve `stdout` y guarda los kwargs."""
    llamadas = []

    def preparar(stdout: str, code: int = 0):
        def run(argv, **kwargs):
            llamadas.append((argv, kwargs))
            return subprocess.CompletedProcess(argv, code, stdout=stdout, stderr="")
        monkeypatch.setattr(runner.subprocess, "run", run)
        return llamadas
    return preparar


def test_sin_salida_no_hay_operacion(salida_falsa):
    salida_falsa("")
    r = runner.run_one(Operation(tool="vault_backup"))
    assert r.ok is False
    assert r.to_dict()["error_code"] == "TOOL_SALIDA_VACIA"


def test_con_json_pedido_la_prosa_es_un_incumplimiento(salida_falsa):
    llamadas = salida_falsa("Movidas 3 notas.\n")
    r = runner.run_one(Operation(tool="vault_move", args={"from": "a.md", "to": "b.md"}))
    assert "--json" in llamadas[0][0], "vault_move contesta en prosa sin --json"
    assert r.ok is False and r.error_code == "TOOL_SIN_ENVELOPE"


def test_la_prosa_sin_json_se_declara_no_estructurada(salida_falsa, monkeypatch):
    monkeypatch.setattr(runner, "_pide_json", lambda frag: False)
    salida_falsa("informe en texto\n")
    d = runner.run_one(Operation(tool="vault_backup")).to_dict()
    assert d["ok"] is True and d["warning"] == "non_json_output" and d["structured"] is False


def test_el_envelope_sigue_mandando(salida_falsa):
    salida_falsa('{"ok": false, "error_code": "X"}\n')
    assert runner.run_one(Operation(tool="vault_backup")).ok is False
    salida_falsa('{"ok": true}\n')
    assert runner.run_one(Operation(tool="vault_backup")).ok is True


def test_la_cli_no_hereda_el_stdin(salida_falsa):
    llamadas = salida_falsa('{"ok": true}\n')
    runner.run_one(Operation(tool="vault_ingest", args={"stdin": True, "section": "04_Sessions"}))
    assert llamadas[0][1].get("stdin") is subprocess.DEVNULL


# --- T-P2-5 / S-P2-1 (MCP) --------------------------------------------------

@pytest.fixture(scope="module")
def servidor(tmp_path_factory):
    site = tmp_path_factory.mktemp("site")
    return site, _instalacion(site)


@pytest.fixture
def vault_vacio(tmp_path):
    raiz = tmp_path / "vault"
    (raiz / "00_System").mkdir(parents=True)
    return raiz


@requiere_node
def test_ingest_por_stdin_no_cuelga_el_mcp(servidor, vault_vacio):
    site, mjs = servidor
    rc, resp, err = _sesion(mjs, vault_vacio, _entorno(site, VAULT_ROOT=str(vault_vacio)), [
        ("tools/call", {"name": "vault_ingest",
                        "arguments": {"stdin": True, "section": "04_Sessions", "dry-run": True}}),
    ])
    assert rc == 0, err[-2000:]
    assert 1 in resp, "sin respuesta: el hijo esperaba stdin"


@requiere_node
def test_un_lector_no_borra_el_log_de_tokens(servidor, vault_vacio):
    site, mjs = servidor
    rc, resp, err = _sesion(mjs, vault_vacio, _entorno(site, VAULT_ROOT=str(vault_vacio),
                                                        VAULT_MCP_ROL="lector"), [
        ("tools/call", {"name": "vault_tokens", "arguments": {"reset": True}}),
        ("tools/call", {"name": "vault_tokens", "arguments": {"summary": True}}),
    ])
    assert rc == 0, err[-2000:]
    negada, leida = resp[1]["result"], resp[2]["result"]
    assert negada.get("isError") and "S-P2-1" in negada["content"][0]["text"], negada
    assert "S-P2-1" not in leida["content"][0]["text"], leida


# --- S-P2-3 (anti-SSRF de vault_ingest --url) --------------------------------

PUBLICA = "93.184.216.34"


def _args_url(url):
    return SimpleNamespace(text=None, stdin=False, file=None, url=url,
                           allow_network=True, max_chars=10_000)


@pytest.fixture
def red(monkeypatch):
    """DNS guionizado y sockets registrados: ningún test sale a la red."""
    estado = {"respuestas": [], "conexiones": []}

    def getaddrinfo(host, port, *a, **k):
        ip = estado["respuestas"].pop(0) if len(estado["respuestas"]) > 1 else estado["respuestas"][0]
        familia = socket.AF_INET6 if ":" in ip else socket.AF_INET
        return [(familia, socket.SOCK_STREAM, 6, "", (ip, port))]

    def create_connection(direccion, *a, **k):
        estado["conexiones"].append(direccion)
        raise OSError("sin red en el test")

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    return estado


@pytest.mark.parametrize("ip", [
    "100.64.0.1",        # CGNAT: no es is_private, sí es no global
    "100.127.255.254",
    "::ffff:127.0.0.1",  # IPv4 mapeada a loopback
    "fd00::1",           # ULA
    "192.0.2.10",        # TEST-NET-1
    "198.18.0.1",        # benchmarking
    "169.254.169.254",   # metadatos de nube
])
def test_un_destino_no_global_se_rechaza(red, ip):
    red["respuestas"] = [ip]
    r = vault_ingest._read_source(_args_url("http://ejemplo.test/x"))
    assert r["ok"] is False and r["error_code"] == "INVALID_URL", r
    assert red["conexiones"] == []


def test_el_rebinding_no_llega_a_loopback(red):
    # El pre-vuelo ve una IP pública; la segunda resolución, ya al conectar,
    # devuelve loopback. Antes urllib conectaba a 127.0.0.1.
    red["respuestas"] = [PUBLICA, "127.0.0.1"]
    r = vault_ingest._read_source(_args_url("http://rebind.test/x"))
    assert r["ok"] is False and r["error_code"] == "INVALID_URL", r
    assert red["conexiones"] == [], "se abrió un socket hacia la IP no validada"


def test_se_conecta_a_la_ip_validada_y_sin_proxy(red, monkeypatch):
    monkeypatch.setenv("http_proxy", "http://10.0.0.1:3128")
    monkeypatch.setenv("HTTP_PROXY", "http://10.0.0.1:3128")
    red["respuestas"] = [PUBLICA]
    r = vault_ingest._read_source(_args_url("http://ejemplo.test:8080/x"))
    assert r["error_code"] == "FETCH_FAILED", r
    assert red["conexiones"] == [(PUBLICA, 8080)]


def test_una_ip_publica_pasa_el_prevuelo(red):
    red["respuestas"] = [PUBLICA]
    assert vault_ingest._validar_url_segura("https://ejemplo.test/") is None
    assert "http(s)" in vault_ingest._validar_url_segura("file:///etc/passwd")


# --- P-2 (contar tokens no sale a la red) ------------------------------------

@pytest.fixture
def sin_red(monkeypatch):
    """Cualquier conexión falla el test: P-2 es justo que no haya ninguna."""
    def conectar(*a, **k):
        raise AssertionError(f"conexión de red al contar tokens: {a!r}")
    monkeypatch.setattr(socket.socket, "connect", conectar)
    monkeypatch.setattr(socket, "create_connection", conectar)


def test_por_defecto_se_cuenta_con_la_heuristica(sin_red, monkeypatch):
    from vault.kernel import errors_trace

    monkeypatch.delenv("VAULT_TOKENIZER", raising=False)
    total, metodo = errors_trace._count_tokens("hola mundo, una frase corta")
    assert metodo == "heuristic" and total > 0


def test_tiktoken_sin_cache_no_descarga(sin_red, monkeypatch, tmp_path):
    from vault.kernel import errors_trace

    monkeypatch.setenv("VAULT_TOKENIZER", "tiktoken")
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))
    assert errors_trace._tiktoken_en_cache() is False
    assert errors_trace._count_tokens("texto")[1] == "heuristic"


def test_vault_dataset_no_descarga_corpus_de_nltk():
    import vault_dataset

    import ast

    arbol = ast.parse(open(vault_dataset.__file__, encoding="utf-8").read())
    llamadas = [n for n in ast.walk(arbol) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute) and n.func.attr == "download"]
    assert llamadas == [], [n.lineno for n in llamadas]
