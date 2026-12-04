#!/usr/bin/env node
/**
 * vault-mcp-server.mjs — Vault Obsidian Architecture MCP Monolith
 *
 * Servidor MCP monolítico que expone las herramientas del vault como MCP tools,
 * accesibles directamente por IAs sin registro en harness.
 *
 * Cuántas son y de qué versión del estándar lo dice `tools-catalog.json`, que es
 * la pasarela desde Python. Aquí ponía «las 71 herramientas» y «v39.0 (SDD)»
 * cuando eran 107 y v40.29: dos cifras a mano al otro lado de una frontera de
 * lenguaje, donde `vault_doc_counts` no llega.
 * Transporte: dual (stdio + SSE/HTTP)
 * Dependencias: CERO npm — solo node:* built-ins
 *
 * Uso:
 *   node vault-mcp-server.mjs                # modo stdio
 *   node vault-mcp-server.mjs --port 3000     # modo SSE/HTTP
 *   node vault-mcp-server.mjs --vault <ruta-del-vault>  # vault root explícito
 */

import { createInterface } from "node:readline";
import { createServer } from "node:http";
import { createServer as createHttpsServer } from "node:https";
import { isIP } from "node:net";
import { spawn, execSync } from "node:child_process";
import { readFile, readdir, stat, writeFile, mkdir, rename, rmdir } from "node:fs/promises";
import { existsSync, readdirSync, readFileSync, realpathSync } from "node:fs";
import { createHash, randomBytes, randomUUID, timingSafeEqual } from "node:crypto";
import { resolve, basename, dirname, join, sep, delimiter, isAbsolute, relative, posix as posixPath } from "node:path";
import { homedir } from "node:os";
import { fileURLToPath } from "node:url";
import { deflateSync, inflateSync } from "node:zlib";
import { createWriteStream, createReadStream } from "node:fs";
import { pipeline } from "node:stream";
import { promisify } from "node:util";

const pipelineAsync = promisify(pipeline);

// ============================================================================
// SECCIÓN 1: Bootstrap & Config
// ============================================================================

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const REPO_ROOT = resolve(__dirname, "..", "..");
// Instalado desde la wheel este fichero vive en `vault_toolkit/mcp/` y las
// tools en `vault_toolkit/_impl/` (la proyección de `scripts/`, sin la
// gobernanza del estándar). REPO_ROOT queda en `site-packages`, que es donde
// `python -m vault.gobernanza.tool` resuelve. Hasta v40.34 solo existía el
// camino del checkout y el servidor no se podía usar sin clonar el repo.
const IMPL_INSTALADO = resolve(__dirname, "..", "_impl");
const INSTALADO = existsSync(IMPL_INSTALADO);
const SCRIPTS_DIR = INSTALADO ? IMPL_INSTALADO : join(REPO_ROOT, "scripts");
// La versión NO se escribe aquí: llega por `tools-catalog.json`, que es la
// pasarela por la que este servidor recibe todo lo que decide Python. Escrita a
// mano decía `v39.3 (SDD)` con el estándar en v40.29 —nueve versiones de
// desfase en el handshake, en `--version` y en cada evento SSE—, y ningún guard
// del repo podía verlo: los de cifras a mano miran Python, y esto es `.mjs`.
// Este literal es solo el respaldo para el arranque sin catálogo legible, y por
// eso se llama así: si aparece en una respuesta, es que el catálogo no cargó.
let VERSION = "desconocida (catálogo no cargado)";

// Las variables de entorno se declaran una sola vez, en
// `scripts/vault_entorno.py`, y este JSON es su artefacto derivado —igual que
// `tools-catalog.json` lo es del catálogo—. El servidor declaraba antes sus
// cuatro por su cuenta: `VAULT_MCP_LOG` ya divergía del registro en tipo y en
// default, y nada las comparaba. Se regenera con
// `python scripts/vault_arch.py --sync-env`, y `--check` falla si se desfasa.
const ENV_TABLE_PATH = join(__dirname, "env-table.json");
// Sin `try/catch`: si la tabla no carga, eso es un defecto de la instalación,
// no un modo degradado. Un fallback silencioso aquí devolvería exactamente los
// defaults escritos a mano que este cambio quita, y nadie se enteraría.
const ENV_DEFAULTS = new Map(
  JSON.parse(readFileSync(ENV_TABLE_PATH, "utf-8")).variables.map(
    v => [v.name, v.default],
  ),
);

function envDefault(nombre) {
  if (!ENV_DEFAULTS.has(nombre)) {
    throw new Error(
      `${nombre} no está en env-table.json. Declárala en ` +
      `scripts/vault_entorno.py y regenera con --sync-env.`,
    );
  }
  return ENV_DEFAULTS.get(nombre);
}

let VAULT_ROOT = process.env.VAULT_ROOT || envDefault("VAULT_ROOT");
// La tabla declara `""` para SCAN_ROOTS, y «vacía» aquí significa las dos rutas
// relativas al repo, no «ninguna». La asimetría está declarada en el registro.
// El barrido automático sube por encima de la instalación, así que solo es
// aceptable donde esas carpetas son del propio estándar: DENTRO de este repo,
// donde los vaults hermanos son los consumidores conocidos. Instalado en
// cualquier otro sitio, `join(REPO_ROOT, "..")` es una carpeta del usuario, y
// medido en v40.30 el servidor registraba y exponía al agente vaults que nadie
// le había pedido — con `VAULT_ROOT` explícito puesto. Un inventario del disco
// ajeno no es un default: fuera del repo se escanea lo que te digan y nada más.
//
// El marcador es el mismo con el que `vault_raiz._detect_vault_root()` decide
// `spec_repo_sandbox`, para que las dos mitades del toolkit no discrepen sobre
// qué es «estar dentro del repo».
const EN_REPO_DEL_ESTANDAR = existsSync(join(REPO_ROOT, "vault-obsidian-architecture.md"));
let VAULT_SCAN_ROOTS = process.env.VAULT_SCAN_ROOTS
  ? process.env.VAULT_SCAN_ROOTS.split(delimiter).filter(Boolean).map(p => resolve(p))
  : (EN_REPO_DEL_ESTANDAR
      ? [join(REPO_ROOT, "..")]
      : []);
let SSE_PORT = 0;
let LOG_LEVEL = process.env.VAULT_MCP_LOG || envDefault("VAULT_MCP_LOG");
// v41.2 — el subconjunto del catálogo que se le da a este cliente. Los perfiles
// los deriva `vault.meta_toolkit.protocolo_de_sesion` y llegan por la pasarela
// (`tools-catalog.json` → `perfiles`); aquí solo se aplican. Vacía: todo.
const PERFIL = process.env.VAULT_MCP_PERFIL || envDefault("VAULT_MCP_PERFIL");
let PERFILES = {};
let TOOLS_DEL_PERFIL = null;
// Fase H (C6): rol de privilegios para transporte local `stdio`, validado
// fail-closed contra `PERFILES_DE_TOKEN` al arrancar. Vacío mantiene
// compatibilidad previa sin recorte.
const ROL_STDIO = (process.env.VAULT_MCP_ROL || envDefault("VAULT_MCP_ROL") || "").trim();
// A-13 — los perfiles de token, de menor a mayor, de la pasarela. El de cada
// tool es su `perfil_minimo`, derivado de `side_effects` en Python; aquí no se
// nombra ninguno: el mayor es el último, y es el del `VAULT_MCP_TOKEN` de siempre.
let PERFILES_DE_TOKEN = [];

const VAULT_REGISTRY = new Map();
let VAULT_DISCOVERY_INCOMPLETE = null;
const sessions = new Map();

const MODEL_MAPPING = {
  "claude-desktop": "claude",
  "claude": "claude",
  "cursor": "cursor",
  "openai-gpt": "gpt-4o",
  "Codex": "gpt-4o",
  "gemini-cli": "gemini",
  "deepseek-chat": "deepseek",
};

const CATALOG_PATH = join(__dirname, "tools-catalog.json");
let TOOLS_CATALOG = {};
let TOOL_GROUPS = {};
let ERROR_CATALOG = {};

function loadCatalog() {
  try {
    const raw = readFileSync(CATALOG_PATH, "utf-8");
    const data = JSON.parse(raw);
    TOOLS_CATALOG = data.tools || {};
    TOOL_GROUPS = data.groups || {};
    ERROR_CATALOG = data.errors || {};
    PERFILES = data.perfiles || {};
    if (Array.isArray(data.perfiles_de_token)) PERFILES_DE_TOKEN = data.perfiles_de_token;
    if (Array.isArray(data.js_native_tools)) JS_NATIVE_TOOLS = new Set(data.js_native_tools);
    // El catálogo describe el repo entero; la instalación lleva solo el
    // producto. Ofrecer una tool cuyo script no viajó sería prometer algo que
    // falla al llamarlo: se retira, y se dice cuál, en vez de callarlo.
    const ausentes = Object.values(TOOLS_CATALOG)
      .filter(t => t.script && !JS_NATIVE_TOOLS.has(t.name) && !existsSync(join(SCRIPTS_DIR, t.script)))
      .map(t => t.name);
    for (const n of ausentes) delete TOOLS_CATALOG[n];
    if (ausentes.length) log("warn", `Tools sin script en ${SCRIPTS_DIR}, retiradas: ${ausentes.join(", ")}`);
    if (data.standard_version) VERSION = data.standard_version;
    log("info", `Loaded ${Object.keys(TOOLS_CATALOG).length} tools in ${Object.keys(TOOL_GROUPS).length} groups`);
  } catch (e) {
    log("warn", `Could not load catalog from ${CATALOG_PATH}: ${e.message}. Tools/list will be empty.`);
  }
}

// Un perfil desconocido no degrada al catálogo entero: lanza, y `main()` sale.
function aplicarPerfil() {
  if (ROL_STDIO) {
    if (!PERFILES_DE_TOKEN.includes(ROL_STDIO)) {
      const conocidos = PERFILES_DE_TOKEN.join(", ") || "ninguno";
      throw new Error(
        `VAULT_MCP_ROL=${ROL_STDIO} no es un perfil de token de tools-catalog.json ` +
        `(perfiles_de_token: ${conocidos}).`,
      );
    }
    log("info", `Rol stdio activo (VAULT_MCP_ROL): ${ROL_STDIO}`);
  }
  if (!PERFIL) return;
  if (!Object.prototype.hasOwnProperty.call(PERFILES, PERFIL)) {
    const conocidos = Object.keys(PERFILES).join(", ") || "ninguno";
    throw new Error(
      `VAULT_MCP_PERFIL=${PERFIL} no es un perfil de tools-catalog.json ` +
      `(perfiles: ${conocidos}).`,
    );
  }
  TOOLS_DEL_PERFIL = new Set(PERFILES[PERFIL]);
  log("info", `Perfil ${PERFIL}: ${TOOLS_DEL_PERFIL.size} tools`);
}

function resolveMasterHome() {
  const envVal = (process.env.VAULT_MASTER || envDefault("VAULT_MASTER") || "").trim();
  if (envVal) {
    return envVal.startsWith("~") ? resolve(join(homedir(), envVal.slice(1))) : resolve(envVal);
  }
  return join(homedir(), ".vault-master");
}

function readVaultPointer(startDir) {
  const MARCAS = ["00_System", "01_Projects", "99_Index", ".obsidian"];
  let actual = resolve(startDir);
  for (let i = 0; i < 20; i++) {
    const puntero = join(actual, ".vault-path");
    if (existsSync(puntero)) {
      try {
        const crudo = readFileSync(puntero, "utf-8").split(/\r?\n/)[0].trim();
        if (crudo) {
          const destino = crudo.startsWith("~")
            ? resolve(join(homedir(), crudo.slice(1)))
            : (isAbsolute(crudo) ? resolve(crudo) : resolve(actual, crudo));
          if (existsSync(destino) && readdirSync(destino).filter(e => MARCAS.includes(e)).length >= 2) {
            return destino;
          }
        }
      } catch (_) { /* AP-51: puntero ilegible se ignora y cae al siguiente candidato */ }
    }
    const padre = dirname(actual);
    if (padre === actual) break;
    actual = padre;
  }
  return null;
}

function detectVaultRoot() {
  if (VAULT_ROOT) return VAULT_ROOT;
  const MARCAS = ["00_System", "01_Projects", "99_Index", ".obsidian"];
  const clienteCwd = (process.env.VAULT_CLIENT_CWD || envDefault("VAULT_CLIENT_CWD") || "").trim();
  const baseCwd = clienteCwd || process.cwd();
  if (INSTALADO) {
    // Paridad con Python (`vault/kernel/raiz.py:leer_puntero`): `.vault-path` en
    // el directorio del cliente o un ancestro apunta al vault del proyecto.
    const porPuntero = readVaultPointer(baseCwd);
    if (porPuntero) {
      VAULT_ROOT = porPuntero;
      return VAULT_ROOT;
    }
    // Instalado, los candidatos del checkout son `site-packages` y su padre:
    // el fallback `vault-sandbox` caería dentro de la instalación (AP-36). Se
    // acepta el directorio desde el que el cliente lanza el servidor si es un
    // vault, y si no se falla con la costura declarada en vez de inventar uno.
    try {
      if (readdirSync(baseCwd).filter(e => MARCAS.includes(e)).length >= 2) {
        VAULT_ROOT = baseCwd;
        return VAULT_ROOT;
      }
    } catch (_) { /* AP-51: cae al error declarado de abajo */ }
    throw new Error(
      "No hay vault: define VAULT_ROOT (o lanza el servidor desde la carpeta del vault o con .vault-path). " +
      "`vault mcp-path` imprime la configuración del cliente.",
    );
  }
  const porPunteroDev = readVaultPointer(baseCwd);
  if (porPunteroDev) {
    VAULT_ROOT = porPunteroDev;
    return VAULT_ROOT;
  }
  const candidates = [join(REPO_ROOT, "vault-sandbox")];
  let ancestor = dirname(resolve(REPO_ROOT));
  for (let i = 0; i < 20; i++) {
    if (!ancestor || candidates.includes(ancestor)) break;
    candidates.push(ancestor);
    const parent = dirname(ancestor);
    if (parent === ancestor) break;
    ancestor = parent;
  }
  const MARKERS = ["00_System", "01_Projects", "99_Index", ".obsidian"];
  for (const dir of candidates) {
    try {
      const entries = readdirSync(dir);
      const markers = entries.filter(e => MARKERS.includes(e));
      if (markers.length >= 2) { VAULT_ROOT = dir; return dir; }
    } catch (_) { /* AP-51: un candidato ilegible no es un vault; el respaldo de abajo es explícito */ }
  }
  VAULT_ROOT = join(REPO_ROOT, "vault-sandbox");
  return VAULT_ROOT;
}

// La versión aplicada del estándar, con un solo lector: eran tres copias con
// `catch (_) {}`, y ausente y corrupto salían los dos `unknown` (AP-51, AP-57).
// Ausente es legítimo —un vault sin sellar—; ilegible no lo es, sale
// `unreadable` y se avisa.
function readStandardVersion(root) {
  try {
    const vd = JSON.parse(readFileSync(join(root, "00_System", "standard-version.json"), "utf-8"));
    return vd.applied_version || "unknown";
  } catch (e) {
    if (e && e.code === "ENOENT") return "unknown";
    log("warn", "standard-version.json ilegible", { vault: basename(root), error: String(e && e.message || e) });
    return "unreadable";
  }
}

function discoverVaults(searchRoots) {
  const found = new Map();
  const incomplete = { traversal_failures: 0, candidate_failures: 0, truncated: false };
  const MAX_DISCOVERY_FAILURES = 100;
  const MARKERS = ["00_System", "01_Projects", "99_Index", ".obsidian"];
  const EXCLUDE = new Set(["vault-sandbox", "vault-backups", "node_modules", ".git", "__pycache__", ".history", ".locks"]);

  function recordFailure(kind) {
    if (incomplete[kind] < MAX_DISCOVERY_FAILURES) incomplete[kind]++;
    else incomplete.truncated = true;
  }

  function scan(dir, depth, optionalRoot = false) {
    if (depth > 4) return;
    let entries;
    try { entries = readdirSync(dir, { withFileTypes: true }); } catch (e) {
      // Configured roots are optional; an absent root contributes no
      // candidates, not a startup failure or a partial-scan warning.
      if (!(optionalRoot && e && e.code === "ENOENT")) {
        recordFailure("traversal_failures");
      }
      return;
    }
    for (const e of entries) {
      if (!e.isDirectory() || e.name.startsWith(".") || EXCLUDE.has(e.name)) continue;
      const full = join(dir, e.name);
      let candidateFailed = false;
      if (e.name.startsWith("vault-") || e.name === "vault") {
        try {
          const subEntries = readdirSync(full);
          const markers = subEntries.filter(s => MARKERS.includes(s));
          if (markers.length >= 2) {
            const name = e.name;
            if (!found.has(name)) {
              const version = readStandardVersion(full);
              const ilegibles = [];
              const notes = countMdFiles(full, ilegibles);
              const info = { name, path: full, version, notes, markers, notes_scope: ALCANCE_DEL_RECuento, lastSeen: new Date().toISOString() };
              if (ilegibles.length) {
                info.notes_incomplete = ilegibles.length;
                log("warn", "recuento de notas parcial", { vault: name, unreadable_dirs: ilegibles.length });
              }
              found.set(name, info);
            }
          }
        } catch (e) {
          recordFailure("candidate_failures");
          candidateFailed = true;
        }
      }
      if (!candidateFailed) scan(full, depth + 1);
    }
  }

  function registrarCandidato(full, name, origin) {
    const resolvedFull = resolve(full);
    if ([...found.values()].some(v => resolve(v.path) === resolvedFull)) return;
    const subEntries = readdirSync(resolvedFull);
    const markers = subEntries.filter(s => MARKERS.includes(s));
    if (markers.length < 2) return;
    if (found.has(name)) return;
    const version = readStandardVersion(resolvedFull);
    const ilegibles = [];
    const notes = countMdFiles(resolvedFull, ilegibles);
    const info = {
      name,
      path: resolvedFull,
      version,
      notes,
      markers,
      origin,
      has_access_policy: existsSync(join(resolvedFull, "00_System", "access-policy.json")),
      notes_scope: ALCANCE_DEL_RECuento,
      lastSeen: new Date().toISOString(),
    };
    if (ilegibles.length) {
      info.notes_incomplete = ilegibles.length;
      log("warn", "recuento de notas parcial", { vault: name, unreadable_dirs: ilegibles.length });
    }
    found.set(name, info);
  }

  for (const root of searchRoots) {
    try { scan(resolve(root), 0, true); } catch (_) {
      recordFailure("traversal_failures");
    }
  }

  // Paridad opt-in con `vault/kernel/vault_home.py` + `vault/kernel/acceso_baules.py` (H-16):
  // Solo explora `VAULT_MASTER` cuando el operador lo habilita explícitamente vía
  // `VAULT_MASTER` en el entorno. Nunca escanea `~/.vault-master/` a espaldas del
  // usuario ni interfiere con `VAULT_SCAN_ROOTS` en entornos aislados.
  const explorarMaster = Boolean((process.env.VAULT_MASTER || "").trim());
  if (explorarMaster) {
    const masterDir = resolveMasterHome();
    if (existsSync(masterDir)) {
      try {
        for (const e of readdirSync(masterDir, { withFileTypes: true })) {
          if (!e.isDirectory() || e.name.startsWith(".") || EXCLUDE.has(e.name)) continue;
          try {
            registrarCandidato(join(masterDir, e.name), e.name, "master");
          } catch (_) {
            recordFailure("candidate_failures");
          }
        }
      } catch (_) {
        recordFailure("traversal_failures");
      }
      const masterRegPath = join(masterDir, "registry.json");
      if (existsSync(masterRegPath)) {
        try {
          const parsed = JSON.parse(readFileSync(masterRegPath, "utf-8"));
          const lista = Array.isArray(parsed?.vaults) ? parsed.vaults : [];
          for (const item of lista) {
            if (!item || typeof item.path !== "string" || !item.path.trim()) continue;
            if (!existsSync(item.path)) continue;
            try {
              registrarCandidato(item.path, item.name || basename(item.path), item.origin || "external");
            } catch (_) {
              recordFailure("candidate_failures");
            }
          }
        } catch (err) {
          log("warn", "registry.json de VAULT_MASTER ilegible", { error: String(err?.message || err) });
        }
      }
    }
  }

  const hasFailures = incomplete.traversal_failures || incomplete.candidate_failures;
  return { vaults: found, incomplete: hasFailures ? incomplete : null };
}

// Un directorio que no se puede listar se anota en `fallos`: antes un
// `catch (_) {}` lo contaba como cero notas y el registro publicaba un
// recuento parcial como si fuera completo (AP-51).
function countMdFiles(dir, fallos = []) {
  let entries;
  try {
    entries = readdirSync(dir, { withFileTypes: true });
  } catch (e) {
    fallos.push({ dir, reason: String(e && e.code || e && e.message || e) });
    return 0;
  }
  let count = 0;
  for (const e of entries) {
    if (e.name.startsWith(".") || e.name === "node_modules") continue;
    const full = join(dir, e.name);
    if (e.isDirectory()) { count += countMdFiles(full, fallos); }
    else if (e.name.endsWith(".md")) { count++; }
  }
  return count;
}

function refreshVaultRegistry() {
  const { vaults: discovered, incomplete } = discoverVaults(VAULT_SCAN_ROOTS);
  VAULT_DISCOVERY_INCOMPLETE = incomplete;
  for (const [name, info] of discovered) {
    if (!VAULT_REGISTRY.has(name)) {
      VAULT_REGISTRY.set(name, info);
      log("info", `Registered vault: ${name} (${info.version}, ${info.notes} notes) at ${info.path}`);
    } else {
      const existing = VAULT_REGISTRY.get(name);
      existing.version = info.version;
      existing.notes = info.notes;
      if (info.notes_incomplete) existing.notes_incomplete = info.notes_incomplete;
      else delete existing.notes_incomplete;
      existing.lastSeen = info.lastSeen;
    }
  }
  // La raíz explícita (`VAULT_ROOT`) puede no seguir la convención del
  // descubrimiento —`vault-*` o `vault`—, y entonces solo la registraba este
  // bloque: se añadía con `notes: 0` y el vault aparecía **vacío** aunque
  // tuviera cientos de notas (medido el 2026-10-30 en el vault
  // `vault dev codex`; la corrección existía en el árbol local de otra
  // máquina y no había llegado al repositorio).
  //
  // Ahora: se resuelven las rutas antes de comparar —para no registrar dos
  // veces el mismo vault con distinta forma de ruta—, se cuenta con el mismo
  // criterio que el descubrimiento y se publica el alcance de la cuenta.
  if (VAULT_ROOT) {
    const rootPath = resolve(VAULT_ROOT);
    const conocido = [...VAULT_REGISTRY.values()].find(v => resolve(v.path) === rootPath);
    const ilegibles = [];
    const notes = countMdFiles(rootPath, ilegibles);
    if (ilegibles.length) log("warn", "recuento de notas parcial", { vault: basename(rootPath), unreadable_dirs: ilegibles.length });
    if (conocido) {
      conocido.notes = notes;
      conocido.notes_scope = ALCANCE_DEL_RECuento;
      if (ilegibles.length) conocido.notes_incomplete = ilegibles.length;
      else delete conocido.notes_incomplete;
      conocido.lastSeen = new Date().toISOString();
    } else {
      const name = basename(rootPath);
      const version = readStandardVersion(VAULT_ROOT);
      const entrada = { name, path: VAULT_ROOT, version, notes, notes_scope: ALCANCE_DEL_RECuento, markers: [], lastSeen: new Date().toISOString(), _default: true };
      if (ilegibles.length) entrada.notes_incomplete = ilegibles.length;
      VAULT_REGISTRY.set(name, entrada);
    }
  }
  if (VAULT_DISCOVERY_INCOMPLETE) {
    log("warn", "descubrimiento de vaults incompleto", VAULT_DISCOVERY_INCOMPLETE);
  }
}

function resolveVaultRoot(sessionId) {
  if (sessionId && sessions.has(sessionId)) {
    return sessions.get(sessionId).vaultRoot;
  }
  return detectVaultRoot();
}

function log(level, msg, data) {
  const levels = { debug: 0, info: 1, warn: 2, error: 3 };
  if (levels[level] < levels[LOG_LEVEL]) return;
  const line = `[MCP ${level.toUpperCase()}] ${msg}` + (data ? " " + JSON.stringify(data) : "");
  process.stderr.write(line + "\n");
}

// ============================================================================
// SECCIÓN 2: Core Utilities (JS-native equivalents of Python vault_*)
// ============================================================================

// Clave de identidad por nombre: réplica de `clave_de_nombre`
// (vault/kernel/normalizacion.py), que es el dueño. La frontera de lenguaje
// impide importarlo; tests/test_clave_de_nombre_mcp.py ejecuta las dos sobre
// las mismas muestras. La copia anterior no plegaba acentos y quitaba `md`
// después de los puntos: `cmd.md` y `c.md` eran la misma nota (AP-17, AP-57).
const TRANSLITERACION_EXPLICITA = { "ß": "ss", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ł": "l", "Ł": "L" };

function normalizeStem(s) {
  const plegado = Array.from(String(s), (ch) => TRANSLITERACION_EXPLICITA[ch] ?? ch).join("")
    .normalize("NFKD").replace(/\p{Mn}/gu, "");
  let texto = plegado.toLowerCase().trim();
  if (texto.endsWith(".md")) texto = texto.slice(0, -3);
  for (const separador of ["-", "_", " ", "."]) texto = texto.split(separador).join("");
  return texto;
}

function extractWikilinks(content) {
  const clean = content
    .replace(/```mermaid[\s\S]*?```/g, "")
    .replace(/```[\s\S]*?```/g, "")
    .replace(/`[^`]+`/g, "");
  const re = /\[\[([^\]|]+)(?:\|[^\]]+)?\]\]/g;
  const links = [];
  let m;
  while ((m = re.exec(clean)) !== null) {
    const target = m[1].trim();
    if (target && target.length <= 200 && !/^https?:/.test(target) && !target.includes('"')) {
      links.push(target);
    }
  }
  return links;
}

function stripCodeBlocks(content) {
  return content
    .replace(/```[\s\S]*?```/g, "")
    .replace(/`[^`]+`/g, "");
}

function parseFrontmatter(content) {
  const m = content.match(/^---\s*\n([\s\S]*?)\n---/);
  if (!m) return {};
  const fm = {};
  for (const line of m[1].split("\n")) {
    const kv = line.match(/^(\w[\w_-]*):\s*(.*)$/);
    if (kv) {
      let val = kv[2].trim();
      if (val.startsWith("[") && val.endsWith("]")) {
        val = val.slice(1, -1).split(",").map(s => s.trim().replace(/['"]/g, ""));
      } else if (val === "true") val = true;
      else if (val === "false") val = false;
      fm[kv[1]] = val;
    }
  }
  return fm;
}

function parseFrontmatterWithBody(content) {
  const m = content.match(/^---\s*\n([\s\S]*?)\n---\s*\n?([\s\S]*)$/);
  if (!m) return [{}, content];
  return [parseFrontmatter(content), m[2] || ""];
}

function extractTitle(content) {
  const fmMatch = content.match(/^---\s*\n([\s\S]*?)\n---/);
  if (!fmMatch) return null;
  const fm = fmMatch[1];
  const m = fm.match(/^title:\s*(.+)$/m);
  return m ? m[1].trim().replace(/^["']|["']$/g, "") : null;
}

function extractTags(content) {
  const fmMatch = content.match(/^---\s*\n([\s\S]*?)\n---/);
  if (!fmMatch) return [];
  const fm = fmMatch[1];
  const m = fm.match(/^tags:\s*(.+)$/m);
  if (!m) return [];
  const raw = m[1].trim();
  if (raw.startsWith("[")) {
    return raw.slice(1, -1).split(",").map(s => s.trim().replace(/['"]/g, ""));
  }
  return raw.split(/\s+/).filter(Boolean);
}

// Bracket anomaly regex (ports from vault_regex.py)
const RE_NESTED_OPEN = /\[\[\[+/g;
const RE_NESTED_CLOSE = /\]\]\]+/g;
const RE_EMPTY_LINK = /\[\[\s*\]\]/g;
const RE_PATH_ANCHORED = /\[\[\/|\[\[[^\]]*\//g;
const RE_INVERTED = /\]\][^\n]*\[\[/g;

function detectBracketAnomalies(text) {
  const clean = stripCodeBlocks(text);
  const findings = [];
  const opens = (clean.match(/\[\[/g) || []).length;
  const closes = (clean.match(/\]\]/g) || []).length;

  let m;
  RE_NESTED_OPEN.lastIndex = 0;
  while ((m = RE_NESTED_OPEN.exec(clean)) !== null) {
    findings.push({ type: "nested_open", match: m[0], position: m.index });
  }
  RE_NESTED_CLOSE.lastIndex = 0;
  while ((m = RE_NESTED_CLOSE.exec(clean)) !== null) {
    findings.push({ type: "nested_close", match: m[0], position: m.index });
  }
  RE_EMPTY_LINK.lastIndex = 0;
  while ((m = RE_EMPTY_LINK.exec(clean)) !== null) {
    findings.push({ type: "empty_link", match: m[0], position: m.index });
  }
  RE_INVERTED.lastIndex = 0;
  while ((m = RE_INVERTED.exec(clean)) !== null) {
    findings.push({ type: "inverted_brackets", match: m[0], position: m.index });
  }
  if (opens !== closes) {
    findings.push({ type: "imbalanced", opens, closes, diff: Math.abs(opens - closes) });
  }

  return { opens, closes, balanced: opens === closes, count: findings.length, findings };
}

function detectPathAnchored(content) {
  const matches = [];
  let m;
  RE_PATH_ANCHORED.lastIndex = 0;
  while ((m = RE_PATH_ANCHORED.exec(stripCodeBlocks(content))) !== null) {
    matches.push(m[0]);
  }
  return matches;
}

function fixNestedBrackets(text) {
  return text
    .replace(/\[\[\[+/g, "[[")
    .replace(/\]\]\]+/g, "]]");
}

// ============================================================================
// SECCIÓN 2.5: JS-Native Tool Backend
// ============================================================================

// Solo las tools que **no tienen implementación en Python**. Backend nativo y
// script no son dos formas de servir lo mismo: son dos implementaciones, y el
// agente real solo ejecuta esta. Medido antes de reducir la lista: las siete
// que tenían `.py` devolvían por MCP un envelope que no compartía un solo campo
// con el que declara `00_System/tool-spec.json` —`vault_fundamentals` daba
// `compliance_pct`/`passed` donde el contrato dice `path`/`total`, y
// `vault_graph` daba `nodes`/`edges` donde dice `savedTo`/`written`—. El peor
// caso no era el envelope sino el side effect: `jsNativeGraph` no tiene un solo
// `writeFile`, así que un agente que llamaba `vault_graph` por MCP recibía
// `ok: true` y el grafo se quedaba sin regenerar. `vault_smoke` recorre las 91
// tools del catálogo pero ejecuta el `.py`, de modo que probaba justo la
// implementación que el agente no toca. Es AP-05 en el camino de ejecución.
//
// Las `jsNative*` de las siete se conservan (no-derogación) pero dejan de
// despacharse: `dispatchJsNative` solo mira este conjunto, y todo lo demás cae
// al runner de Python, que es donde vive el contrato publicado.
//
// v40.17 — el conjunto ya no se decide aquí. Lo declara
// `scripts/vault_mcp_catalog.NATIVE_JS_TOOLS` y viaja en `js_native_tools` del
// catálogo; `loadCatalog` lo sobreescribe. Este literal es el respaldo para un
// catálogo ausente, no una segunda verdad: `vault_mcp_catalog.py --check`
// falla si diverge de Python o del JSON.
let JS_NATIVE_TOOLS = new Set([
  "vault_backup_base64", "vault_restore_base64",
]);

// Ruta real del ancestro más cercano que existe: un destino aún por crear no
// tiene realpath, pero el directorio que lo contendrá sí, y es ahí donde un
// enlace simbólico o una junction redirige la escritura.
function realDelAncestro(p) {
  let actual = p;
  for (;;) {
    try { return realpathSync(actual); } catch (_) {
      const padre = dirname(actual);
      if (padre === actual) return actual;
      actual = padre;
    }
  }
}

// ¿`ruta` es `raiz` o cuelga de ella? En Windows el sistema de ficheros no
// distingue mayúsculas (`b:\vault` es `B:\Vault`) y una raíz de unidad ya
// termina en separador (`B:\`): con `startsWith(raiz + sep)` las dos cosas
// bloqueaban rutas legítimas (2026-12-02).
function dentroDe(ruta, raiz) {
  const win = process.platform === "win32";
  const r = win ? ruta.toLowerCase() : ruta;
  const base = win ? raiz.toLowerCase() : raiz;
  if (r === base) return true;
  return r.startsWith(base.endsWith(sep) ? base : base + sep);
}

function assertWithinVault(p, vaultRoot) {
  const resolved = resolve(p);
  const normalizedRoot = resolve(vaultRoot);
  if (!dentroDe(resolved, normalizedRoot)) {
    throw new Error(`Path traversal blocked: "${p}" is outside vault root`);
  }
  // La comprobación léxica no ve un enlace/junction dentro del vault que
  // apunta fuera: se contrasta también la ruta real.
  const realRoot = realDelAncestro(normalizedRoot);
  const real = realDelAncestro(resolved);
  if (!dentroDe(real, realRoot)) {
    throw new Error(`Path traversal blocked: "${p}" resolves outside vault root`);
  }
  return resolved;
}

// Las siete funciones `jsNative*` siguientes (`jsNativeRead`..`jsNativeFundamentals`)
// están `superseded_by: executePythonTool` desde AP-48 (solo se despachan las dos
// tools puras en `JS_NATIVE_TOOLS`: `vault_backup_base64` y `vault_restore_base64`).
// Se conservan sin despachar por política de no-derogación.
async function jsNativeRead(args, vaultRoot) {
  let content;
  if (args.path) {
    const p = assertWithinVault(join(vaultRoot, args.path), vaultRoot);
    content = await readFile(p, "utf-8");
  } else if (args.title) {
    const files = await scanMdFiles(vaultRoot);
    for (const f of files) {
      const c = await readFile(join(vaultRoot, f), "utf-8");
      const t = extractTitle(c);
      if (t && t.toLowerCase() === args.title.toLowerCase()) {
        content = c;
        break;
      }
    }
    if (!content) throw new Error(`Note with title '${args.title}' not found`);
  } else {
    throw new Error("Either --path or --title is required");
  }
  const [fm, body] = parseFrontmatterWithBody(content);
  return { ok: true, frontmatter: fm, body, path: args.path || null, size: content.length };
}

async function jsNativeList(args, vaultRoot) {
  const folder = args.folder || "";
  const targetDir = join(vaultRoot, folder);
  const files = await scanMdFiles(targetDir);
  const limit = parseInt(args.limit) || 50;
  const results = [];
  for (const f of files.slice(0, limit)) {
    const fullPath = join(targetDir, f);
    const content = await readFile(fullPath, "utf-8");
    const title = extractTitle(content) || basename(f, ".md");
    const tags = extractTags(content);
    const statInfo = await stat(fullPath);
    results.push({
      path: folder ? `${folder}/${f}` : f,
      title,
      tags,
      size: statInfo.size,
      modified: statInfo.mtime.toISOString(),
    });
  }
  return { ok: true, folder: folder || "(root)", count: results.length, total: files.length, notes: results };
}

async function jsNativeSearch(args, vaultRoot) {
  const query = args.query || "";
  const files = await scanMdFiles(vaultRoot);
  const limit = parseInt(args.limit) || 10;
  const results = [];
  for (const f of files) {
    if (results.length >= limit) break;
    const content = await readFile(join(vaultRoot, f), "utf-8");
    if (content.toLowerCase().includes(query.toLowerCase())) {
      const title = extractTitle(content) || basename(f, ".md");
      const idx = content.toLowerCase().indexOf(query.toLowerCase());
      const start = Math.max(0, idx - 50);
      const snippet = content.substring(start, start + 200).replace(/\n/g, " ");
      results.push({ path: f, title, snippet: `...${snippet}...` });
    }
  }
  return { ok: true, query, count: results.length, results };
}

async function jsNativeGraph(args, vaultRoot) {
  const files = await scanMdFiles(vaultRoot);
  const nodes = [];
  const edges = [];
  const stemMap = new Map();

  for (const f of files) {
    const content = await readFile(join(vaultRoot, f), "utf-8");
    const title = extractTitle(content) || basename(f, ".md");
    const fnameStem = normalizeStem(basename(f, ".md"));
    const titleStem = normalizeStem(title);
    stemMap.set(titleStem, f);
    if (fnameStem !== titleStem) stemMap.set(fnameStem, f);
    nodes.push({ path: f, title, stem: titleStem });
  }

  for (const node of nodes) {
    const content = await readFile(join(vaultRoot, node.path), "utf-8");
    const links = extractWikilinks(content);
    for (const link of links) {
      const linkStem = normalizeStem(link);
      const target = stemMap.get(linkStem);
      if (target) {
        edges.push({ source: node.path, target, link });
      } else {
        edges.push({ source: node.path, target: null, link, broken: true });
      }
    }
  }

  const broken = edges.filter(e => e.broken).length;
  return {
    ok: true, tool: "vault_graph",
    totalNodes: nodes.length, totalEdges: edges.length, brokenLinks: broken,
    nodes, edges,
  };
}

async function jsNativeGraphInspect(args, vaultRoot) {
  const graphResult = await jsNativeGraph(args, vaultRoot);
  const { nodes, edges } = graphResult;

  const stemPathMap = new Map();
  for (const n of nodes) {
    stemPathMap.set(n.stem, n.path);
  }

  const brokenLinks = edges.filter(e => e.broken).map(e => ({ source: e.source, target: e.link }));
  const inDegree = new Map();
  for (const e of edges) {
    if (!e.broken && e.target) {
      inDegree.set(e.target, (inDegree.get(e.target) || 0) + 1);
    }
  }
  const orphans = nodes.filter(n => !inDegree.has(n.path) && !n.path.startsWith("00_System/") && !n.path.startsWith("04_Sessions/")).map(n => n.path);

  const bracketErrors = [];
  const mermaidErrors = [];
  let totalMermaidBlocksFound = 0;
  let totalMermaidErrorsFound = 0;

  for (const n of nodes) {
    const content = await readFile(join(vaultRoot, n.path), "utf-8");
    const anomalies = detectBracketAnomalies(content);
    if (anomalies.count > 0) {
      bracketErrors.push({ note: n.path, ...anomalies });
    }

    const mermaidResult = guardMermaidSyntax(content);
    if (mermaidResult.blocks_found > 0) {
      totalMermaidBlocksFound += mermaidResult.blocks_found;
      if (!mermaidResult.ok) {
        mermaidErrors.push({ note: n.path, ...mermaidResult });
        totalMermaidErrorsFound += mermaidResult.errors.length;
      }
    }
  }

  return {
    ok: true, tool: "vault_graph_inspect",
    vault_root: vaultRoot,
    summary: {
      total_notes: nodes.length,
      total_edges: edges.length,
      broken_links: brokenLinks.length,
      syntax_errors: bracketErrors.length,
      mermaid_blocks: totalMermaidBlocksFound,
      mermaid_errors: totalMermaidErrorsFound,
      orphans: orphans.length,
    },
    broken_links: brokenLinks,
    syntax_errors: bracketErrors,
    mermaid_errors: mermaidErrors,
    orphans,
  };
}

async function jsNativeTokens(args, vaultRoot) {
  const files = await scanMdFiles(vaultRoot);
  let totalTokens = 0;
  const perFile = [];
  for (const f of files.slice(0, 50)) {
    const content = await readFile(join(vaultRoot, f), "utf-8");
    const tokens = heuristicTokenCount(content);
    totalTokens += tokens;
    perFile.push({ path: f, tokens });
  }
  return { ok: true, total_files_scanned: perFile.length, total_tokens: totalTokens, per_file: perFile };
}

async function jsNativeTokenCounter(args) {
  const content = args.content || "";
  const tokens = heuristicTokenCount(content);
  return { ok: true, content_length: content.length, estimated_tokens: tokens, model: args.model || "heuristic" };
}

async function jsNativeFundamentals(args, vaultRoot) {
  const files = await scanMdFiles(vaultRoot);
  const results = [];
  let passCount = 0;
  const total = Math.min(files.length, 50);

  for (const f of files.slice(0, 50)) {
    const content = await readFile(join(vaultRoot, f), "utf-8");
    const fm = parseFrontmatter(content);
    const [, body] = parseFrontmatterWithBody(content);
    const bodyLines = body.split("\n").filter(l => l.trim() && !l.trim().startsWith("#") && !/^[-*]\s*$/.test(l.trim())).length;
    const words = body.split(/\s+/).filter(w => w.length > 1).length;

    const checks = {
      F1_integrity: !!(fm.id && fm.title && fm.createdAt),
      F2_consistency: true,
      F3_completeness: !!(fm.updatedAt && bodyLines >= 3),
      F5_validity: true,
      F7_authenticity: !!fm.agent,
      content_lines: bodyLines,
      content_words: words,
    };
    if (Object.values(checks).filter(v => typeof v === "boolean").every(Boolean)) passCount++;
    results.push({ path: f, ...checks });
  }

  return { ok: true, total_checked: total, passed: passCount, compliance_pct: Math.round(100 * passCount / total), results };
}

function heuristicTokenCount(text) {
  return Math.ceil(text.length / 4);
}

async function jsNativeBackupBase64(args, vaultRoot) {
  const label = args.label || `backup-${new Date().toISOString().replace(/[:.]/g, "-")}`;
  // La etiqueta es un nombre de fichero, no una ruta: `../../x` sacaba el
  // backup del vault (AP-36) por `join` (2026-12-02).
  if (typeof label !== "string" || /[\\/]/.test(label) || label.includes("..")) {
    throw new Error(`label inválida: "${label}" debe ser un nombre de fichero, sin separadores ni '..'`);
  }
  // AP-36 (contención): backups DENTRO del vault; collectAllFiles ya excluye vault-backups.
  const backupDir = join(vaultRoot, "vault-backups");
  await mkdir(backupDir, { recursive: true });

  const unreadableDirs = [];
  const files = await collectAllFiles(vaultRoot, unreadableDirs);
  const entries = [];
  // Un fichero que no se puede leer se salta —un backup no puede caerse porque
  // algo esté bloqueado— pero **no en silencio**: `catch (_) {}` convertía un
  // backup incompleto en un backup con `ok: true`, que es la peor forma de
  // fallo posible en la tool cuyo trabajo entero es que no se pierda nada.
  // Es el mismo arreglo que v39.3 hizo en `vault_audit` y `vault_onboard`:
  // saltar sigue siendo correcto, lo que no vale es que el envelope no lo diga.
  const degraded = [...unreadableDirs];
  for (const relPath of files) {
    const fullPath = join(vaultRoot, relPath);
    try {
      const content = await readFile(fullPath);
      entries.push({ path: relPath.replace(/\\/g, "/"), content: content.toString("base64") });
    } catch (e) {
      degraded.push({ path: relPath.replace(/\\/g, "/"), reason: String(e && e.message || e) });
    }
  }

  const version = readStandardVersion(vaultRoot);

  const manifest = {
    vault_name: vaultRoot.split(/[/\\]/).pop(),
    vault_root: vaultRoot,
    version,
    created_at: new Date().toISOString(),
    label,
    file_count: entries.length,
    checksum: createHash("sha256").update(JSON.stringify(entries.map(e => e.path).sort())).digest("hex"),
  };

  const payload = JSON.stringify({ manifest, entries });
  const compressed = deflateSync(payload);
  const b64 = compressed.toString("base64");

  const backupFile = join(backupDir, `${label}.b64zip.json`);
  await writeFile(backupFile, JSON.stringify({ manifest, b64_size: b64.length, b64_data: b64 }, null, 2));

  return {
    ok: true, tool: "vault_backup_base64",
    // `path`, `files_included` y `size_bytes` son los tres campos que declara
    // `00_System/tool-spec.json` y que esta implementación nunca devolvió: de
    // los cuatro del contrato solo coincidía `ok`. Los nombres antiguos se
    // conservan (no-derogación) porque un consumidor puede estar leyéndolos.
    path: backupFile,
    files_included: entries.length,
    size_bytes: b64.length,
    backup_path: backupFile,
    manifest,
    b64_size: b64.length,
    degraded,
    message: `Backup created: ${backupFile} (${entries.length} files, ${(b64.length / 1024).toFixed(1)} KB base64)`
      + (degraded.length ? ` — ${degraded.length} file(s) unreadable and omitted` : ""),
  };
}

// Tope de lo que el restore descomprime. El backup es entrada no confiable y
// `inflateSync` sin límite deja que unos KB de base64 pidan gigas de memoria.
const RESTORE_MAX_BYTES = Number(process.env.VAULT_RESTORE_MAX_BYTES) || Number(envDefault("VAULT_RESTORE_MAX_BYTES"));

async function jsNativeRestoreBase64(args, vaultRoot) {
  const tool = "vault_restore_base64";
  if (!args.path) return construirError(tool, "MISSING_REQUIRED_ARG", "Falta --path: el fichero .b64zip.json del backup.");

  // AP-36 — `path` se leía tal cual: cualquier JSON del disco, y el mensaje
  // de error decía si existía. Los backups viven en el vault; la ruta se
  // resuelve contra él y se contiene, como `entry.path` más abajo.
  let backupPath;
  try {
    backupPath = assertWithinVault(isAbsolute(args.path) ? args.path : join(vaultRoot, args.path), vaultRoot);
  } catch (_) {
    return construirError(tool, "INVALID_PATH", "La ruta del backup sale del vault.");
  }

  let data;
  try { data = JSON.parse(await readFile(backupPath, "utf-8")); } catch (e) {
    // Sin `e.message`: lleva la ruta absoluta del disco del usuario.
    return e && e.code === "ENOENT"
      ? construirError(tool, "BACKUP_NOT_FOUND", "No existe ese fichero de backup en el vault.")
      : construirError(tool, "BACKUP_MANIFEST_INVALID", "El fichero de backup no es JSON legible.", { causa: "ilegible" });
  }

  if (!data || typeof data.b64_data !== "string") {
    return construirError(tool, "BACKUP_MANIFEST_INVALID", "El backup no trae b64_data.", { causa: "sin_datos" });
  }

  let backup;
  try {
    const compressed = Buffer.from(data.b64_data, "base64");
    backup = JSON.parse(inflateSync(compressed, { maxOutputLength: RESTORE_MAX_BYTES }).toString("utf-8"));
  } catch (e) {
    if (e && e.code === "ERR_BUFFER_TOO_LARGE") {
      return construirError(tool, "SOURCE_TOO_LARGE",
        `El backup descomprimido supera ${RESTORE_MAX_BYTES} bytes (VAULT_RESTORE_MAX_BYTES).`);
    }
    return construirError(tool, "BACKUP_MANIFEST_INVALID", "El contenido del backup no se puede descomprimir.", { causa: "ilegible" });
  }
  const { manifest, entries } = backup || {};
  if (!manifest || typeof manifest.created_at !== "string" || !Array.isArray(entries)) {
    return construirError(tool, "BACKUP_MANIFEST_INVALID", "El backup no trae manifest.created_at o entries.", { causa: "sin_manifiesto" });
  }

  const confirm = args.confirm;
  if (confirm !== "true" && confirm !== true) {
    return {
      ok: false, need_confirm: true,
      manifest,
      warning: "DESTRUCTIVE operation. Add --confirm true to proceed.",
      hint: `This will restore ${manifest.file_count} files from backup '${manifest.label}' created at ${manifest.created_at}. Current vault content will be replaced.`,
    };
  }

  // AP-36 (contención): el destino iba a `join(vaultRoot, "..")`, o sea una
  // copia entera del vault escrita como hermana del vault, fuera de él. La
  // intención —no pisar el original— es correcta y se conserva; lo que cambia
  // es dónde cae, que ahora es `vault-backups/` dentro del vault, junto al
  // propio backup del que se restaura.
  const restoreDir = join(vaultRoot, "vault-backups",
    `restore-${manifest.created_at.replace(/[:.]/g, "-")}`);
  // `entry.path` se contiene contra `restoreDir`, así que si el propio
  // `restoreDir` (o `vault-backups/`) es un enlace que sale del vault, esa
  // contención es contra el destino del enlace. Se contiene primero contra el vault.
  try {
    assertWithinVault(restoreDir, vaultRoot);
  } catch (_) {
    return construirError(tool, "INVALID_PATH", "El directorio de restauración sale del vault.");
  }
  await mkdir(restoreDir, { recursive: true });

  let restored = 0;
  const rejected = [];
  for (const entry of entries) {
    const target = join(restoreDir, entry.path);
    // `entry.path` viene del fichero de backup, que es entrada no confiable:
    // un `../` en la ruta escribía donde quisiera el que fabricó el backup.
    // `assertWithinVault` ya existía en este mismo módulo y no se usaba aquí.
    try {
      assertWithinVault(target, restoreDir);
    } catch (e) {
      rejected.push({ path: entry.path, reason: String(e && e.message || e) });
      continue;
    }
    await mkdir(dirname(target), { recursive: true });
    await writeFile(target, Buffer.from(entry.content, "base64"));
    restored++;
  }

  return {
    ok: true, tool: "vault_restore_base64",
    path: restoreDir,
    restored_to: restoreDir,
    manifest,
    files_restored: restored,
    rejected,
    warning: "Content restored to a NEW directory under vault-backups/. Original vault content was NOT modified. Review the restored content before replacing."
      + (rejected.length ? ` ${rejected.length} entry/entries rejected for escaping the restore directory.` : ""),
  };
}

// `fallos`, si se pasa, recibe cada directorio que no se pudo listar, con la
// ruta relativa a `base`. Sin él el recorrido seguía igual pero en silencio:
// `catch (_) {}` hacía desaparecer el directorio entero del backup (AP-51).
async function collectAllFiles(dir, fallos = null, base = dir) {
  const results = [];
  const SKIP = new Set([".git", "node_modules", "__pycache__", ".history", ".locks", "vault-backups", ".vault-fix-backup"]);
  try {
    const entries = await readdir(dir, { withFileTypes: true });
    for (const e of entries) {
      if (e.name.startsWith(".") || SKIP.has(e.name)) continue;
      const full = join(dir, e.name);
      if (e.isDirectory()) {
        const sub = await collectAllFiles(full, fallos, base);
        results.push(...sub.map(s => join(e.name, s)));
      } else {
        results.push(e.name);
      }
    }
  } catch (e) {
    if (!fallos) throw e;
    fallos.push({ path: relative(base, dir).split(sep).join("/") || ".", reason: String(e && e.code || e && e.message || e) });
  }
  return results;
}

async function scanMdFiles(dir) {
  const results = [];
  try {
    const entries = await readdir(dir, { withFileTypes: true });
    for (const e of entries) {
      if (e.name.startsWith(".")) continue;
      const full = join(dir, e.name);
      if (e.isDirectory()) {
        const sub = await scanMdFiles(full);
        results.push(...sub.map(s => join(e.name, s)));
      } else if (e.name.endsWith(".md")) {
        results.push(e.name);
      }
    }
  } catch (e) {
    // AP-51: una carpeta ausente es una lista vacía legítima; ilegible no.
    if (!(e && e.code === "ENOENT")) throw e;
  }
  return results;
}

async function dispatchJsNative(name, args, vaultRoot) {
  // La guarda es `JS_NATIVE_TOOLS`, no este `switch`: los `case` de las siete
  // superseded siguen aquí para no perder su contrato, pero no se alcanzan
  // porque el llamante consulta el conjunto antes de entrar. Si alguien vuelve
  // a meter un nombre con `.py` en el conjunto, `tests/test_mcp_runner.py` lo
  // caza contrastando el envelope contra el del script.
  if (!JS_NATIVE_TOOLS.has(name)) return null;
  switch (name) {
    // superseded_by: scripts/<name>.py — ver la nota de JS_NATIVE_TOOLS
    case "vault_read": return jsNativeRead(args, vaultRoot);
    case "vault_list": return jsNativeList(args, vaultRoot);
    case "vault_search": return jsNativeSearch(args, vaultRoot);
    case "vault_graph": return jsNativeGraph(args, vaultRoot);
    case "vault_graph_inspect": return jsNativeGraphInspect(args, vaultRoot);
    case "vault_tokens": return jsNativeTokens(args, vaultRoot);
    case "vault_token_counter": return jsNativeTokenCounter(args);
    case "vault_fundamentals": return jsNativeFundamentals(args, vaultRoot);
    case "vault_backup_base64": return jsNativeBackupBase64(args, vaultRoot);
    case "vault_restore_base64": return jsNativeRestoreBase64(args, vaultRoot);
    default: return null;
  }
}

// ============================================================================
// SECCIÓN 3: MCP Protocol (JSON-RPC 2.0)
// ============================================================================

// `version` es un getter y no un valor: este objeto se evalúa al cargar el
// módulo y `loadCatalog()` corre en `main()`, así que copiar el número aquí lo
// habría congelado en el respaldo justo cuando el catálogo sí cargó (AP-49, la
// misma razón por la que `vault_entorno.leer()` resuelve al llamarse).
const SERVER_INFO = {
  name: "vault-mcp-server",
  get version() { return VERSION; },
};

const CAPABILITIES = {
  tools: { listChanged: false },
  resources: { listChanged: false, subscribe: false },
};

let initialized = false;
let clientCapabilities = null;
// Sin declarar, `handleInitialize` en stdio lanzaba ReferenceError (módulo ES)
// y el servidor no respondía al handshake de ningún cliente (v40.34).
let clientInfo = null;

function jsonrpcResult(id, result) {
  return { jsonrpc: "2.0", id, result };
}

function jsonrpcError(id, code, message, data) {
  return { jsonrpc: "2.0", id, error: { code, message, data } };
}

function handleInitialize(params, session) {
  if (session) {
    session.clientCapabilities = params.capabilities || {};
    session.clientInfo = params.clientInfo || null;
  } else {
    clientCapabilities = params.capabilities || {};
    clientInfo = params.clientInfo || null;
  }
  return {
    protocolVersion: "2024-11-05",
    serverInfo: SERVER_INFO,
    capabilities: CAPABILITIES,
  };
}

function handleInitialized(session) {
  if (session) {
    session.initialized = true;
    if (session.clientInfo?.name && MODEL_MAPPING[session.clientInfo.name]) {
      session.clientModelProfile = MODEL_MAPPING[session.clientInfo.name];
      log("info", `Model profile auto-detected: ${session.clientInfo.name} → ${session.clientModelProfile}`);
    }
  } else {
    initialized = true;
  }
  log("info", "MCP session initialized");
  return {};
}

async function handleToolsList(params, session) {
  // Solo se exponen via MCP las tools con exposed_via_mcp !== false.
  // Las de gobernanza (Normas), meta e internal viven en el catálogo
  // para vault_smoke y vault_spec_validate, pero no en el MCP del agente.
  const tools = Object.values(TOOLS_CATALOG)
    .filter(t => t.exposed_via_mcp !== false)
    .filter(t => !TOOLS_DEL_PERFIL || TOOLS_DEL_PERFIL.has(t.name))
    .filter(t => permitidaPorToken(t, session))
    .map(t => ({
      name: t.name,
      description: t.description,
      inputSchema: t.inputSchema || { type: "object", properties: {}, required: [] },
    }));

  return { tools };
}

// ============================================================================
// SECCIÓN 3.5: Coordinador CQRS Lectura / Escritura / Barrera Global
// ============================================================================

function maxReadsConfigurado() {
  const crudo = parseInt(process.env.VAULT_MCP_MAX_READS || "", 10);
  if (Number.isFinite(crudo) && crudo >= 1) return crudo;
  return Math.max(1, Number(envDefault("VAULT_MCP_MAX_READS")) || 4);
}

/**
 * Clasificación CQRS de una tool: `read`, `write` o `global`.
 * Sale exclusivamente de `tools-catalog.json` (dueño único en Python, AP-05/AP-57).
 * Ante ausencia de catálogo cae cerrado en `global` para no correr mutaciones en paralelo.
 */
function accessModeDe(name) {
  if (TOOLS_SIN_CATALOGO.has(name)) return "read";
  const tool = Object.prototype.hasOwnProperty.call(TOOLS_CATALOG, name) ? TOOLS_CATALOG[name] : null;
  if (!tool) return "global";
  if (tool.access_mode === "read" || tool.access_mode === "write" || tool.access_mode === "global") {
    return tool.access_mode;
  }
  return tool.side_effects && tool.side_effects.length ? "write" : "read";
}

/** Clave de serialización para escrituras acotadas por carpeta (regenera `index.md`). */
function claveRecursoEscritura(name, args) {
  const destino = args?.folder || args?.path;
  if (typeof destino === "string" && destino.trim()) {
    let norm = destino.replace(/\\/g, "/").replace(/^\/+|\/+$/g, "");
    if (!args?.folder && /\.md$/i.test(norm) && norm.includes("/")) {
      norm = norm.slice(0, norm.lastIndexOf("/"));
    }
    if (norm) return `folder:${norm}`;
  }
  return "vault:write";
}

/**
 * Coordinador asíncrono RW con tres carriles:
 * - `read`: en paralelo hasta `maxReads`, salvo que haya una barrera `global` activa o en cola.
 * - `write`: exclusivo por `resourceKey` (carpeta), paralelo entre carpetas distintas.
 * - `global`: barrera exclusiva; drena activas y retiene entrantes (sin inanición).
 * Garantiza liberación en `finally` ante cualquier excepción o timeout.
 */
class AsyncRWCoordinator {
  constructor(maxReads = 4) {
    this.maxReads = Math.max(1, Number(maxReads) || 4);
    this.activeReads = 0;
    this.activeWritesByKey = new Map();
    this.activeGlobal = false;
    this.pendingGlobals = [];
    this.pendingReads = [];
    this.pendingWritesByKey = new Map();
  }

  stats() {
    let pendingWrites = 0;
    for (const q of this.pendingWritesByKey.values()) pendingWrites += q.length;
    return {
      maxReads: this.maxReads,
      activeReads: this.activeReads,
      activeWriteKeys: this.activeWritesByKey.size,
      activeGlobal: this.activeGlobal,
      pendingReads: this.pendingReads.length,
      pendingWrites,
      pendingGlobals: this.pendingGlobals.length,
    };
  }

  _hasPendingWrites() {
    for (const q of this.pendingWritesByKey.values()) {
      if (q.length > 0) return true;
    }
    return false;
  }

  _acquireRead() {
    if (
      !this.activeGlobal
      && this.pendingGlobals.length === 0
      && this.activeWritesByKey.size === 0
      && !this._hasPendingWrites()
      && this.activeReads < this.maxReads
    ) {
      this.activeReads++;
      return Promise.resolve();
    }
    return new Promise((resolve) => { this.pendingReads.push(resolve); });
  }

  _acquireWrite(key) {
    const k = key || "vault:write";
    if (
      !this.activeGlobal
      && this.pendingGlobals.length === 0
      && this.activeReads === 0
      && !this.activeWritesByKey.has(k)
    ) {
      this.activeWritesByKey.set(k, 1);
      return Promise.resolve();
    }
    return new Promise((resolve) => {
      if (!this.pendingWritesByKey.has(k)) this.pendingWritesByKey.set(k, []);
      this.pendingWritesByKey.get(k).push(resolve);
    });
  }

  _acquireGlobal() {
    if (!this.activeGlobal && this.activeReads === 0 && this.activeWritesByKey.size === 0) {
      this.activeGlobal = true;
      return Promise.resolve();
    }
    return new Promise((resolve) => { this.pendingGlobals.push(resolve); });
  }

  _drain() {
    if (this.activeGlobal) return;
    if (this.pendingGlobals.length > 0) {
      if (this.activeReads === 0 && this.activeWritesByKey.size === 0) {
        this.activeGlobal = true;
        const nextGlobal = this.pendingGlobals.shift();
        nextGlobal();
      }
      return;
    }
    if (this.activeReads === 0 && this._hasPendingWrites()) {
      for (const [k, queue] of [...this.pendingWritesByKey.entries()]) {
        if (queue.length === 0) {
          this.pendingWritesByKey.delete(k);
          continue;
        }
        if (!this.activeWritesByKey.has(k)) {
          this.activeWritesByKey.set(k, 1);
          const nextWrite = queue.shift();
          if (queue.length === 0) this.pendingWritesByKey.delete(k);
          nextWrite();
        }
      }
      return;
    }
    if (this.activeWritesByKey.size === 0) {
      while (this.pendingReads.length > 0 && this.activeReads < this.maxReads) {
        this.activeReads++;
        const nextRead = this.pendingReads.shift();
        nextRead();
      }
    }
  }

  async run(mode, resourceKey, fn) {
    const k = resourceKey || "vault:write";
    if (mode === "read") {
      await this._acquireRead();
      try { return await fn(); } finally {
        this.activeReads--;
        this._drain();
      }
    }
    if (mode === "write") {
      await this._acquireWrite(k);
      try { return await fn(); } finally {
        this.activeWritesByKey.delete(k);
        this._drain();
      }
    }
    await this._acquireGlobal();
    try { return await fn(); } finally {
      this.activeGlobal = false;
      this._drain();
    }
  }
}

const rwCoordinator = new AsyncRWCoordinator(maxReadsConfigurado());

async function handleToolsCall(params, session) {
  const name = params?.name;
  const args = params?.arguments || {};

  if (!name) {
    return formatToolError("missing_tool_name", "Tool name is required");
  }

  const rechazo = comprobarLlamada(name, args, session);
  if (rechazo) {
    log("warn", `Tool ${name} rechazada: ${rechazo.message}`);
    return formatToolError(rechazo.code, rechazo.message, name);
  }
  const schema = TOOLS_CATALOG[name]?.inputSchema;
  const mode = accessModeDe(name);
  const resourceKey = mode === "write" ? claveRecursoEscritura(name, args) : null;

  log("info", `Executing tool: ${name} [${mode}]`, args);

  return await rwCoordinator.run(mode, resourceKey, async () => {
  try {
    const vaultRoot = session?.vaultRoot || resolveVaultRoot(session?.sessionId);

    if ((name === "vault_write" || name === "vault_append") && args.content) {
      const guard = await runGuardChain(args.content, args.folder, vaultRoot);
      if (!guard.ok) {
        await TraceLog.record(name, args, { ok: false, guard_result: guard }, vaultRoot);
        return formatToolError("GUARD_CHAIN_FAILED",
          `Guard chain blocked at ${guard.failed_at}: ${JSON.stringify(guard.results[guard.failed_at])}`, name);
      }
    }

    if (name === "vault_write") {
      const tagGuard = guardTagCompleteness(args, args.folder);
      if (!tagGuard.ok) {
        return formatToolError("GUARD_CHAIN_FAILED",
          `Guard chain blocked at tagCompleteness: ${JSON.stringify(tagGuard)}`, name);
      }
    }

    if (name === "vault_health") {
      const result = await runHealthCheck(vaultRoot);
      await TraceLog.record(name, args, result, vaultRoot);
      return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
               ...(result?.ok === false ? { isError: true } : {}) };
    }

    if (name === "vault_registry") {
      return { content: [{ type: "text", text: JSON.stringify({
        ok: true,
        ...(VAULT_DISCOVERY_INCOMPLETE ? { discovery_incomplete: { ...VAULT_DISCOVERY_INCOMPLETE } } : {}),
        vaults: [...VAULT_REGISTRY.values()].map(v => ({
          name: v.name,
          version: v.version,
          notes: v.notes,
          notes_scope: v.notes_scope || ALCANCE_DEL_RECuento,
          ...(v.origin ? { origin: v.origin } : {}),
          ...(typeof v.has_access_policy === "boolean" ? { has_access_policy: v.has_access_policy } : {}),
          ...(v.notes_incomplete ? { notes_incomplete: v.notes_incomplete } : {}),
          path: v.path,
          lastSeen: v.lastSeen,
        })),
      }, null, 2) }] };
    }

    let result;
    if (name === "vault_gobernanza") {
      result = await executePythonTool("__module__:vault.gobernanza.tool", args, vaultRoot, session, schema);
    } else if (JS_NATIVE_TOOLS.has(name)) {
      result = await dispatchJsNative(name, args, vaultRoot);
    } else if (name === "vault_graph_fix" || name === "vault_graph_inspect") {
      const scriptName = name + ".py";
      const scriptPath = join(SCRIPTS_DIR, scriptName);
      // El tercer argumento existía y no lo pasaba nadie: `env.VAULT_ROOT =
      // vaultRoot` era código muerto, y `--vault <ruta>` solo movía una
      // variable de módulo que el hijo Python nunca veía. El vault contra el
      // que corría la tool era el que la autodetección encontrara — es decir,
      // no necesariamente el que el servidor tiene abierto. Los tests no lo
      // veían porque sembraban VAULT_ROOT en el entorno del padre.
      result = await executePythonTool(scriptPath, args, vaultRoot, session, schema,
        TOOLS_CATALOG[name]?.json_flag === true);
    } else {
      const tool = TOOLS_CATALOG[name];
      if (!tool || !tool.script) {
        return formatToolError("tool_not_found", `Tool '${name}' not found.`, name);
      }
      const scriptPath = join(SCRIPTS_DIR, tool.script);
      result = await executePythonTool(scriptPath, args, vaultRoot, session, schema,
        TOOLS_CATALOG[name]?.json_flag === true);
    }

    await TraceLog.record(name, args, result, vaultRoot);

    // El mapa de stems se cachea por proceso, y la caché **no se invalidaba
    // nunca**: una nota escrita durante esta sesión no se podía enlazar y el
    // guard `referencedNotes` la daba por inexistente (medido el 2026-11-08
    // contra el vault `vault dev codex`: dos rechazos de escritura y una nota
    // que quedó `notIntegrated`). La invalidación es perezosa —el mapa se
    // rehace en la siguiente comprobación de enlaces— y solo hace falta si la
    // operación pudo escribir algo.
    if (TOOLS_CATALOG[name]?.side_effects) {
      invalidateStemPathCache();
    }

    // AP-44: el cliente MCP decide si la llamada falló por `isError`, no
    // abriendo el texto. Sin esto, leer una nota inexistente era un éxito.
    return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
             ...(result?.ok === false ? { isError: true } : {}) };
  } catch (e) {
    log("error", `Tool ${name} failed: ${e.message}`);
    return formatToolError("TOOL_EXECUTION_FAILED", e.message, name);
  }
  });
}

// AP-40 en la dirección inversa: el servidor no acepta lo que el catálogo no
// publica. Hasta v40.34 convertía cualquier clave en `--clave`, publicada o no,
// y no miraba `exposed_via_mcp` al ejecutar: `root` —que el catálogo retira a
// propósito— llevaba a `vault_graph_fix` a escribir en la carpeta que nombrara
// el agente, y `vault_norms` se ejecutaba sin salir en `tools/list`. Se rechaza
// aquí, antes de arrancar un proceso, con el esquema que el cliente ya vio.
const TOOLS_SIN_CATALOGO = new Set(["vault_health", "vault_registry"]);

function esObjetoPlano(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

function comprobarLlamada(name, args, session) {
  if (!esObjetoPlano(args)) {
    return { code: "INVALID_ARGS", message: "`arguments` tiene que ser un objeto" };
  }
  if (TOOLS_SIN_CATALOGO.has(name)) {
    const perfilActivo = session?.perfilToken || ROL_STDIO;
    // Auditoría de capas/Archify (SP-04/SP-05): `vault_registry` expone rutas
    // absolutas de vaults en disco; sesiones acotadas por perfil o rol restringido
    // no pueden saltarse el control de acceso por estar fuera del catálogo.
    if (name === "vault_registry") {
      if (TOOLS_DEL_PERFIL && !TOOLS_DEL_PERFIL.has(name)) {
        return {
          code: "tool_not_found",
          message: `Tool '${name}' no está en el perfil '${PERFIL}' (VAULT_MCP_PERFIL).`,
        };
      }
      if (perfilActivo && perfilActivo !== perfilMayor()) {
        return {
          code: "tool_not_found",
          message: `Tool '${name}' requiere el perfil de token '${perfilMayor()}' (VAULT_MCP_TOKENS / VAULT_MCP_ROL).`,
        };
      }
    }
    const sobran = Object.keys(args);
    return sobran.length
      ? { code: "INVALID_ARGS", message: `${name} no acepta parámetros: ${sobran.join(", ")}` }
      : null;
  }
  const tool = Object.prototype.hasOwnProperty.call(TOOLS_CATALOG, name) ? TOOLS_CATALOG[name] : null;
  if (!tool || tool.exposed_via_mcp === false) {
    return { code: "tool_not_found", message: `Tool '${name}' not found.` };
  }
  // `side_effects: []` es truthy en JS: el chequeo anterior bloqueaba también
  // las tools de lectura y enmascaraba que el filtro de recurso no normalizaba
  // rutas. Mismo criterio que `modoDeTool` (lista no vacía = escritura).
  const escribe = Array.isArray(tool.side_effects) ? tool.side_effects.length > 0 : Boolean(tool.side_effects);
  if (session?.crossVaultReadOnly && escribe) {
    return {
      code: "PERMISSION_DENIED",
      message: `Tool '${name}' bloqueada: la sesión cruzada sobre '${session.vaultName}' es estrictamente read_only (AP-36 / access-policy.json).`,
    };
  }
  if (session?.crossVaultReadOnly || session?.crossVaultGrant) {
    const denegada = _comprobarLlamadaCruzada(name, args, session);
    if (denegada) return denegada;
  }
  // Lo que `tools/list` no ofreció a este cliente tampoco se ejecuta (AP-40).
  if (TOOLS_DEL_PERFIL && !TOOLS_DEL_PERFIL.has(name)) {
    return {
      code: "tool_not_found",
      message: `Tool '${name}' no está en el perfil '${PERFIL}' (VAULT_MCP_PERFIL).`,
    };
  }
  // Ni lo que el token de la sesión no deja ver (A-13).
  if (!permitidaPorToken(tool, session)) {
    return {
      code: "tool_not_found",
      message: `Tool '${name}' requiere el perfil de token '${tool.perfil_minimo || perfilMayor()}' (VAULT_MCP_TOKENS).`,
    };
  }
  // SP-05: bajo perfil `ejecutor`, `vault_ronda` solo puede leer (`activa`/`flags`)
  // o levantar banderas (`flag`), nunca abrir/cerrar rondas ni escribir en 04_Sessions/.
  const perfilActivo = session?.perfilToken || ROL_STDIO;
  if (perfilActivo === "ejecutor" && name === "vault_ronda" && (args.abrir || args.cerrar)) {
    return {
      code: "PERMISSION_DENIED",
      message: "SP-05: el perfil `ejecutor` no puede abrir ni cerrar rondas en `vault_ronda`; usa `flag`, `flags` o `activa`.",
    };
  }
  // S-P2-1: una tool de lectura puede tener flags que escriben (`vault_tokens
  // --reset` borra el log). El catálogo los publica en `write_flags` y exigen el
  // perfil de los escritores, `operador`, aunque la tool entera sea `lector`.
  const presenteFlag = (v) => v !== undefined && v !== null && v !== false && v !== "false";
  const flagsDeEscritura = (tool.write_flags || []).filter((f) => presenteFlag(args[f]));
  if (perfilActivo && flagsDeEscritura.length
    && PERFILES_DE_TOKEN.indexOf(perfilActivo) < PERFILES_DE_TOKEN.indexOf("operador")) {
    return {
      code: "PERMISSION_DENIED",
      message: `S-P2-1: '${name}' con ${flagsDeEscritura.map((f) => "--" + f).join(", ")} escribe y requiere el perfil \`operador\` (activo: ${perfilActivo}).`,
    };
  }
  // S-P1-3 (PAT-7): el perfil `lector` lee hasta `internal`. Las tools que
  // aceptan `max-sensitivity` (búsqueda, lectura, context pack) reciben ese
  // tope si no lo dan, y no pueden subirlo: antes un `lector` leía `restricted`.
  // El perfil más bajo de la pasarela (`lector`); no se nombra aquí (AP-57).
  if (PERFILES_DE_TOKEN.length && perfilActivo === PERFILES_DE_TOKEN[0]
    && tool.inputSchema?.properties?.["max-sensitivity"]) {
    const pedido = String(args["max-sensitivity"] ?? "").trim().toLowerCase();
    if (!pedido) {
      args["max-sensitivity"] = "internal";
    } else if (!(pedido in _ORDEN_SENSIBILIDAD_CRUZADA)
      || _ORDEN_SENSIBILIDAD_CRUZADA[pedido] > _ORDEN_SENSIBILIDAD_CRUZADA.internal) {
      return {
        code: "PERMISSION_DENIED",
        message: `PAT-7: el perfil \`lector\` no puede pedir max-sensitivity=${pedido} en '${name}' (tope: internal).`,
      };
    }
  }
  const error = validarArgumentos(tool.inputSchema || { properties: {} }, args)
    || validarAlternativas(tool.requires_one_of || [], args);
  return error ? { code: "INVALID_ARGS", message: `${name}: ${error}` } : null;
}

// «Al menos una de estas alternativas» (grupos excluyentes obligatorios de
// argparse, y lo que la función exige sin que argparse lo sepa). No viaja como
// `anyOf` en el esquema porque la API de Claude lo rechaza en el nivel
// superior; viaja junto a él y se hace cumplir aquí, antes del proceso hijo.
function validarAlternativas(restricciones, args) {
  const presente = (v) => v !== undefined && v !== null && v !== false && v !== "false";
  for (const alternativas of restricciones) {
    if (!alternativas.some((alt) => alt.every((k) => presente(args[k])))) {
      const texto = alternativas.map((alt) => alt.join(" + ")).join(" | ");
      return `falta el parámetro obligatorio: uno de ${texto}`;
    }
  }
  return null;
}

function esNumero(valor, tipo) {
  const n = typeof valor === "string" && valor.trim() !== "" ? Number(valor) : valor;
  return typeof n === "number" && Number.isFinite(n) && (tipo !== "integer" || Number.isInteger(n));
}

function esObjetoJson(texto) {
  try {
    return esObjetoPlano(JSON.parse(texto));
  } catch {
    return false;
  }
}

function validarArgumentos(schema, args) {
  const props = schema.properties || {};
  for (const [clave, valor] of Object.entries(args)) {
    if (!Object.prototype.hasOwnProperty.call(props, clave)) {
      const publicados = Object.keys(props).join(", ") || "ninguno";
      return `parámetro no publicado: ${clave} (publicados: ${publicados})`;
    }
    if (valor === null || valor === undefined) continue;
    // AP-36: `@file:<ruta>` es una comodidad de la CLI —quien la escribe lee
    // su propio disco—. Por MCP la ruta la elige el agente y el proceso hijo
    // lee el disco de quien instaló esto: medido en v40.34, `vault_write` con
    // `content: "@file:<cualquier fichero>"` lo copiaba a una nota, sin pasar
    // por el pre-vuelo de `vault_ingest`. Por MCP el contenido viaja en el valor.
    const atFile = (Array.isArray(valor) ? valor : [valor])
      .find((v) => typeof v === "string" && v.trimStart().startsWith("@file:"));
    if (atFile !== undefined) {
      return `${clave}: '@file:' no se acepta por MCP; pasa el contenido en el propio valor`;
    }
    const prop = props[clave];
    const tipo = prop.type || "string";
    if (tipo === "boolean") {
      if (!(typeof valor === "boolean" || valor === "true" || valor === "false")) {
        return `${clave} tiene que ser booleano`;
      }
    } else if (tipo === "array") {
      const items = prop.items?.type || "string";
      for (const e of Array.isArray(valor) ? valor : [valor]) {
        if (typeof e !== "string" && typeof e !== "number") {
          return `${clave} solo admite cadenas o números`;
        }
        if ((items === "integer" || items === "number") && !esNumero(e, items)) {
          return `${clave}: cada elemento tiene que ser ${items === "integer" ? "entero" : "numérico"} (${e})`;
        }
        // Un elemento de lista no puede ir con `=`: si empieza por guion,
        // argparse lo lee como otro flag y la línea de órdenes cambia.
        if (typeof e === "string" && e.startsWith("-")) {
          return `${clave}: un elemento no puede empezar por '-' (${e})`;
        }
      }
    } else if (tipo === "integer" || tipo === "number") {
      if (!esNumero(valor, tipo)) {
        return `${clave} tiene que ser ${tipo === "integer" ? "entero" : "numérico"}`;
      }
    } else if (tipo === "object") {
      // Un objeto, o su JSON en texto (lo que la CLI recibe). Cualquier otra
      // cosa llegaba a `json.loads` y salía como texto de uso de argparse.
      if (!esObjetoPlano(valor) && !(typeof valor === "string" && esObjetoJson(valor))) {
        return `${clave} tiene que ser un objeto JSON`;
      }
    } else if (Array.isArray(valor)) {
      return `${clave} no admite una lista`;
    } else if (esObjetoPlano(valor)) {
      // Un objeto donde el esquema publica texto acababa como su JSON en el
      // flag: la tool recibía `{"a":1}` como título sin que nadie lo pidiera.
      return `${clave} tiene que ser texto, no un objeto`;
    }
    // En una lista el enum acota cada elemento y vive en `items`.
    const enumes = prop.type === "array" ? prop.items?.enum : prop.enum;
    if (Array.isArray(enumes)) {
      const fuera = (Array.isArray(valor) ? valor : [valor]).filter((v) => !enumes.map(String).includes(String(v)));
      if (fuera.length) return `${clave}=${fuera.join(",")} fuera de [${enumes.join(", ")}]`;
    }
  }
  for (const obligatorio of schema.required || []) {
    if (args[obligatorio] === undefined || args[obligatorio] === null) {
      return `falta el parámetro obligatorio: ${obligatorio}`;
    }
  }
  return null;
}

/**
 * Argumentos ya validados → línea de órdenes de argparse. El tipo sale del
 * esquema, no del valor: adivinar por `"true"`/`"false"` convertía en flag un
 * texto que casualmente valía eso. Los escalares van como `--flag=valor`, así
 * que un valor que empieza por `--` sigue siendo un valor.
 */
function argumentosACli(args, schema) {
  const props = schema?.properties || {};
  const cli = [];
  for (const [key, value] of Object.entries(args)) {
    if (value === null || value === undefined) continue;
    // El nombre del param ES el sufijo exacto del flag de argparse (regenerado
    // de cada add_argument), con sus guiones o guiones bajos.
    const flag = "--" + key;
    const tipo = props[key]?.type || "string";
    if (tipo === "boolean") {
      if (value === true || value === "true") cli.push(flag);
      // Un `BooleanOptionalAction` publica `x-negable`: su `false` es `--no-<key>`.
      else if (props[key]?.["x-negable"] && (value === false || value === "false")) cli.push("--no-" + key);
    } else if (tipo === "array") {
      const elementos = (Array.isArray(value) ? value : [value]).map(String);
      // T-P3-8: un `action="append"` (`x-repetible`) repite el flag por elemento.
      if (props[key]?.["x-repetible"]) for (const e of elementos) cli.push(`${flag}=${e}`);
      else if (elementos.length) cli.push(flag, ...elementos);
    } else if (typeof value === "object") {
      // Params objeto (p. ej. --meta) viajan como JSON, no como "[object Object]".
      cli.push(`${flag}=${JSON.stringify(value)}`);
    } else {
      cli.push(`${flag}=${String(value)}`);
    }
  }
  return cli;
}

// AP-52 — el envelope de error con la forma de `construir_error` en Python:
// `category`, `severity`, `recovery` y `timestamp` salen del catálogo, que
// cruza la frontera por `tools-catalog.json` (`errors`). Un código que el
// catálogo no tiene cae a UNEXPECTED_ERROR, como en `get_error`.
function construirError(tool, code, message, extra = {}) {
  const entrada = ERROR_CATALOG[code] || ERROR_CATALOG.UNEXPECTED_ERROR
    || { category: "unknown", severity: "error", message: "", recovery: { action: "manual", hint: null, docs: null } };
  return {
    ok: false,
    tool: tool || "unknown",
    error_code: code,
    category: entrada.category,
    severity: entrada.severity,
    message: message || entrada.message,
    recovery: JSON.parse(JSON.stringify(entrada.recovery)),
    timestamp: new Date().toISOString().slice(0, 19) + "Z",
    ...extra,
  };
}

function formatToolError(error, message, tool) {
  return {
    content: [{ type: "text", text: JSON.stringify(construirError(tool, error, message), null, 2) }],
    isError: true,
  };
}

let PYTHON_CMD = null;

/**
 * El primer candidato que puede correr el toolkit y NO siempre es el primero
 * del PATH ni el `py` que sale primero a mano. Medido en CI (run
 * 40299732445, Windows), elegir `py` antes que nada hacía que el catálogo
 * entero saliera `TOOL_EXECUTION_FAILED` con `ModuleNotFoundError: import yaml`:
 *
 * - `py` es un launcher del sistema: resuelve el Python que tenga REGISTRADO
 *   la máquina — en el runner de GitHub, el preinstalado de la imagen base,
 *   sin PyYAML y distinto del intérprete donde el job hizo
 *   `pip install -e ".[dev]"`.
 * - `python` del PATH, en cambio, sí es el intérprete del toolkit en el
 *   checkout y en el venv de un tercero que instaló la wheel.
 *
 * Por eso el orden aquí es `python3`, `python` y `py` al final, y cada
 * candidato de este PATH se SONDEA con la única dependencia que
 * `pyproject.toml` declara (`import yaml`): un intérprete sin ella no puede
 * ejecutar ninguna tool, así que buscarlo "que exista" no basta.
 * VAULT_MCP_PYTHON (fijada por `vault mcp-path` a `sys.executable`) no se
 * sondea: es la elección explícita de quien instala y no se segunda adivina;
 * si no puede importar yaml, eso se avisa de una vez en el arranque en vez
 * de fallar tool a tool con el recovery de `VAULT_MCP_PYTHON`.
 */
function sondeo(cmd, args, timeoutMs) {
  try {
    execSync(`"${cmd}" ${args}`, { stdio: "ignore", timeout: timeoutMs });
    return true;
  } catch (_) { /* AP-51: el siguiente candidato decide, el error no se filtra aquí */ }
  return false;
}

function detectPython() {
  if (PYTHON_CMD) return PYTHON_CMD;
  const explícito = process.env.VAULT_MCP_PYTHON;
  if (explícito) {
    PYTHON_CMD = explícito;
    if (!sondeo(explícito, `-c "import yaml"`, 20000)) {
      log(
        "warn",
        `VAULT_MCP_PYTHON (${explícito}) no puede importar PyYAML. ` +
        `Las tools de Python fallarán; instalarlo (pip install PyYAML) o ` +
        `apuntar la variable al intérprete del toolkit (\`python -m vault ` +
        `mcp-path\` lo escribe por ti).`,
      );
    }
    return PYTHON_CMD;
  }
  const candidatos = ["python3", "python", "py"];
  const sin_yaml = [];
  for (const cmd of candidatos) {
    if (!sondeo(cmd, "--version", 5000)) continue; // no existe ese comando
    if (sondeo(cmd, `-c "import yaml"`, 20000)) {
      PYTHON_CMD = cmd;
      log("info", `Python detected: ${cmd}`);
      return cmd;
    }
    sin_yaml.push(cmd);
    log("warn", `Existe ${cmd} pero no puede importar PyYAML: pasando al siguiente.`);
  }
  // Degradado explícito: se avisa UNA VEZ en el arranque con la acción que lo
  // arregla, no con un TOOL_EXECUTION_FAILED por cada llamada. Se conserva el
  // primero que existió para que el error del hijo siga siendo el mismo.
  PYTHON_CMD = sin_yaml[0] ?? "python";
  log(
    "warn",
    `Ningún Python del PATH puede importar PyYAML (probados: ${candidatos.join(", ")}). ` +
    `Las tools de Python fallarán: instálalo en el intérprete del toolkit o ` +
    `fija VAULT_MCP_PYTHON (\`python -m vault mcp-path\` lo fija por ti).`,
  );
  return PYTHON_CMD;
}

/**
 * Presupuesto de las tools que recorren el vault entero, en s. Espejo de
 * `vault_errors.presupuesto_de_vault()`: `max(VAULT_TOOL_TIMEOUT, 3600)`.
 */
const PRESUPUESTO_DE_VAULT_S = 3600;
/** Margen para que el envelope `TOOL_TIMEOUT` del propio hijo llegue antes. */
const MARGEN_TIMEOUT_MS = 30000;

/**
 * Timeout del `spawn`, en ms: la guarda EXTERIOR, no el presupuesto de la tool.
 *
 * T-P1-2: aquí había `max(VAULT_TOOL_TIMEOUT, 120 s)`, más corto que los 3600 s
 * que `wrap_main(..., timeout=presupuesto_de_vault())` concede en Python a
 * init/reindex/audit/graph...: por MCP esas tools morían a los 120 s con un
 * `killed by signal` sin envelope, mientras por CLI terminaban. El hijo ya
 * aplica su propio presupuesto (el de por defecto para la mayoría, el de vault
 * para las largas) y devuelve `TOOL_TIMEOUT` estructurado; este límite solo
 * debe saltar si el hijo no lo hace, así que va por encima del mayor de ellos.
 */
function toolTimeoutMs() {
  const s = parseInt(process.env.VAULT_TOOL_TIMEOUT || "", 10);
  const declarado = (Number.isFinite(s) && s > 0) ? s : envDefault("VAULT_TOOL_TIMEOUT");
  return Math.max(declarado, PRESUPUESTO_DE_VAULT_S) * 1000 + MARGEN_TIMEOUT_MS;
}

/**
 * Envelope de un hijo que el transporte tuvo que matar. Antes se rechazaba con
 * `Error("Python process killed by signal SIGTERM")`: el agente no sabía si era
 * un timeout, si hubo escrituras ni qué hacer después.
 */
/** T-P3-6: tope declarado de la salida (stdout o stderr) de una tool por MCP. */
export const TOPE_SALIDA_TOOL_CHARS = 16 * 1024 * 1024;

function envelopeDeHijoMatado(scriptPath, signal, timeoutMs) {
  const tool = basename(String(scriptPath).replace(/^__module__:/, "")).replace(/\.py$/, "");
  return {
    ok: false,
    error_code: "TOOL_TIMEOUT",
    tool,
    error: `La tool ${tool} superó el límite del transporte MCP (${Math.round(timeoutMs / 1000)} s) y se detuvo con ${signal}.`,
    args: { timeout_seconds: Math.round(timeoutMs / 1000), signal, escrituras: "desconocidas" },
    nextActions: [
      "Revisa el estado con vault_doctor antes de reintentar: el corte no deshace escrituras previas.",
      "Si el trabajo es legítimamente largo, sube VAULT_TOOL_TIMEOUT y reinicia el servidor MCP.",
      "Para vaults grandes, ejecuta la tool por CLI (`python -m vault <tool>`).",
    ],
  };
}

// El envelope de una tool: JSON puro, o JSON precedido de un preámbulo
// (una tool puede imprimir una línea de progreso antes de su envelope). Si
// no hay envelope, no hay operación acreditada —y `ok: true` afirmaría una
// operación que nadie ha visto (familia AP-37).
function extraerEnvelope(texto) {
  const limpio = (texto || "").trim();
  if (!limpio) return null;
  try {
    const objeto = JSON.parse(limpio);
    return (objeto && typeof objeto === "object" && !Array.isArray(objeto)) ? objeto : null;
  } catch { /* AP-51: no es JSON puro; se busca el último objeto */ }
  const corte = limpio.lastIndexOf("\n{");
  if (corte >= 0) {
    try {
      const objeto = JSON.parse(limpio.slice(corte + 1));
      // El fragmento solo cuenta si trae `ok`: un `{` suelto de un preámbulo
      // no puede ser el envelope de la tool.
      if (objeto && typeof objeto === "object" && !Array.isArray(objeto) && "ok" in objeto) {
        return objeto;
      }
    } catch { /* AP-51: no hay envelope; se devuelve null */ }
  }
  return null;
}

function executePythonTool(scriptPath, args, vaultRoot, session, schema, modoJson = false) {
  return new Promise((resolve, reject) => {
    // Rewriting _→- in the flag broke underscore flags like --diagram_type /
    // --new_path / --source_path / --dry_run: the name goes verbatim.
    const cliArgs = argumentosACli(args, schema);
    // `json_flag` lo publica el catálogo para las tools que contestan en prosa
    // salvo que se les pida JSON. Sin esto el agente recibía `non_json_output`
    // justo donde el smoke, que sí lo pedía, daba el contrato por cumplido.
    if (modoJson && !cliArgs.includes("--json")) cliArgs.push("--json");

    const python = detectPython();
    const env = { ...process.env };
    if (vaultRoot) env.VAULT_ROOT = vaultRoot;
    // Search live visible notes for MCP, including root files and notes not yet indexed.
    if (scriptPath.endsWith(`${sep}vault_search.py`)) env.VAULT_MCP_LIVE_SEARCH = "1";
    if (session?.clientModelProfile) env.VAULT_MODEL_PROFILE = session.clientModelProfile;
    // Sin esto el hijo hereda la codificación de consola de Windows (cp1252) y
    // cualquier carácter que no exista ahí —`→` de la matriz de trazabilidad,
    // `≥` de la señal de AP-17— mata la tool con UnicodeEncodeError; los acentos,
    // que sí existen en cp1252, salen como bytes cp1252 dentro de un JSON que
    // este runner decodifica como UTF-8: mojibake silencioso con exit 0.
    env.PYTHONIOENCODING = "utf-8";
    env.PYTHONUTF8 = "1";
    // El CWD del hijo es `scripts/` (para que los imports entre tools resuelvan),
    // así que una ruta relativa del usuario —`--file src/foo.ts`— resolvería a
    // `scripts/src/foo.ts`. Se le pasa el CWD real desde el que arrancó el
    // servidor para que Python tenga contra qué anclarla (AP-36: nunca el CWD
    // implícito del proceso).
    env.VAULT_CLIENT_CWD = process.cwd();

    const isModulePath = scriptPath.startsWith("__module__:") || scriptPath.includes("/vault/gobernanza/") || scriptPath.includes("\\vault\\gobernanza\\");
    let spawnArgs;
    let spawnCwd;
    if (isModulePath) {
      const moduleName = scriptPath.startsWith("__module__:")
        ? scriptPath.slice("__module__:".length)
        : scriptPath.replace(/[/\\]/g, ".").replace(/^vault\./, "").replace(/\.py$/, "");
      spawnArgs = ["-m", moduleName, ...cliArgs];
      spawnCwd = REPO_ROOT;
    } else {
      spawnArgs = [scriptPath, ...cliArgs];
      spawnCwd = SCRIPTS_DIR;
    }
    const enFrio = () => spawn(python, spawnArgs, {
      cwd: spawnCwd,
      timeout: toolTimeoutMs(),
      // T-P2-5: sin `ignore` el hijo heredaba un stdin abierto que nadie
      // cierra, y una tool que lo lee (`vault_ingest` sin `--source`) se colgaba
      // hasta el timeout. El runner nunca escribe en él.
      stdio: ["ignore", "pipe", "pipe"],
      env,
    });

    const atender = (proc, precalentado) => {
      let stdout = "";
      let stderr = "";

      // El hijo emite UTF-8; sin fijar la codificación, un chunk puede partir un
      // carácter multibyte por la mitad y `toString()` lo sustituye por U+FFFD.
      proc.stdout.setEncoding("utf8");
      proc.stderr.setEncoding("utf8");
      // T-P3-6: la salida de un hijo tiene tope. Sin él, una tool desbocada
      // llenaba la memoria del servidor (y el contexto del agente). Un envelope
      // truncado no es JSON, así que no se trunca: se corta el hijo y se dice.
      let excedida = false;
      const acumular = (actual, d) => {
        if (excedida) return actual;
        if (actual.length + d.length > TOPE_SALIDA_TOOL_CHARS) {
          excedida = true;
          proc.kill();
          return actual;
        }
        return actual + d;
      };
      proc.stdout.on("data", (d) => { stdout = acumular(stdout, d); });
      proc.stderr.on("data", (d) => { stderr = acumular(stderr, d); });

      let temporizador = null;
      if (precalentado) {
        // El `timeout` de `spawn` cuenta desde que nació la reserva, no desde la
        // llamada: aquí el límite se arma al entregarle la petición.
        temporizador = setTimeout(() => proc.kill(), toolTimeoutMs());
      }

      proc.on("close", (code, signal) => {
        if (temporizador !== null) clearTimeout(temporizador);
        if (precalentado && code === CODIGO_CADUCADO && !stdout.trim() && stderr.includes(MARCA_CADUCADO)) {
          // Lo precargado ya no vale para esta llamada y no se ejecutó nada: en frío.
          atender(enFrio(), false);
          return;
        }
        if (excedida) {
          const tool = basename(String(scriptPath).replace(/^__module__:/, "")).replace(/\.py$/, "");
          resolve({
            ok: false,
            tool,
            structured: false,
            error_code: "TOOL_SALIDA_EXCESIVA",
            error: `La tool ${tool} superó el tope de salida del transporte MCP (${TOPE_SALIDA_TOOL_CHARS} caracteres) y se detuvo.`,
            args: { max_output_chars: TOPE_SALIDA_TOOL_CHARS, escrituras: "desconocidas" },
            nextActions: [
              "Acota la consulta (--limit, --folder, --max-tokens) y reintenta.",
              "Para volcados grandes, ejecuta la tool por CLI (`python -m vault <tool>`).",
            ],
          });
          return;
        }
        if (signal !== null) {
          // T-P1-2: un envelope que el agente pueda leer, no un Error genérico.
          resolve(envelopeDeHijoMatado(scriptPath, signal, toolTimeoutMs()));
          return;
        }
        const raw = stdout.trim();
        let envelope = null;
        if (raw) {
          envelope = extraerEnvelope(raw);
        }

        // Un exit != 0 NO implica que no haya diagnóstico: las puertas `--strict`
        // devuelven 1 con un envelope completo y `ok: true` por diseño. Descartarlo
        // dejaba al agente con "exited with code 1" justo cuando más falta le hacía
        // el informe. Solo se rechaza cuando no hay nada estructurado que devolver.
        if (envelope !== null && typeof envelope === "object") {
          // El traceback lleva rutas absolutas del intérprete y del usuario; solo
          // viaja si quien depura lo pide, aunque el hijo lo haya adjuntado.
          if (process.env.VAULT_DEBUG !== "1") delete envelope.traceback;
          if (code !== 0) {
            envelope.exit_code = code;
            // `ok: true` con exit != 0 es el diseño de las puertas --strict, pero
            // un cliente que solo mira `ok` leía «pasó». `passed` lo dice sin
            // tocar el campo estable.
            if (envelope.ok === true) envelope.passed = false;
            if (stderr.trim()) envelope.stderr = stderr.trim();
          }
          resolve(envelope);
          return;
        }
        if (code !== 0) {
          reject(new Error(`Python tool exited with code ${code}: ${stderr || raw}`));
          return;
        }
        // Lo que sigue, y su lectura (hallazgo 4.3 del paper de la re-auditoría):
        // **éxito de transporte no es éxito de operación.** El transporte está
        // bien si la tool terminó con exit 0; la operación solo queda acreditada
        // si la tool entregó su envelope. Antes, salida vacía o no-JSON devolvía
        // `ok: true` con un aviso: el agente leía «funcionó» sin que nadie
        // hubiera acreditado nada. Ahora:
        //  - se pidió JSON y no vino → incumplimiento de contrato → error;
        //  - la tool no dijo nada → no hay operación → error;
        //  - la tool contestó en prosa (tools sin `json_flag`) → el transporte
        //    está bien y se declara que no hay envelope que acredite el trabajo.
        if (!raw) {
          resolve({
            ok: false,
            tool: scriptPath,
            structured: false,
            error_code: "TOOL_SALIDA_VACIA",
            message: `La tool '${scriptPath}' terminó sin escribir nada: no hay envelope que acredite la operación.`,
            exit_code: code,
          });
          return;
        }
        if (modoJson) {
          resolve({
            ok: false,
            tool: scriptPath,
            structured: false,
            error_code: "TOOL_SIN_ENVELOPE",
            message: `La tool '${scriptPath}' debía responder con envelope JSON y respondió en otro formato: la operación no queda acreditada.`,
            exit_code: code,
            raw_output: raw.slice(0, 2000),
            stderr: stderr.trim(),
          });
          return;
        }
        resolve({
          ok: true,
          tool: scriptPath,
          structured: false,
          warning: "non_json_output",
          raw_output: raw,
          stderr: stderr.trim(),
        });
      });

      proc.on("error", (err) => {
        reject(new Error(`Failed to spawn Python: ${err.message}`));
      });
    };

    // ESC-8: si hay un intérprete precalentado, la llamada va a él; si no, o si
    // él dice que lo precargado caducó, en frío. Las tools de módulo, siempre en frío.
    const reservado = isModulePath ? null : tomarReserva(python);
    if (reservado !== null) {
      reservado.stdin.end(`${JSON.stringify({ script: scriptPath, argv: cliArgs, env })}\n`);
      atender(reservado, true);
    } else {
      atender(enFrio(), false);
    }
    prepararReserva(python, env);
  });
}

/**
 * ESC-8: un único intérprete precalentado de reserva, de un solo uso (ver
 * `mcp/python/precalentado.py`). Nace con el entorno de la última llamada, que
 * es el que casi siempre trae la siguiente; si no coincide, él mismo lo detecta.
 */
const PRECALENTADO_PY = join(REPO_ROOT, "mcp", "python", "precalentado.py");
const CODIGO_CADUCADO = 75;
const MARCA_CADUCADO = "VAULT_PRECALENTADO_CADUCADO";
let reserva = null;

function precalentadoActivo() {
  const v = (process.env.VAULT_MCP_PRECALENTADO ?? "").trim().toLowerCase();
  if (v === "") return envDefault("VAULT_MCP_PRECALENTADO") === true;
  return !["0", "false", "no", "off"].includes(v);
}

function prepararReserva(python, env) {
  if (reserva !== null || !precalentadoActivo() || !existsSync(PRECALENTADO_PY)) return;
  const proc = spawn(python, [PRECALENTADO_PY], { cwd: SCRIPTS_DIR, stdio: ["pipe", "pipe", "pipe"], env });
  const r = { proc, python, viva: true };
  // Si muere esperando, o no llega a nacer, la siguiente llamada va en frío.
  proc.on("error", () => { r.viva = false; });
  proc.on("exit", () => { r.viva = false; });
  proc.stdin.on("error", () => { r.viva = false; });
  reserva = r;
}

function tomarReserva(python) {
  const r = reserva;
  reserva = null;
  if (r === null) return null;
  if (r.viva && r.python === python && r.proc.exitCode === null && r.proc.signalCode === null) return r.proc;
  try { r.proc.kill(); } catch { /* AP-51: ya estaba muerta; la llamada va en frío */ }
  return null;
}

// Dispose: la reserva no sobrevive al servidor (sin stdin, además, se cierra sola).
process.on("exit", () => {
  if (reserva !== null) {
    try { reserva.proc.kill(); } catch { /* AP-51: el proceso ya no existe */ }
  }
});

// Resources defined in SECCION 10 below

// ============================================================================
// SECCIÓN 4: JSON-RPC Dispatch Router
// ============================================================================

const ROUTES = {
  "initialize":       { handler: handleInitialize, initRequired: false },
  "notifications/initialized": { handler: handleInitialized, initRequired: false },
  "tools/list":       { handler: handleToolsList,   initRequired: true },
  "tools/call":       { handler: handleToolsCall,   initRequired: true },
  "resources/list":   { handler: handleResourcesList, initRequired: true },
  "resources/read":   { handler: handleResourcesRead, initRequired: true },
};

async function dispatch(method, params, session) {
  if (method === "notifications/initialized") {
    return handleInitialized(session);
  }

  const route = ROUTES[method];
  if (!route) {
    throw { code: -32601, message: `Method not found: ${method}` };
  }

  if (route.initRequired && session && !session.initialized) {
    throw { code: -32002, message: "Not initialized. Send 'initialize' first." };
  }
  if (route.initRequired && !session && !initialized) {
    throw { code: -32002, message: "Not initialized. Send 'initialize' first." };
  }

  return await route.handler(params, session);
}

async function processMessage(msg, session) {
  // El error lleva el id de la petición (JSON-RPC 2.0); null solo si no se
  // pudo leer. Con null en todo error de despacho, el cliente que esperaba su
  // id se quedaba colgado.
  let peticionId = null;
  try {
    const rpc = JSON.parse(msg.trim());
    if (rpc && rpc.id !== undefined) peticionId = rpc.id;
    if (!rpc.jsonrpc || rpc.jsonrpc !== "2.0") {
      throw { code: -32600, message: "Invalid Request: jsonrpc must be '2.0'" };
    }

    const { id, method, params } = rpc;

    if (!method) {
      throw { code: -32600, message: "Invalid Request: missing method" };
    }

    const result = await dispatch(method, params || {}, session);

    if (id !== undefined && id !== null) {
      return jsonrpcResult(id, result);
    }
    return null;
  } catch (e) {
    if (e.code && e.message) {
      return jsonrpcError(peticionId, e.code, e.message, e.data);
    }
    log("error", "Unhandled dispatch error", e.message);
    return jsonrpcError(peticionId, -32603, "Internal error", e.message);
  }
}

// ============================================================================
// SECCIÓN 5: Transport — stdio
// ============================================================================

let pendingOps = 0;

function startStdio() {
  log("info", `Starting MCP server in stdio mode (${VERSION})`);
  log("info", `Vault root: ${detectVaultRoot()}`);

  const rl = createInterface({
    input: process.stdin,
    output: process.stdout,
    terminal: false,
  });

  rl.on("line", async (line) => {
    if (!line.trim()) return;
    log("debug", "RX", line.substring(0, 200));

    pendingOps++;
    try {
      const response = await processMessage(line, null);
      if (response !== null) {
        const out = JSON.stringify(response);
        log("debug", "TX", out.substring(0, 200));
        process.stdout.write(out + "\n");
      }
    } catch (e) {
      log("error", "Unhandled error in message loop", e.message);
    } finally {
      pendingOps--;
    }
  });

  rl.on("close", () => {
    log("info", "stdin closed, waiting for pending operations...");
    // Espera acotada: ninguna tool vive más que toolTimeoutMs() (el spawn la
    // mata antes), así que pasado ese plazo lo pendiente es una fuga del
    // contador, no trabajo real. Se sale con 1 y se dice cuántas quedaron.
    const cerradoEn = Date.now();
    const plazo = toolTimeoutMs();
    const check = setInterval(() => {
      if (pendingOps <= 0) {
        clearInterval(check);
        log("info", "All operations complete, exiting.");
        process.exit(0);
      } else if (Date.now() - cerradoEn > plazo) {
        clearInterval(check);
        log("warn", `shutdown deadline (${plazo} ms) reached with ${pendingOps} pending operation(s); exiting.`);
        process.exit(1);
      }
    }, 100);
  });

  process.on("SIGINT", () => { process.exit(0); });
  process.on("SIGTERM", () => { process.exit(0); });
}

// ============================================================================
// SECCIÓN 6: Transport — SSE/HTTP (modo multi-tenant)
// ============================================================================

// SP-04 — el transporte HTTP no lo abre cualquiera que comparta la máquina.
//
// Escuchar en 127.0.0.1 no basta: el navegador del usuario también vive ahí.
// Con `Access-Control-Allow-Origin: *` y sin credencial, cualquier página podía
// abrir `/sse`, leer el `sessionId` y llamar a `vault_delete` por `/message`.
// Tres barreras, cada una contra un camino distinto:
//   · token  — quien no lo tiene no abre sesión ni la usa;
//   · Origin — un navegador la envía y un cliente MCP no la necesita: su
//              presencia es la señal;
//   · Host   — contra DNS rebinding, donde el navegador cree hablar con
//              `evil.example` y en realidad llega aquí.
// El token sale de `VAULT_MCP_TOKEN` o se genera al arrancar y se imprime una
// vez por stderr: el default es cerrado, no abierto.
//
// A-13 — cada token abre un perfil. `VAULT_MCP_TOKENS=lector:<t>,operador:<t>`
// declara varios; `VAULT_MCP_TOKEN` y el generado son el perfil mayor. Un
// perfil que la pasarela no conoce no arranca: caer al mayor sería dar más de
// lo que se pidió.
const digest = (texto) => createHash("sha256").update(texto).digest();
const perfilMayor = () => PERFILES_DE_TOKEN[PERFILES_DE_TOKEN.length - 1];

function resolverTokenHttp() {
  const permisosPorToken = [];
  const lista = process.env.VAULT_MCP_TOKENS || envDefault("VAULT_MCP_TOKENS");
  for (const par of (lista || "").split(",").map(p => p.trim()).filter(Boolean)) {
    const corte = par.indexOf(":");
    const perfil = corte > 0 ? par.slice(0, corte).trim() : "";
    const token = corte > 0 ? par.slice(corte + 1).trim() : "";
    if (!token || !PERFILES_DE_TOKEN.includes(perfil)) {
      throw new Error(
        `VAULT_MCP_TOKENS: '${perfil || par.slice(0, 12)}' no es '<perfil>:<token>' con un perfil ` +
        `de tools-catalog.json (perfiles_de_token: ${PERFILES_DE_TOKEN.join(", ") || "ninguno"}).`,
      );
    }
    permisosPorToken.push({ digest: digest(token), perfil });
  }
  const declarado = process.env.VAULT_MCP_TOKEN || envDefault("VAULT_MCP_TOKEN");
  if (declarado) permisosPorToken.push({ digest: digest(declarado), perfil: perfilMayor() });
  if (permisosPorToken.length) return { permisosPorToken, token: null, generado: false };
  const token = randomBytes(32).toString("hex");
  return { permisosPorToken: [{ digest: digest(token), perfil: perfilMayor() }], token, generado: true };
}

// La identidad de la credencial, no solo su perfil: el perfil dice QUÉ puede
// hacer el token, la credencial dice QUIÉN es. Una sesión tiene que quedar
// ligada a la credencial que la abrió —hallazgo 3.3 del paper de la
// re-auditoría del vault—: con solo el perfil, dos tokens del mismo perfil
// (`operador:a` y `operador:b`) se interchangeably, y el que tuviera el
// id de una sesión ajena podría escribir por ella.
function credencialDeToken(cabecera, permisosPorToken) {
  const m = /^Bearer\s+(.+)$/i.exec(cabecera || "");
  if (!m) return null;
  const d = digest(m[1].trim());
  let encontrada = null;
  // H-13: recorrer TODAS las entradas sin cortar en la primera coincidencia
  // para mantener tiempo constante frente a la posición del token en la lista.
  for (const entrada of permisosPorToken) {
    if (timingSafeEqual(d, entrada.digest)) {
      encontrada = { perfil: entrada.perfil, digest: d };
    }
  }
  return encontrada;
}

// Dos credenciales son la misma si sus digests coinciden. Los digests son de
// longitud fija, así que `timingSafeEqual` puede compararlos directamente;
// `null` (stdio, sin credencial) es la misma credencial que `null`.
function mismaCredencial(a, b) {
  if (a === null || a === undefined) return b === null || b === undefined;
  if (b === null || b === undefined) return false;
  return timingSafeEqual(a, b);
}

// El perfil del token de la cabecera, o null. Se comparan digests de longitud
// fija —`timingSafeEqual` exige longitudes iguales, y comparar longitudes
// primero filtraría la del token— contra todas las entradas, sin cortar en la
// primera que coincide.
function perfilDeToken(cabecera, permisosPorToken) {
  const c = credencialDeToken(cabecera, permisosPorToken);
  return c ? c.perfil : null;
}

// Lo que el token de la sesión (HTTP/SSE) o `VAULT_MCP_ROL` (stdio) deja ver y
// ejecutar. Sin ambos no hay recorte en stdio: el proceso lo lanzó el cliente.
// Una tool sin `perfil_minimo` conocido exige el mayor.
function permitidaPorToken(tool, session) {
  const perfil = session?.perfilToken || ROL_STDIO;
  if (!perfil) return true;
  const necesario = PERFILES_DE_TOKEN.indexOf(tool.perfil_minimo);
  return necesario !== -1 && necesario <= PERFILES_DE_TOKEN.indexOf(perfil);
}

function hostPermitido(host, port, bindHost) {
  return host === `${bindHost}:${port}` || (bindHost === "127.0.0.1" && host === `localhost:${port}`);
}

// Bound memory and connection usage independently of HTTP Content-Length.
const MAX_MESSAGE_BYTES = 1024 * 1024;
const MAX_SSE_SESSIONS = 64;
const MESSAGE_TIMEOUT_MS = 30000;

// H-03: enforcement real de `<targetRoot>/00_System/access-policy.json` en
// conexiones cruzadas `GET /sse?vault=<otro>`. Cuando el baúl destino declara
// política soberana, se evalúa fail-closed por `(callerVault, role, expires_at)`
// y toda sesión cruzada autorizada queda estrictamente `read_only` (AP-36).
const _ORDEN_SENSIBILIDAD_CRUZADA = {
  public: 0,
  internal: 1,
  confidential: 2,
  restricted: 3,
};
// Paridad con `acceso_baules.SECCIONES_SENSIBLES_POR_DEFECTO` (incluye 00_System:
// `access-policy.json`, tokens y configuración no se exponen sin grant explícito).
const _SECCIONES_SENSIBLES_POR_DEFECTO = new Set(["00_System", "17_Preferences", "20_Quarantine"]);
const _SECCIONES_SENSIBLES_POR_DEFECTO_MIN = new Set([..._SECCIONES_SENSIBLES_POR_DEFECTO].map(s => s.toLowerCase()));

// Sesiones cruzadas (`GET /sse?vault=<otro>`): solo tools **por nota**, cuya
// nota destino se resuelve aquí a un fichero real dentro del baúl y se evalúa
// contra el grant completo (sección, `cia_sensitivity`, `allowed_tags`). Las
// tools agregadas (búsqueda, context pack, listados, grafo, timeline...) no
// pueden filtrarse nota a nota desde el transporte y se niegan (fail-closed).
const _TOOLS_CRUZADAS_POR_NOTA = new Set(["vault_read", "vault_diff", "vault_validate"]);
const _ARGS_ALCANCE_AGREGADO = ["folder", "with", "section", "scan-path", "scan_path", "file", "sources", "query"];

function _tagsDeFrontmatter(contenido, fm) {
  const tags = fm.tags;
  if (Array.isArray(tags)) return tags.map(t => String(t).trim()).filter(Boolean);
  if (typeof tags === "string" && tags.trim()) {
    return tags.split(/[,\s]+/).map(t => t.replace(/['"]/g, "").trim()).filter(Boolean);
  }
  // Lista YAML en bloque (`tags:\n  - a\n  - b`).
  const m = contenido.match(/^---\s*\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return [];
  const bloque = m[1].match(/^tags:\s*\r?\n((?:[ \t]*-[^\n]*\r?\n?)+)/m);
  if (!bloque) return [];
  return bloque[1].split(/\r?\n/)
    .map(l => l.replace(/^[ \t]*-\s*/, "").replace(/['"]/g, "").trim())
    .filter(Boolean);
}

function _resolverNotaCruzada(vaultRoot, rutaRel) {
  let raizReal;
  try { raizReal = realpathSync(vaultRoot); } catch { return { ok: false, reason: "vault_root_unreadable" }; }
  const abs = resolve(raizReal, rutaRel);
  // Sin resolución por nombre/alias en cruce: la ruta tiene que existir tal cual.
  if (!existsSync(abs)) return { ok: false, reason: "cross_vault_requires_existing_note_path" };
  let real;
  try { real = realpathSync(abs); } catch { return { ok: false, reason: "path_unresolvable" }; }
  const rel = relative(raizReal, real);
  if (!rel || rel === ".." || rel.startsWith(".." + sep) || isAbsolute(rel)) {
    return { ok: false, reason: "path_escape_denied" };
  }
  let contenido;
  try { contenido = readFileSync(real, "utf8"); } catch { return { ok: false, reason: "note_unreadable" }; }
  // `parseFrontmatter` no tolera CRLF (`.` no casa `\r`): sin esto una nota de
  // Windows se leería sin `cia_sensitivity` (y se negaría como `restricted`).
  contenido = contenido.replace(/^﻿/, "").replace(/\r\n?/g, "\n");
  const fm = parseFrontmatter(contenido) || {};
  const sens = typeof fm.cia_sensitivity === "string" ? fm.cia_sensitivity.replace(/['"]/g, "").trim() : "";
  return {
    ok: true,
    rutaReal: rel.split(sep).join("/"),
    // Sin `cia_sensitivity` declarada -> `restricted` (paridad con acceso_baules).
    sensibilidad: sens || "restricted",
    tags: _tagsDeFrontmatter(contenido, fm),
  };
}

function _comprobarLlamadaCruzada(name, args, session) {
  const negar = (reason, ruta) => ({
    code: "PERMISSION_DENIED",
    message: ruta
      ? `Acceso cruzado denegado a '${ruta}' por access-policy.json (${reason}).`
      : `Tool '${name}' denegada en sesión cruzada sobre '${session?.vaultName}' (${reason}).`,
  });
  const grant = session?.crossVaultGrant;
  if (!grant) return negar("no_grant_fail_closed");
  if (!_TOOLS_CRUZADAS_POR_NOTA.has(name)) return negar("aggregate_tool_not_supported_cross_vault");
  for (const k of _ARGS_ALCANCE_AGREGADO) {
    if (args[k] !== undefined && args[k] !== null && args[k] !== "") {
      return negar(`aggregate_scope_not_supported_cross_vault:${k}`);
    }
  }
  if (!args.path) return negar("explicit_note_path_required");
  const solicitada = String(args.path);
  const norm = _normalizarRutaCruzada(solicitada);
  if (!norm.ok) return negar(norm.reason, solicitada);
  const previa = _grantPermiteRecurso(grant, { rutaNota: norm.ruta });
  if (!previa.ok) return negar(previa.reason, solicitada);
  const nota = _resolverNotaCruzada(session.vaultRoot, norm.ruta);
  if (!nota.ok) return negar(nota.reason, solicitada);
  const rec = _grantPermiteRecurso(grant, {
    rutaNota: nota.rutaReal,
    sensibilidadNota: nota.sensibilidad,
    tagsNota: nota.tags,
  });
  if (!rec.ok) return negar(rec.reason, solicitada);
  // La tool lee exactamente el fichero evaluado (sin symlink ni alias).
  args.path = nota.rutaReal;
  return null;
}

// Normaliza una ruta pedida en sesión cruzada: `./`, `a/../b`, `\` y mayúsculas
// no pueden cambiar la sección evaluada; rutas absolutas o que escapan de la
// raíz se niegan (fail-closed). Paridad: `acceso_baules._normalizar_ruta_cruzada`.
function _normalizarRutaCruzada(raw) {
  const texto = String(raw ?? "").replace(/\\/g, "/").trim();
  if (!texto || texto.includes("\0")) return { ok: false, reason: "path_escape_denied" };
  if (texto.startsWith("/") || /^[A-Za-z]:/.test(texto) || /^[a-z][a-z0-9+.-]*:\/\//i.test(texto)) {
    return { ok: false, reason: "path_escape_denied" };
  }
  const norm = posixPath.normalize(texto).replace(/\/+$/, "");
  if (!norm || norm === "." || norm === ".." || norm.startsWith("../")) {
    return { ok: false, reason: "path_escape_denied" };
  }
  return { ok: true, ruta: norm.replace(/^(\.\/)+/, "") };
}

function _seccionDeRuta(ruta) {
  return String(ruta).split("/")[0].toLowerCase();
}

function _grantPermiteRecurso(grant, options = {}) {
  const maxSens = String(grant.max_sensitivity || "internal").trim().toLowerCase();
  const maxRank = Object.prototype.hasOwnProperty.call(_ORDEN_SENSIBILIDAD_CRUZADA, maxSens)
    ? _ORDEN_SENSIBILIDAD_CRUZADA[maxSens]
    : _ORDEN_SENSIBILIDAD_CRUZADA.internal;

  if (options.sensibilidadNota !== undefined && options.sensibilidadNota !== null) {
    let sensEf = String(options.sensibilidadNota).trim().toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(_ORDEN_SENSIBILIDAD_CRUZADA, sensEf)) {
      sensEf = "restricted";
    }
    if (_ORDEN_SENSIBILIDAD_CRUZADA[sensEf] > maxRank) {
      return { ok: false, reason: `sensitivity_exceeds_max:${sensEf}>${maxSens}` };
    }
  }

  let rutaNota = "";
  if (options.rutaNota) {
    const norm = _normalizarRutaCruzada(options.rutaNota);
    if (!norm.ok) return { ok: false, reason: norm.reason };
    rutaNota = norm.ruta;
  }
  if (rutaNota) {
    // Comparación sin distinguir mayúsculas: en NTFS/APFS `03_decisions` es la
    // misma carpeta que `03_Decisions` y no puede esquivar `denied_sections`.
    const seccion = _seccionDeRuta(rutaNota);
    const bajar = l => (Array.isArray(l) ? l : []).map(x => String(x).trim().toLowerCase()).filter(Boolean);
    const allowedSec = bajar(grant.allowed_sections);
    const deniedSec = new Set(bajar(grant.denied_sections));
    if (deniedSec.has(seccion)) {
      return { ok: false, reason: `section_denied:${seccion}` };
    }
    if (allowedSec.length > 0) {
      if (!allowedSec.includes(seccion)) {
        return { ok: false, reason: `section_not_allowed:${seccion}` };
      }
    } else if (_SECCIONES_SENSIBLES_POR_DEFECTO_MIN.has(seccion)) {
      return { ok: false, reason: `sensitive_section_blocked_by_default:${seccion}` };
    }
  }

  const allowedTags = new Set(
    (Array.isArray(grant.allowed_tags) ? grant.allowed_tags : [])
      .map(t => String(t).trim().toLowerCase())
      .filter(Boolean)
  );
  if (allowedTags.size > 0 && Array.isArray(options.tagsNota) && (rutaNota || options.tagsNota.length > 0 || options.sensibilidadNota !== undefined)) {
    const notaTags = options.tagsNota.map(t => String(t).trim().toLowerCase()).filter(Boolean);
    if (!notaTags.some(t => allowedTags.has(t))) {
      return { ok: false, reason: "tag_not_allowed" };
    }
  }

  return { ok: true, reason: "authorized" };
}

function evaluateCrossVaultAccessPolicy(targetRoot, callerVault, role, options = {}) {
  const destinoRes = resolve(targetRoot);
  if (options && options.callerRoot) {
    if (resolve(options.callerRoot) === destinoRes) {
      return { enforced: false, allowed: true, mode: "read_only", reason: "self_vault" };
    }
  }
  const policyPath = join(destinoRes, "00_System", "access-policy.json");
  // T-1 (H-03 / AP-48): paridad estricta fail-closed con Python (`evaluar_acceso_cruzado`).
  // Sin 00_System/access-policy.json se deniega con `no_policy_fail_closed` (403).
  if (!existsSync(policyPath)) {
    return { enforced: true, allowed: false, mode: "deny", reason: "no_policy_fail_closed" };
  }
  let policy;
  try {
    policy = JSON.parse(readFileSync(policyPath, "utf-8"));
  } catch (e) {
    return { enforced: true, allowed: false, mode: "deny", reason: "invalid_policy_fail_closed" };
  }
  if (!policy || typeof policy !== "object" || policy.default !== "deny" || !Array.isArray(policy.grants)) {
    return { enforced: true, allowed: false, mode: "deny", reason: "invalid_policy_fail_closed" };
  }
  const now = Date.now();
  const callerProject = options && options.project ? String(options.project).trim() : "";
  const tieneFiltroRecurso = Boolean(
    options && (
      options.rutaNota
      || (options.sensibilidadNota !== undefined && options.sensibilidadNota !== null)
      || (Array.isArray(options.tagsNota) && options.tagsNota.length > 0)
    )
  );
  let motivoCercano = "no_matching_grant";
  for (const g of policy.grants) {
    if (!g || typeof g !== "object") continue;
    const p = g.principal;
    if (!p || typeof p !== "object") continue;
    const grantVault = String(p.vault || "").trim();
    if (!grantVault || grantVault === "*" || grantVault !== callerVault) continue;
    const roles = Array.isArray(p.roles) ? p.roles : [];
    if (!roles.includes(role)) {
      motivoCercano = "role_not_granted";
      continue;
    }
    const proyectosPermitidos = Array.isArray(p.projects) ? p.projects : [];
    if (proyectosPermitidos.length > 0 && (!callerProject || !proyectosPermitidos.includes(callerProject))) {
      motivoCercano = "project_not_granted";
      continue;
    }
    if (g.mode && g.mode !== "read_only") continue;
    if (g.expires_at) {
      const expMs = Date.parse(String(g.expires_at));
      if (!Number.isFinite(expMs) || expMs < now) {
        motivoCercano = "grant_expired";
        continue;
      }
    }
    if (tieneFiltroRecurso) {
      const rec = _grantPermiteRecurso(g, options);
      if (!rec.ok) {
        motivoCercano = rec.reason;
        continue;
      }
    }
    return {
      enforced: true,
      allowed: true,
      mode: "read_only",
      reason: "grant_matched",
      grant: g,
      max_sensitivity: g.max_sensitivity || "internal",
    };
  }
  return { enforced: true, allowed: false, mode: "deny", reason: motivoCercano };
}

function startSSE(port, bindHost, tlsOptions = null) {
  const { permisosPorToken, token, generado } = resolverTokenHttp();
  if (generado) {
    process.stderr.write(`[MCP AUTH] token de esta ejecución: ${token}\n`);
    process.stderr.write(`[MCP AUTH] envíalo como 'Authorization: Bearer <token>' o fija VAULT_MCP_TOKEN\n`);
  }

  const handler = async (req, res) => {
    const rechazar = (codigo, motivo, extra = {}) => {
      res.writeHead(codigo, { "Content-Type": "application/json", ...extra });
      res.end(JSON.stringify({ ok: false, error: motivo }));
    };

    if (!hostPermitido(req.headers.host, port, bindHost)) {
      rechazar(403, "Host no permitido: use la dirección de escucha configurada.");
      return;
    }
    if (req.headers.origin !== undefined) {
      rechazar(403, "Las peticiones desde un navegador (cabecera Origin) no se aceptan.");
      return;
    }

    const perfilToken = perfilDeToken(req.headers.authorization, permisosPorToken);
    const credencial = credencialDeToken(req.headers.authorization, permisosPorToken);
    const credencialDigest = credencial ? credencial.digest : null;
    const autenticado = perfilToken !== null;

    if (req.method === "GET" && req.url.startsWith("/health")) {
      // Sin token solo se contesta a la comprobación de vida, y sin rutas: el
      // inventario de vaults es información del usuario, no del servidor.
      if (!autenticado) {
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ ok: true, server: "vault-mcp-server", version: VERSION }));
        return;
      }
      const url = new URL(req.url, `http://127.0.0.1:${port}`);
      const vaultName = url.searchParams.get("vault") || "all";
      if (vaultName === "all") {
        const vaults = {};
        for (const [name, info] of VAULT_REGISTRY) {
          vaults[name] = { version: info.version, notes: info.notes, notes_scope: info.notes_scope || ALCANCE_DEL_RECuento, ...(info.notes_incomplete ? { notes_incomplete: info.notes_incomplete } : {}), path: info.path, lastSeen: info.lastSeen };
        }
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({
          ok: true, server: "vault-mcp-server", version: VERSION,
          uptime: process.uptime(), vaults, tools_loaded: Object.keys(TOOLS_CATALOG).length,
          sessions: sessions.size, default_vault: detectVaultRoot(),
        }));
      } else {
        const info = VAULT_REGISTRY.get(vaultName);
        res.writeHead(info ? 200 : 404, { "Content-Type": "application/json" });
        res.end(JSON.stringify(info ? { ok: true, ...info } : { ok: false, error: `Vault '${vaultName}' not registered` }));
      }
      return;
    }

    if (!autenticado) {
      rechazar(401, "Falta el token: 'Authorization: Bearer <VAULT_MCP_TOKEN>'.",
               { "WWW-Authenticate": "Bearer" });
      return;
    }

    if (req.method === "GET" && req.url.startsWith("/sse")) {
      if (sessions.size >= MAX_SSE_SESSIONS) {
        rechazar(503, "Session limit reached; retry after a session disconnects.");
        return;
      }
      const url = new URL(req.url, `http://127.0.0.1:${port}`);
      const vaultParam = url.searchParams.get("vault") || "";
      let vaultRoot;
      let vaultName = "default";

      const instanceId = String(req.headers["x-mcp-instance"] || url.searchParams.get("instance") || "").trim();
      let crossVaultReadOnly = false;
      let crossVaultGrant = null;
      let esCruzada = false;
      if (vaultParam) {
        const vr = VAULT_REGISTRY.get(vaultParam);
        if (!vr) {
          res.writeHead(404, { "Content-Type": "application/json" });
          res.end(JSON.stringify({ ok: false, error: `Vault '${vaultParam}' not registered. Use /health to see available vaults.` }));
          return;
        }
        vaultRoot = vr.path;
        vaultName = vr.name;
        const defaultRoot = resolve(detectVaultRoot());
        if (resolve(vaultRoot) !== defaultRoot) {
          esCruzada = true;
          const callerVault = (process.env.VAULT_CALLER_ID || "").trim() || basename(defaultRoot);
          const perfilMinimo = perfilToken || PERFILES_DE_TOKEN[0] || "";
          const decision = evaluateCrossVaultAccessPolicy(vaultRoot, callerVault, perfilMinimo, {
            callerRoot: defaultRoot,
          });
          if (!decision.allowed) {
            rechazar(403, `Acceso denegado por 00_System/access-policy.json (${decision.reason}).`);
            return;
          }
          crossVaultReadOnly = true;
          crossVaultGrant = decision.grant || null;
        }
      } else {
        vaultRoot = detectVaultRoot();
        vaultName = vaultRoot.split(/[/\\]/).pop();
      }

      // T-1 (sesión individual por instancia): denegar múltiples sesiones simultáneas
      // de la misma instancia (`X-MCP-Instance`), de sesiones cruzadas con la misma
      // credencial/destino o cuando `VAULT_MCP_SINGLE_SESSION=1`.
      const resolvedTarget = resolve(vaultRoot);
      let instanceKey = null;
      if (instanceId) {
        instanceKey = `inst:${instanceId}`;
      } else if (esCruzada || process.env.VAULT_MCP_SINGLE_SESSION === "1") {
        instanceKey = `cred:${credencialDigest || "anon"}:${resolvedTarget}`;
      }
      if (instanceKey) {
        for (const activa of sessions.values()) {
          if (activa.instanceKey === instanceKey) {
            rechazar(409, "Esta instancia ya tiene una sesión SSE activa; se prohíben múltiples sesiones simultáneas.");
            return;
          }
        }
      }

      const sessionId = randomUUID();
      const version = VAULT_REGISTRY.get(vaultName)?.version || "unknown";
      sessions.set(sessionId, {
        vaultRoot,
        vaultName,
        vaultVersion: version,
        crossVaultReadOnly,
        crossVaultGrant,
        instanceKey,
        initialized: false,
        clientCapabilities: null,
        clientInfo: null,
        clientModelProfile: null,
        connectedAt: new Date().toISOString(),
        perfilToken,
        // La credencial que abrió la sesión, no solo su perfil (3.3).
        credencialDigest,
        res,
      });

      res.writeHead(200, {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        Connection: "keep-alive",
      });
      res.write(`data: ${JSON.stringify({ type: "connected", sessionId, server: SERVER_INFO, vault: vaultName, vaultRoot, version })}\n\n`);
      req.on("close", () => {
        sessions.delete(sessionId);
        log("info", `Session ${sessionId} disconnected (vault: ${vaultName})`);
      });
      return;
    }

    if (req.method === "POST" && req.url === "/message") {
      const sessionId = req.headers["x-mcp-session"] || "";
      const session = sessions.get(sessionId);
      if (!session) {
        res.writeHead(401, { "Content-Type": "application/json" });
        res.end(JSON.stringify(jsonrpcError(null, -32001, "No active session. Connect via GET /sse?vault=NAME first.")));
        return;
      }
      // La sesión la abrió una credencial; no se le habla con otra. Con solo
      // el perfil, dos tokens del mismo perfil eran intercambiables: quien
      // tuviera el id de una sesión ajena podía escribir por ella (3.3).
      if (session.perfilToken !== perfilToken || !mismaCredencial(session.credencialDigest, credencialDigest)) {
        rechazar(403, "Esta sesión se abrió con otra credencial: cada sesión se habla con la suya.");
        return;
      }

      const chunks = [];
      let size = 0;
      let rejected = false;
      req.setTimeout(MESSAGE_TIMEOUT_MS, () => {
        if (rejected) return;
        rejected = true;
        rechazar(408, "Message body timeout.", { Connection: "close" });
        req.resume();
      });
      req.on("data", (chunk) => {
        if (rejected) return;
        size += chunk.length;
        if (size > MAX_MESSAGE_BYTES) {
          rejected = true;
          chunks.length = 0;
          rechazar(413, "Message body too large.", { Connection: "close" });
          req.resume();
          return;
        }
        chunks.push(chunk);
      });
      req.on("end", async () => {
        req.setTimeout(0);
        if (rejected) return;
        try {
          const response = await processMessage(Buffer.concat(chunks).toString("utf8"), session);
          if (response !== null) {
            const out = JSON.stringify(response);
            res.writeHead(200, { "Content-Type": "application/json" });
            res.end(out);
            // Solo a la sesión que preguntó. Antes se reenviaba a toda sesión
            // abierta sobre el mismo vault: el resultado de una llamada no es
            // un evento del vault, es la respuesta a quien la hizo.
            try { session.res.write(`data: ${out}\n\n`); } catch (_) { /* AP-51: sesión cerrada; la respuesta ya salió por HTTP */ }
          } else {
            res.writeHead(202);
            res.end();
          }
        } catch (e) {
          res.writeHead(500, { "Content-Type": "application/json" });
          res.end(JSON.stringify(jsonrpcError(null, -32603, "Internal error", e.message)));
        }
      });
      return;
    }

    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("Not found. Available: /sse?vault=NAME, /message (Header: X-MCP-Session), /health, /health?vault=NAME");
  };
  const server = tlsOptions ? createHttpsServer(tlsOptions, handler) : createServer(handler);

  server.listen(port, bindHost, () => {
    log("info", `========================================`);
    log("info", `MCP Multi-Tenant SSE Server on ${tlsOptions ? "https" : "http"}://${bindHost}:${port}`);
    if (!tlsOptions && !bindHost.startsWith("127.")) log("warn", "HTTP no cifra el token ni el contenido; use un túnel cifrado en redes no confiables.");
    log("info", `Auth:    Authorization: Bearer <token> (VAULT_MCP_TOKEN)`);
    log("info", `Connect: GET /sse?vault=NAME -> get sessionId`);
    log("info", `Call:   POST /message (Header: X-MCP-Session: <id>)`);
    log("info", `Health: GET /health or /health?vault=NAME`);
    log("info", `Default vault: ${detectVaultRoot()}`);
    log("info", `Registered vaults: ${VAULT_REGISTRY.size}`);
    log("info", `Tools loaded: ${Object.keys(TOOLS_CATALOG).length}`);
    log("info", `========================================`);
  });
}

// ============================================================================
// SECCIÓN 7: Guard Chain (Validadores pre-escritura)
// ============================================================================

const SECRET_PATTERNS = [
  { id: "aws_access_key", pattern: /\bAKIA[0-9A-Z]{16}\b/, severity: "critical", desc: "AWS Access Key" },
  // Fase H (C6): paridad exacta con `vault/gobernanza/secret_scan.py` (AP-48):
  // exige clases mezcladas en exactamente 40 chars base64 y excluye SHA-1/SHA-256 hex y rayas `====`.
  { id: "aws_secret_key", pattern: /(?<![A-Za-z0-9/+=])(?![0-9a-f]{40})(?![0-9A-F]{40})(?=[A-Za-z0-9/+=]{40})(?=[A-Za-z0-9/+=]{0,39}[A-Z])(?=[A-Za-z0-9/+=]{0,39}[0-9])[A-Za-z0-9/+=]{40}(?![A-Za-z0-9/+=])/, severity: "high", desc: "AWS Secret Key (40 chars base64 mixed classes)" },
  { id: "github_token", pattern: /gh[pousr]_[A-Za-z0-9_]{36}/, severity: "critical", desc: "GitHub Token" },
  { id: "bearer_token", pattern: /bearer\s+[A-Za-z0-9\-._~+\/]{20,}={0,2}/i, severity: "critical", desc: "Bearer Token" },
  { id: "private_key", pattern: /-----BEGIN\s+(RSA|EC|DSA|OPENSSH)\s+PRIVATE\s+KEY-----/, severity: "critical", desc: "Private Key" },
  { id: "password_assign", pattern: /password\s*[:=]\s*["'][^"']{3,}["']/i, severity: "high", desc: "Password Assignment" },
  // Paridad exacta con `vault/gobernanza/secret_scan.py` (AP-48): 20+ chars con mayúscula y dígito.
  { id: "api_key_assign", pattern: /(api[_-]?key|apikey|secret|token)\s*[:=]\s*['"]?(?=[A-Za-z0-9_\-]{20,})(?=[A-Za-z0-9_\-]{0,19}[A-Z])(?=[A-Za-z0-9_\-]{0,19}[0-9])[A-Za-z0-9_\-]{20,}/i, severity: "high", desc: "API Key/Secret/Token Assignment (long, mixed classes)" },
  { id: "jwt_token", pattern: /\beyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+/, severity: "high", desc: "JWT Token" },
];

function guardSecretScan(text) {
  const findings = [];
  for (const p of SECRET_PATTERNS) {
    const m = text.match(p.pattern);
    if (m) {
      const matchText = m[0];
      const redacted = matchText.length > 8 ? matchText.slice(0, 4) + "..." + matchText.slice(-4) : "***";
      findings.push({ pattern_id: p.id, severity: p.severity, description: p.desc, match_redacted: redacted });
    }
  }
  const blocking = findings.filter(f => f.severity === "critical");
  return { ok: blocking.length === 0, findings, blocked_by: blocking };
}

function guardContentGate(content, folder) {
  if (folder && folder.startsWith("00_System/")) return { ok: true };

  const [_, body] = parseFrontmatterWithBody(content);
  const lines = body.split("\n");
  const realLines = lines.filter(l => {
    const t = l.trim();
    if (!t) return false;
    if (/^#+\s/.test(t) && lines.indexOf(l) === lines.findIndex(x => /^#+\s/.test(x.trim()))) return false;
    if (/^[-*]\s*$/.test(t)) return false;
    return true;
  });
  if (realLines.length < 3) {
    return { ok: false, reason: `Content too short: ${realLines.length} real lines (min 3)` };
  }
  const words = body.split(/\s+/).filter(w => w.length > 1).length;
  if (words < 10) {
    return { ok: false, reason: `Content too short: ${words} real words (min 10)` };
  }
  return { ok: true };
}

function guardBracketBalance(content) {
  const clean = stripCodeBlocks(content);
  const opens = (clean.match(/\[\[/g) || []).length;
  const closes = (clean.match(/\]\]/g) || []).length;
  const empty = (clean.match(RE_EMPTY_LINK) || []).length;
  if (empty > 0) {
    return { ok: false, reason: `Empty wiki-links found (AP-22): ${empty} empty [[]]` };
  }
  if (opens !== closes) {
    return { ok: false, reason: `Unbalanced brackets: ${opens} opens vs ${closes} closes (AP-24)` };
  }
  return { ok: true };
}

function guardEmptyLinks(content) {
  const clean = stripCodeBlocks(content);
  const empty = (clean.match(RE_EMPTY_LINK) || []).length;
  return { ok: empty === 0, count: empty, reason: empty > 0 ? `Empty wiki-links: ${empty}` : null };
}

function guardPathAnchored(content) {
  const matches = detectPathAnchored(content);
  return { ok: matches.length === 0, count: matches.length, examples: matches.slice(0, 3), reason: matches.length > 0 ? "Path-anchored links (AP-21)" : null };
}

function guardTableBrackets(content) {
  const lines = content.split("\n");
  const errors = [];
  let inTable = false;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (line.startsWith("|") && line.endsWith("|")) {
      inTable = true;
      if (/^\|[-:\s|]+\|$/.test(line)) continue;
      const cells = line.split("|").slice(1, -1);
      for (let j = 0; j < cells.length; j++) {
        const cell = cells[j].trim();
        const opens = (cell.match(/\[\[/g) || []).length;
        const closes = (cell.match(/\]\]/g) || []).length;
        if (opens !== closes) {
          errors.push({ row: i + 1, column: j + 1, cell_content: cell, opens, closes, type: opens > closes ? "unclosed_[[" : "stray_]]" });
        }
      }
    } else if (inTable && !line.startsWith("|")) {
      inTable = false;
    }
  }
  return { ok: errors.length === 0, errors, reason: errors.length > 0 ? `Table bracket imbalance in ${errors.length} cells` : null };
}

const MERMAID_HEADERS = [
  "flowchart TD", "flowchart LR", "flowchart RL", "flowchart TB", "flowchart BT",
  "graph TD", "graph LR", "graph RL", "graph TB", "graph BT",
  "sequenceDiagram", "classDiagram", "classDiagram-v2",
  "stateDiagram", "stateDiagram-v2", "erDiagram", "gantt", "pie"
];

function guardMermaidSyntax(content) {
  const re = /```mermaid\s*\n([\s\S]*?)```/g;
  const errors = [];
  let match;
  let idx = 0;

  while ((match = re.exec(content)) !== null) {
    const diagram = match[1].trim();
    const firstLine = diagram.split("\n")[0].trim();
    const headerMatch = MERMAID_HEADERS.some(h => firstLine.startsWith(h));

    if (!headerMatch) {
      errors.push({ index: idx, type: "unknown_type", header: firstLine.substring(0, 50) });
      idx++;
      continue;
    }

    const braceOpen = (diagram.match(/\{/g) || []).length;
    const braceClose = (diagram.match(/\}/g) || []).length;
    if (braceOpen !== braceClose) {
      errors.push({ index: idx, type: "mismatched_braces", opens: braceOpen, closes: braceClose, diff: braceOpen - braceClose });
    }

    const bracketOpen = (diagram.match(/\[/g) || []).length;
    const bracketClose = (diagram.match(/\]/g) || []).length;
    if (Math.abs(bracketOpen - bracketClose) % 2 !== 0) {
      errors.push({ index: idx, type: "mismatched_brackets", opens: bracketOpen, closes: bracketClose });
    }

    idx++;
  }

  return { ok: errors.length === 0, blocks_found: idx, errors, reason: errors.length > 0 ? `${errors.length} Mermaid syntax errors in ${idx} blocks` : null };
}

let _stemPathCache = null;
let _stemPathCacheRoot = null;

//: Instantáneas congeladas dentro del vault: no son destinos de un enlace.
//: Es `vault_io.SNAPSHOT_DIRS`, el criterio del write path en Python.
const SNAPSHOT_DIRS = new Set(["vault-backups", ".trash", ".history"]);

// Notas del vault (rutas relativas con `/`) sin bajar a las instantáneas.
// ESC-10 (auditoría del 2026-12-03): el `readdirSync` recursivo de antes las
// recorría y un `[[nota]]` que solo existía en un backup se daba por bueno.
function notasSinInstantaneas(vaultRoot, rel = "") {
  const notas = [];
  for (const e of readdirSync(rel ? join(vaultRoot, rel) : vaultRoot, { withFileTypes: true })) {
    if (SNAPSHOT_DIRS.has(e.name)) continue;
    const ruta = rel ? `${rel}/${e.name}` : e.name;
    if (e.isDirectory()) notas.push(...notasSinInstantaneas(vaultRoot, ruta));
    else if (e.name.endsWith(".md")) notas.push(ruta);
  }
  return notas;
}

// Sin `catch`: un `readdir` que falla se propaga y no se cachea. Antes un
// `catch (_) {}` guardaba un mapa parcial y el guard de notas referenciadas
// acusaba a la nota de enlazar a otra inexistente (AP-51).
function buildStemPathMap(vaultRoot) {
  if (_stemPathCache && _stemPathCacheRoot === vaultRoot) return _stemPathCache;
  const map = new Map();
  for (const relPath of notasSinInstantaneas(vaultRoot)) {
    const stem = normalizeStem(relPath.replace(/\.md$/, ""));
    const nameOnly = normalizeStem(relPath.split("/").pop().replace(/\.md$/, ""));
    if (stem) map.set(stem, relPath);
    if (nameOnly && nameOnly !== stem) map.set(nameOnly, relPath);
    // Fase H (C6, AP-44): indexar también `aliases:` del frontmatter como hace Obsidian y Python.
    try {
      // CRLF a LF: `.+\n?` no casa `\r\n` y, de un bloque `aliases:` escrito
      // en Windows, solo se indexaba el primer alias (2026-12-02).
      const raw = readFileSync(join(vaultRoot, relPath), "utf-8").replace(/\r\n?/g, "\n");
      if (raw.startsWith("---")) {
        const end = raw.indexOf("\n---", 3);
        if (end !== -1) {
          const fmBlock = raw.slice(3, end);
          const inlineMatch = /^aliases\s*:\s*\[([^\]]*)\]/m.exec(fmBlock);
          if (inlineMatch) {
            for (const part of inlineMatch[1].split(",")) {
              const alias = normalizeStem(part.trim().replace(/^["']|["']$/g, ""));
              if (alias && !map.has(alias)) map.set(alias, relPath);
            }
          } else {
            const blockMatch = /^aliases\s*:\s*\n((?:[ \t]+-[ \t]+.+\n?)+)/m.exec(fmBlock);
            if (blockMatch) {
              for (const line of blockMatch[1].split("\n")) {
                const item = line.replace(/^[ \t]+-[ \t]+/, "").trim().replace(/^["']|["']$/g, "");
                const alias = normalizeStem(item);
                if (alias && !map.has(alias)) map.set(alias, relPath);
              }
            }
          }
        }
      }
    } catch (err) {
      process.stderr.write(`[vault-mcp] alias-scan omitido (${relPath}): ${err?.message || err}\n`);
    }
  }
  _stemPathCache = map;
  _stemPathCacheRoot = vaultRoot;
  return map;
}

function invalidateStemPathCache() {
  _stemPathCache = null;
  _stemPathCacheRoot = null;
}

function guardReferencedNotes(content, vaultRoot) {
  const links = extractWikilinks(content);
  const errors = [];
  if (links.length === 0) return { ok: true, errors: [], total_links: 0, broken: 0, reason: null };

  let stemMap;
  try {
    stemMap = buildStemPathMap(vaultRoot);
  } catch (e) {
    const reason = String(e && e.code || e && e.message || e);
    return { ok: false, errors: [{ error: "vault_unreadable", reason }], total_links: links.length, broken: 0,
      reason: `no se pudo recorrer el vault para resolver los enlaces (${reason})` };
  }
  for (const link of links) {
    const stem = normalizeStem(link);
    const found = stemMap.get(stem);
    if (!found) {
      errors.push({ link, stem, error: "note_not_found" });
    } else {
      try {
        const targetContent = readFileSync(join(vaultRoot, found), "utf-8");
        const [, body] = parseFrontmatterWithBody(targetContent);
        const realLines = body.split("\n").filter(l => l.trim() && !/^[-*]\s*$/.test(l.trim())).length;
        const words = body.split(/\s+/).filter(w => w.length > 1).length;
        if (realLines < 3 || words < 10) {
          errors.push({ link, stem, target: found, error: "note_is_stub_or_empty", lines: realLines, words });
        }
      } catch (_) {
        errors.push({ link, stem, error: "note_cannot_read" });
      }
    }
  }
  return { ok: errors.length === 0, errors, total_links: links.length, broken: errors.length, reason: errors.length > 0 ? `${errors.length} broken references` : null };
}

async function runGuardChain(content, folder, vaultRoot) {
  const results = {};

  results.secretScan = guardSecretScan(content);
  if (!results.secretScan.ok) return { ok: false, failed_at: "secretScan", results };

  results.contentGate = guardContentGate(content, folder);
  if (!results.contentGate.ok) return { ok: false, failed_at: "contentGate", results };

  results.bracketBalance = guardBracketBalance(content);
  if (!results.bracketBalance.ok) return { ok: false, failed_at: "bracketBalance", results };

  results.emptyLinks = guardEmptyLinks(content);
  results.pathAnchored = guardPathAnchored(content);
  if (!results.pathAnchored.ok) return { ok: false, failed_at: "pathAnchored", results };

  results.tableBrackets = guardTableBrackets(content);
  if (!results.tableBrackets.ok) return { ok: false, failed_at: "tableBrackets", results };

  results.mermaidSyntax = guardMermaidSyntax(content);
  if (!results.mermaidSyntax.ok) return { ok: false, failed_at: "mermaidSyntax", results };

  results.referencedNotes = guardReferencedNotes(content, vaultRoot);
  if (!results.referencedNotes.ok) return { ok: false, failed_at: "referencedNotes", results };

  return { ok: true, failed_at: null, results };
}

function guardTagCompleteness(args, folder) {
  const isIndex = (folder || "").endsWith("/index") || (args.title || "").toLowerCase().trim() === "index";
  const isSystem = (folder || "").startsWith("00_System");
  if (isIndex || isSystem) return { ok: true, reason: "exempt (index or system note)" };
  // E-17: sin `content` es una actualización solo de frontmatter; `vault_write`
  // hereda cuerpo y tags de la nota existente y rechaza la nota nueva con
  // MISSING_REQUIRED_ARG. Exigir tags aquí negaba por MCP lo que la CLI admite.
  if (args.content === undefined || args.content === null) {
    return { ok: true, reason: "frontmatter-only update (tags heredados por vault_write)" };
  }

  const tags = args.tags;
  if (!tags || (typeof tags === "string" && !tags.trim()) || (Array.isArray(tags) && tags.length === 0)) {
    return {
      ok: false,
      reason: "AP-26: tags required for content notes. Provide --tags with at least one tag.",
      hint: "Use --tags ans <category> (e.g., --tags ans flow --tags verified)",
    };
  }

  return { ok: true };
}

// ============================================================================
// SECCIÓN 8: Traceability Engine
// ============================================================================

// AP-36 (v40.34): la traza vive en `<vault>/00_System/`, junto a la
// `.tool-trace.json` de Python. Hasta aquí se escribía junto al `.mjs`: en una
// instalación, el directorio del paquete, con la bitácora de todos los vaults
// de la máquina mezclada fuera de todos ellos, y `vault://traceability/mutations`
// devolviendo a un vault las llamadas de otro. Sin `00_System/` no se escribe:
// sembrarlo desde la traza sería el vault fantasma que O1 cerró en Python.
function tracePaths(vaultRoot) {
  const dir = join(vaultRoot || detectVaultRoot(), "00_System");
  return { dir, json: join(dir, ".mcp-trace-log.json") };
}

class TraceLog {
  static async record(tool, params, result, vaultRoot, agent = "mcp-server") {
    const entry = {
      id: randomUUID(),
      timestamp: new Date().toISOString(),
      tool,
      params: JSON.stringify(params).substring(0, 500),
      result_ok: result?.ok !== false,
      result_summary: typeof result === "string" ? result.substring(0, 200) : JSON.stringify(result).substring(0, 200),
      agent,
      session_id: this._sessionId,
    };
    const paths = tracePaths(vaultRoot);
    if (!existsSync(paths.dir)) return entry;
    await this._appendJson(entry, paths.json);
    return entry;
  }

  static _sessionId = `session-${Date.now()}`;
  static _queues = new Map();

  static _appendJson(entry, path) {
    // Fase H (C6): serializar read-modify-write por ruta + escritura atómica
    // para evitar carreras bajo AsyncRWCoordinator.
    const prev = TraceLog._queues.get(path) || Promise.resolve();
    const next = prev.then(async () => {
      try {
        let entries = [];
        try {
          entries = JSON.parse(await readFile(path, "utf-8"));
          if (!Array.isArray(entries)) throw new Error("la traza no es una lista");
        } catch (e) {
          if (e && e.code !== "ENOENT") {
            const aparte = `${path}.corrupt-${Date.now()}`;
            await rename(path, aparte);
            log("warn", "Trace JSON log ilegible: se conserva aparte y se empieza otra",
                { aparte: basename(aparte), error: String(e && e.message || e) });
          }
          entries = [];
        }
        entries.push(entry);
        if (entries.length > 1000) entries = entries.slice(-500);
        const tmp = `${path}.tmp-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`;
        await writeFile(tmp, JSON.stringify(entries, null, 2));
        await rename(tmp, path);
      } catch (e) { log("warn", "Failed to write trace JSON log", e.message); }
    });
    TraceLog._queues.set(path, next.catch(() => {}));
    return next;
  }

  // superseded_by: `.mcp-trace-log.json` + `vault://traceability/mutations`
  // (v40.34). La tabla `.mcp-trace-log.md` no se escribe dentro del vault:
  // medido, `vault_audit` la contaba como nota sin frontmatter y
  // `vault_quality_check` le daba integridad 0, así que cada llamada MCP
  // bajaba la salud del vault del usuario. Los mismos campos siguen en el JSON.
}

// ============================================================================
// SECCIÓN 9: Observability
// ============================================================================

//: **Qué cuenta el número de notas** que publica el registro. Sin esta frase,
//: un `notes: 194` no dice si son notas, ficheros markdown sueltos o
//: entradas de índice: cinco medidas distintas de lo mismo (medido el
//: 2026-11-08 en el vault `vault dev codex`: 194 por `/health`, 207 por la
//: auditoría, 242 en disco, 243 por `vault_list`, 188 indexadas). El alcance
//: va **publicado con la cifra**, no supuesto por quien la lee.
const ALCANCE_DEL_RECuento =
  "ficheros .md visibles: carpetas ocultas (.history, .trash), node_modules y " +
  "artefactos de build fuera; no distingue notas de indice ni de andamiaje";

async function runHealthCheck(vaultRoot) {
  const inspect = await jsNativeGraphInspect({}, vaultRoot);
  const s = inspect.summary;
  const mermaidPenalty = (s.mermaid_errors || 0) * 2;
  const score = Math.max(0, 100 - (s.broken_links * 0.5) - (s.syntax_errors * 3) - (s.orphans * 0.25) - mermaidPenalty);

  const nextActions = [];
  if (s.broken_links > 0) nextActions.push({ priority: "high", category: "broken_links", count: s.broken_links, command: "vault_graph_fix --auto-apply-partial 0.78 --apply" });
  if (s.syntax_errors > 0) nextActions.push({ priority: "high", category: "syntax_errors", count: s.syntax_errors, command: "vault_fix_brackets --apply" });
  if (s.mermaid_errors > 0) nextActions.push({ priority: "medium", category: "mermaid_errors", count: s.mermaid_errors, blocks: s.mermaid_blocks, hint: "Fix Mermaid syntax errors in diagram blocks" });
  if (s.orphans > 10) nextActions.push({ priority: "medium", category: "orphans", count: s.orphans, hint: "Review orphan notes" });

  return {
    ok: true,
    health_score: Math.round(score),
    summary: s,
    next_actions: nextActions,
    generated_at: new Date().toISOString(),
  };
}

// ============================================================================
// SECCIÓN 10: Resources (MCP resources URI)
// ============================================================================

async function handleResourcesList() {
  return {
    resources: [
      { uri: "vault://graph", name: "Vault Graph", mimeType: "application/json", description: "Current wiki-link graph (nodes, edges, broken links)" },
      { uri: "vault://graph/enriched", name: "Enriched Graph", mimeType: "application/json", description: "Graph with typed predicates (wiki-links + entity + code relations)" },
      { uri: "vault://health", name: "Vault Health", mimeType: "application/json", description: "Health check with score and next actions" },
      { uri: "vault://registry", name: "Vault Registry", mimeType: "application/json", description: "All registered vaults with versions and metadata" },
      { uri: "vault://traceability/mutations", name: "Mutation Trace Log", mimeType: "application/json", description: "Immutable audit trail of all tool executions" },
      { uri: "vault://catalog", name: "Tool Catalog", mimeType: "application/json", description: `All ${Object.keys(TOOLS_CATALOG).length} tools with input schemas` },
      { uri: "vault://state", name: "Vault State", mimeType: "application/json", description: "Current vault state (version, root, tools loaded)" },
    ],
  };
}

async function handleResourcesRead(params, session) {
  const uri = params?.uri || "";
  const sessionVaultRoot = session?.vaultRoot || resolveVaultRoot(session?.sessionId);
  try {
    switch (uri) {
      case "vault://graph": {
        const data = await jsNativeGraph({}, sessionVaultRoot);
        return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify(data, null, 2) }] };
      }
      case "vault://graph/enriched": {
        const vaultRoot = sessionVaultRoot;
        const enrichedPath = join(vaultRoot, "99_Index", "graph-enriched.json");
        let data;
        try {
          data = JSON.parse(await readFile(enrichedPath, "utf-8"));
        } catch (_) {
          return { contents: [{ uri, mimeType: "text/plain", text: JSON.stringify({
            ok: false,
            error_code: "GRAPH_ENRICHED_NOT_FOUND",
            error: "graph-enriched.json not found. Run vault_graph --typed or vault_graph_merge first.",
            hint: "python scripts/vault_graph.py --typed"
          }, null, 2) }] };
        }
        return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify(data, null, 2) }] };
      }
      case "vault://health": {
        const data = await runHealthCheck(sessionVaultRoot);
        return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify(data, null, 2) }] };
      }
      case "vault://registry": {
        const vaults = {};
        for (const [name, info] of VAULT_REGISTRY) {
          vaults[name] = { version: info.version, notes: info.notes, notes_scope: info.notes_scope || ALCANCE_DEL_RECuento, ...(info.notes_incomplete ? { notes_incomplete: info.notes_incomplete } : {}), path: info.path, lastSeen: info.lastSeen };
        }
        return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify({
          default_vault: detectVaultRoot(), registered: VAULT_REGISTRY.size,
          ...(VAULT_DISCOVERY_INCOMPLETE ? { discovery_incomplete: { ...VAULT_DISCOVERY_INCOMPLETE } } : {}),
          vaults
        }, null, 2) }] };
      }
      case "vault://traceability/mutations": {
        let entries = [];
        const vaultRoot = session?.vaultRoot || resolveVaultRoot(session?.sessionId);
        // AP-51: una traza ilegible no se publica como `count: 0`, que es lo
        // que dice un vault sin mutaciones. El error no lleva la ruta: lo lee
        // un cliente del servidor, no el dueño del disco.
        try {
          entries = JSON.parse(await readFile(tracePaths(vaultRoot).json, "utf-8"));
          if (!Array.isArray(entries)) throw new Error("la traza no es una lista");
        } catch (e) {
          if (e && e.code !== "ENOENT") {
            const motivo = e.code || (e instanceof SyntaxError ? "JSON inválido" : e.message);
            return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify({
              ok: false, error_code: "DATA_FILE_CORRUPT",
              error: `La traza de mutaciones del vault no se pudo leer (${motivo}).`,
            }, null, 2) }] };
          }
          entries = [];
        }
        return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify({ count: entries.length, entries: entries.slice(-50) }, null, 2) }] };
      }
      case "vault://catalog": {
        return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify({ tools: TOOLS_CATALOG, groups: TOOL_GROUPS }, null, 2) }] };
      }
      case "vault://state": {
        return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify({
          version: VERSION, vault_root: sessionVaultRoot, tools_loaded: Object.keys(TOOLS_CATALOG).length,
          uptime: process.uptime(), server_info: SERVER_INFO,
        }, null, 2) }] };
      }
      default: {
        return { contents: [{ uri, mimeType: "text/plain", text: `Unknown resource: ${uri}. Available: vault://graph, vault://graph/enriched, vault://health, vault://registry, vault://traceability/mutations, vault://catalog, vault://state` }] };
      }
    }
  } catch (e) {
    // Un recurso que no se pudo leer tiene que DECIRLO: como texto plano, un
    // cliente no distingue «el grafo» de «falló el grafo». El resto del
    // servidor usa el mismo patrón (`ok: false` + `error_code`).
    return { contents: [{ uri, mimeType: "application/json", text: JSON.stringify({
      ok: false,
      error_code: "RESOURCE_READ_FAILED",
      error: `No se pudo leer el recurso ${uri}: ${e.message}`,
    }, null, 2) }] };
  }
}

// ============================================================================
// SECCIÓN 11: Obsidian Desktop API (validación externa)
// ============================================================================

// Declarada en el registro de entorno (`VAULT_OBSIDIAN_API_URL`): estaba fija
// aquí y otro puerto, host o HTTPS no se podían usar (QA-PORT-12).
const OBSIDIAN_API_URL = process.env.VAULT_OBSIDIAN_API_URL || envDefault("VAULT_OBSIDIAN_API_URL");
let obsidianAvailable = null;

async function checkObsidianHealth() {
  if (obsidianAvailable !== null) return obsidianAvailable;
  try {
    const resp = await fetch(OBSIDIAN_API_URL + "/");
    obsidianAvailable = resp.ok;
    log("info", `Obsidian REST API: ${obsidianAvailable ? "available" : "unavailable"}`);
  } catch {
    obsidianAvailable = false;
    log("warn", "Obsidian REST API not available. Using filesystem fallback.");
  }
  return obsidianAvailable;
}

async function validateWithObsidian(vaultRoot) {
  if (!(await checkObsidianHealth())) {
    return { available: false, message: "Obsidian REST API not available. Validation is filesystem-only." };
  }
  return {
    available: true,
    vault_endpoint: OBSIDIAN_API_URL + "/vault/",
    search_endpoint: OBSIDIAN_API_URL + "/search/",
    message: "Obsidian REST API connected. Notes will be validated against Obsidian index."
  };
}

// ============================================================================
// SECCIÓN 12: Main Entry Point
// ============================================================================

let SSE_HOST = "127.0.0.1";
let TLS_CERT_PATH = null;
let TLS_KEY_PATH = null;
function parseArgs() {
  // `--version` y `--help` salen antes de llegar a `main()`, que es quien carga
  // el catálogo. Sin esto imprimían el respaldo —«desconocida»— justo en los
  // dos comandos cuya única razón de ser es decir la versión.
  if (!Object.keys(TOOLS_CATALOG).length) loadCatalog();
  const args = process.argv.slice(2);
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--port" && i + 1 < args.length) {
      SSE_PORT = parseInt(args[++i], 10);
    } else if (args[i] === "--host") {
      const host = args[++i];
      if (!host || isIP(host) !== 4 || host === "0.0.0.0" || host === "255.255.255.255") {
        console.error("--host requires a specific IPv4 address; wildcard addresses are not allowed");
        process.exit(2);
      }
      SSE_HOST = host;
    } else if (args[i] === "--tls-cert" || args[i] === "--tls-key") {
      const flag = args[i];
      const value = args[++i];
      if (!value || value.startsWith("--")) {
        console.error(`${flag} requires a file path`);
        process.exit(2);
      }
      if (flag === "--tls-cert") TLS_CERT_PATH = value;
      else TLS_KEY_PATH = value;
    } else if (args[i] === "--vault" && i + 1 < args.length) {
      VAULT_ROOT = resolve(args[++i]);
    } else if (args[i] === "--log-level" && i + 1 < args.length) {
      LOG_LEVEL = args[++i];
    } else if (args[i] === "--version" || args[i] === "-v") {
      console.log(`vault-mcp-server ${VERSION}`);
      process.exit(0);
    } else if (args[i] === "--help" || args[i] === "-h") {
      console.log(`vault-mcp-server ${VERSION}
Usage:
  node vault-mcp-server.mjs                  stdio mode (default)
  node vault-mcp-server.mjs --port 3000       SSE/HTTP mode
  node vault-mcp-server.mjs --port 3000 --host 10.10.10.5  bind an explicit IPv4 address
  node vault-mcp-server.mjs --port 3000 --tls-cert <path> --tls-key <path>  enable HTTPS
  node vault-mcp-server.mjs --vault <path>    explicit vault root
  node vault-mcp-server.mjs --log-level debug debug logging
  node vault-mcp-server.mjs --version         show version
  node vault-mcp-server.mjs --help            this help`);
      process.exit(0);
    }
  }
  if (Boolean(TLS_CERT_PATH) !== Boolean(TLS_KEY_PATH) || (TLS_CERT_PATH && !(SSE_PORT > 0))) {
    console.error("--tls-cert and --tls-key must be supplied together with --port");
    process.exit(2);
  }
}

function main() {
  parseArgs();
  loadCatalog();
  try {
    aplicarPerfil();
    detectVaultRoot();
  } catch (e) {
    log("error", e.message);
    process.exit(2);
  }
  refreshVaultRegistry();

  if (SSE_PORT > 0) {
    let tlsOptions = null;
    if (TLS_CERT_PATH) {
      try {
        tlsOptions = { cert: readFileSync(TLS_CERT_PATH), key: readFileSync(TLS_KEY_PATH) };
      } catch (e) {
        console.error(`Unable to read TLS certificate or key: ${e.message}`);
        process.exit(2);
      }
    }
    try { startSSE(SSE_PORT, SSE_HOST, tlsOptions); }
    catch (e) { console.error(`Unable to start MCP transport: ${e.message}`); process.exit(2); }
  } else {
    startStdio();
  }
}

// ============================================================================
// BOOT
// ============================================================================

if (process.argv[1] && (process.argv[1].endsWith("vault-mcp-server.mjs") || process.argv[1].endsWith("vault-mcp-server"))) {
  main();
}

export {
  VERSION,
  SERVER_INFO,
  CAPABILITIES,
  loadCatalog,
  AsyncRWCoordinator,
  accessModeDe,
  claveRecursoEscritura,
  rwCoordinator,
  detectVaultRoot,
  normalizeStem,
  extractWikilinks,
  stripCodeBlocks,
  dispatch,
  processMessage,
  handleInitialize,
  handleToolsList,
  handleToolsCall,
  evaluateCrossVaultAccessPolicy,
  argumentosACli,
};
