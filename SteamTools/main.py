"""
MySteamManifestTool v2.0
========================
Outil securise et portable pour gerer les manifests Steam, scripts Lua,
et configurations DLC (Goldberg / CreamAPI).
- Aucune modification du registre Windows
- Aucune connexion reseau sortante (sauf Steam API sur demande explicite)
- 100% portable
"""

import http.server
import json
import os
import re
import sys
import time
import webbrowser
import urllib.parse
import urllib.request
import glob
import shutil
import base64
from pathlib import Path

# ============================================================
# Configuration
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
STATIC_DIR = BASE_DIR
PORT = 8745


def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        default = {
            "steam_paths": [],
            "last_used_path": "",
            "generated_manifests": [],
            "lua_scripts_dir": "scripts"
        }
        save_config(default)
        return default


def save_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)


# ============================================================
# Steam Path Detection
# ============================================================

def detect_steam_paths():
    found_paths = []
    common_locations = []
    for dl in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        for fn in ["Steam", "SteamLibrary"]:
            common_locations.append(f"{dl}:\\{fn}")
    common_locations.insert(0, r"C:\Program Files (x86)\Steam")
    common_locations.insert(1, r"C:\Program Files\Steam")

    seen = set()
    for loc in common_locations:
        steamapps = os.path.join(loc, "steamapps")
        if os.path.isdir(steamapps):
            norm = os.path.normcase(os.path.normpath(steamapps))
            if norm not in seen:
                seen.add(norm)
                found_paths.append(steamapps)

    # libraryfolders.vdf
    for base_path in found_paths[:]:
        vdf_path = os.path.join(base_path, "libraryfolders.vdf")
        if os.path.isfile(vdf_path):
            try:
                with open(vdf_path, "r", encoding="utf-8") as f:
                    content = f.read()
                paths = re.findall(r'"path"\s+"([^"]+)"', content)
                for p in paths:
                    p = p.replace("\\\\", "\\")
                    steamapps = os.path.join(p, "steamapps")
                    norm = os.path.normcase(os.path.normpath(steamapps))
                    if os.path.isdir(steamapps) and norm not in seen:
                        seen.add(norm)
                        found_paths.append(steamapps)
            except Exception:
                pass
    return found_paths


# ============================================================
# Manifest Generation
# ============================================================

def generate_manifest(app_id, name, install_dir, depots=None, dlcs=None,
                      steam_path=None, build_id="0", language="french"):
    timestamp = str(int(time.time()))

    manifest = f'''"AppState"
{{
\t"appid"\t\t"{app_id}"
\t"Universe"\t\t"1"
\t"name"\t\t"{name}"
\t"StateFlags"\t\t"4"
\t"installdir"\t\t"{install_dir}"
\t"LastUpdated"\t\t"{timestamp}"
\t"SizeOnDisk"\t\t"0"
\t"StagingSize"\t\t"0"
\t"buildid"\t\t"{build_id}"
\t"LastOwner"\t\t"0"
\t"UpdateResult"\t\t"0"
\t"BytesToDownload"\t\t"0"
\t"BytesDownloaded"\t\t"0"
\t"BytesToStage"\t\t"0"
\t"BytesStaged"\t\t"0"
\t"AutoUpdateBehavior"\t\t"1"
\t"AllowOtherDownloadsWhileRunning"\t\t"0"
\t"ScheduledAutoUpdate"\t\t"0"
\t"UserConfig"
\t{{
\t\t"language"\t\t"{language}"
\t}}
\t"MountedConfig"
\t{{
\t\t"language"\t\t"{language}"
\t}}'''

    if depots:
        manifest += '\n\t"InstalledDepots"\n\t{'
        for did in depots:
            manifest += f'\n\t\t"{did}"\n\t\t{{\n\t\t\t"manifest"\t\t"0"\n\t\t\t"size"\t\t"0"\n\t\t}}'
        manifest += '\n\t}'

    manifest += '\n}'

    result = {"content": manifest, "filename": f"appmanifest_{app_id}.acf"}

    if steam_path and os.path.isdir(steam_path):
        filepath = os.path.join(steam_path, f"appmanifest_{app_id}.acf")
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(manifest)
            result["saved_to"] = filepath
            result["success"] = True
            common_dir = os.path.join(steam_path, "common", install_dir)
            os.makedirs(common_dir, exist_ok=True)
            result["install_dir_created"] = common_dir
        except Exception as e:
            result["error"] = str(e)
            result["success"] = False
    else:
        result["success"] = True  # preview mode

    return result


# ============================================================
# Lua Script Generator  (format compatible SteamTools)
# ============================================================

def generate_lua_script(app_id, name, dlc_list):
    """Generate a Lua script with DLC IDs for SteamTools.
    dlc_list: list of dicts with {id, name}
    """
    lines = [
        f'-- {name} (AppID: {app_id})',
        f'-- Auto-generated by MySteamManifestTool',
        f'-- Date: {time.strftime("%Y-%m-%d %H:%M:%S")}',
        '',
        'local dlcs = {',
    ]
    for dlc in dlc_list:
        lines.append(f'    [{dlc["id"]}] = "{dlc["name"]}",')
    lines.append('}')
    lines.append('')
    lines.append('return dlcs')
    return '\n'.join(lines)


# ============================================================
# Goldberg / CreamAPI config generators
# ============================================================

def generate_goldberg_dlc(app_id, dlc_list):
    """Goldberg Emulator DLC.txt format: appid=DLC Name"""
    lines = [f'# {app_id} - DLC List (Goldberg format)',
             f'# Generated by MySteamManifestTool - {time.strftime("%Y-%m-%d")}', '']
    for d in dlc_list:
        lines.append(f'{d["id"]}={d["name"]}')
    return '\n'.join(lines)


def generate_creamapi_ini(app_id, dlc_list):
    """CreamAPI cream_api.ini format"""
    lines = [
        '[steam]',
        f'appid = {app_id}',
        'unlockall = false',
        'orgapi = steam_api_o.dll',
        'orgapi64 = steam_api64_o.dll',
        'extraprotection = false',
        'forceoffline = false',
        'language = french',
        '',
        '[dlc]',
    ]
    for d in dlc_list:
        lines.append(f'{d["id"]} = {d["name"]}')
    return '\n'.join(lines)


# ============================================================
# Lua / ACF Parser
# ============================================================

def parse_lua_scripts():
    scripts = []
    if not os.path.isdir(SCRIPTS_DIR):
        os.makedirs(SCRIPTS_DIR, exist_ok=True)
        return scripts

    for lua_file in glob.glob(os.path.join(SCRIPTS_DIR, "*.lua")):
        try:
            with open(lua_file, "r", encoding="utf-8") as f:
                content = f.read()
            sd = {
                "filename": os.path.basename(lua_file),
                "filepath": lua_file,
                "content": content,
                "appid": None, "name": None, "installdir": None,
                "depots": {}, "dlcs": {}
            }
            m = re.search(r'appid\s*=\s*(\d+)', content)
            if m: sd["appid"] = m.group(1)
            m = re.search(r'name\s*=\s*["\']([^"\']+)["\']', content)
            if m: sd["name"] = m.group(1)
            m = re.search(r'installdir\s*=\s*["\']([^"\']+)["\']', content)
            if m: sd["installdir"] = m.group(1)
            # Depot/DLC entries: [12345] = "Name"
            for did, dname in re.findall(r'\[(\d+)\]\s*=\s*["\']([^"\']*)["\']', content):
                sd["dlcs"][did] = dname
            scripts.append(sd)
        except Exception as e:
            scripts.append({"filename": os.path.basename(lua_file), "error": str(e)})
    return scripts


def scan_existing_manifests(steam_path):
    manifests = []
    if not os.path.isdir(steam_path):
        return manifests
    for acf_file in glob.glob(os.path.join(steam_path, "appmanifest_*.acf")):
        try:
            with open(acf_file, "r", encoding="utf-8") as f:
                content = f.read()
            data = {"filepath": acf_file, "filename": os.path.basename(acf_file)}
            for key, field in [("appid", "appid"), ("name", "name"),
                               ("installdir", "installdir")]:
                m = re.search(rf'"{key}"\s+"([^"]+)"', content)
                if m: data[field] = m.group(1)
            m = re.search(r'"SizeOnDisk"\s+"(\d+)"', content)
            if m: data["size"] = int(m.group(1))
            m = re.search(r'"StateFlags"\s+"(\d+)"', content)
            if m: data["state"] = int(m.group(1))
            manifests.append(data)
        except Exception:
            pass
    return manifests


# ============================================================
# File Install Logic (Drag & Drop)
# ============================================================

def install_file(filename, content_bytes, steam_path):
    """Install a dropped file to the correct location.
    .acf -> steamapps/
    .lua -> scripts/
    Returns dict with result info.
    """
    filename = os.path.basename(filename)
    ext = os.path.splitext(filename)[1].lower()

    if ext == ".acf":
        if not steam_path or not os.path.isdir(steam_path):
            return {"success": False, "error": "Aucun dossier steamapps selectionne"}
        dest = os.path.join(steam_path, filename)
        with open(dest, "wb") as f:
            f.write(content_bytes)
        # Parse to create install dir
        text = content_bytes.decode("utf-8", errors="replace")
        m = re.search(r'"installdir"\s+"([^"]+)"', text)
        if m:
            common_dir = os.path.join(steam_path, "common", m.group(1))
            os.makedirs(common_dir, exist_ok=True)
        m_name = re.search(r'"name"\s+"([^"]+)"', text)
        m_id = re.search(r'"appid"\s+"([^"]+)"', text)
        return {
            "success": True,
            "type": "acf",
            "dest": dest,
            "name": m_name.group(1) if m_name else filename,
            "appid": m_id.group(1) if m_id else "?"
        }

    elif ext == ".lua":
        os.makedirs(SCRIPTS_DIR, exist_ok=True)
        dest = os.path.join(SCRIPTS_DIR, filename)
        with open(dest, "wb") as f:
            f.write(content_bytes)
        return {"success": True, "type": "lua", "dest": dest, "name": filename}

    else:
        return {"success": False, "error": f"Type de fichier non supporte: {ext}"}


# ============================================================
# HTTP Server
# ============================================================

class ManifestHandler(http.server.SimpleHTTPRequestHandler):

    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _send_file(self, filepath, content_type):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.end_headers()
            self.wfile.write(content.encode("utf-8"))
        except FileNotFoundError:
            self.send_response(404)
            self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # Static files
        static_map = {
            "/": "index.html", "/index.html": "index.html",
            "/style.css": "style.css", "/app.js": "app.js"
        }
        ctype_map = {
            "index.html": "text/html", "style.css": "text/css",
            "app.js": "application/javascript"
        }
        if path in static_map:
            fname = static_map[path]
            self._send_file(os.path.join(STATIC_DIR, fname), ctype_map[fname])
            return

        # API endpoints
        if path == "/api/detect-steam":
            paths = detect_steam_paths()
            config = load_config()
            config["steam_paths"] = paths
            if paths and not config["last_used_path"]:
                config["last_used_path"] = paths[0]
            save_config(config)
            self._send_json({"paths": paths, "last_used": config["last_used_path"]})

        elif path == "/api/config":
            self._send_json(load_config())

        elif path == "/api/lua-scripts":
            self._send_json({"scripts": parse_lua_scripts()})

        elif path.startswith("/api/scan-manifests"):
            params = urllib.parse.parse_qs(parsed.query)
            sp = params.get("path", [None])[0]
            if sp:
                self._send_json({"manifests": scan_existing_manifests(sp)})
            else:
                self._send_json({"error": "Chemin non fourni"}, 400)

        elif path.startswith("/api/steam-info"):
            params = urllib.parse.parse_qs(parsed.query)
            app_id = params.get("appid", [None])[0] or params.get("appids", [None])[0]
            if not app_id:
                self._send_json({"error": "AppID non fourni"}, 400)
                return
            try:
                url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&l=french"
                req = urllib.request.Request(url, headers={"User-Agent": "MySteamManifestTool/2.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if data.get(app_id, {}).get("success"):
                    ad = data[app_id]["data"]
                    result = {
                        "appid": app_id,
                        "name": ad.get("name", ""),
                        "type": ad.get("type", ""),
                        "header_image": ad.get("header_image", ""),
                        "dlc": ad.get("dlc", []),
                        "short_description": ad.get("short_description", ""),
                    }
                    self._send_json(result)
                else:
                    self._send_json({"error": "App non trouvee"}, 404)
            except Exception as e:
                self._send_json({"error": f"Erreur: {e}"}, 500)

        elif path.startswith("/api/steam/appdetails"):
            # Netlify-compatible local proxy endpoint with Steam-like payload
            params = urllib.parse.parse_qs(parsed.query)
            app_id = params.get("appids", [None])[0] or params.get("appid", [None])[0]
            lang = params.get("l", ["french"])[0]
            if not app_id:
                self._send_json({"error": "AppID non fourni"}, 400)
                return
            try:
                url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&l={urllib.parse.quote(lang)}"
                req = urllib.request.Request(url, headers={"User-Agent": "MySteamManifestTool/2.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                self._send_json(data)
            except Exception as e:
                self._send_json({"error": f"Erreur: {e}"}, 500)

        elif path.startswith("/api/dlc-info"):
            # Batch fetch DLC names from Steam API
            params = urllib.parse.parse_qs(parsed.query)
            dlc_ids = params.get("ids", [""])[0].split(",")
            dlc_ids = [d.strip() for d in dlc_ids if d.strip()]
            results = []
            for did in dlc_ids[:100]:  # Limit to 100
                try:
                    url = f"https://store.steampowered.com/api/appdetails?appids={did}&l=french"
                    req = urllib.request.Request(url, headers={"User-Agent": "MySteamManifestTool/2.0"})
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    if data.get(did, {}).get("success"):
                        results.append({"id": did, "name": data[did]["data"].get("name", f"DLC {did}")})
                    else:
                        results.append({"id": did, "name": f"DLC {did}"})
                except Exception:
                    results.append({"id": did, "name": f"DLC {did}"})
            self._send_json({"dlcs": results})

        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length else "{}"

        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self._send_json({"error": "JSON invalide"}, 400)
            return

        if path == "/api/generate":
            app_id = data.get("appid", "")
            name = data.get("name", "")
            install_dir = data.get("installdir", "")
            steam_path = data.get("steam_path", "")
            depots = data.get("depots", [])
            build_id = data.get("build_id", "0")
            language = data.get("language", "french")

            if not app_id or not name or not install_dir:
                self._send_json({"error": "AppID, nom et dossier requis"}, 400)
                return

            result = generate_manifest(app_id, name, install_dir,
                                       depots or None, None,
                                       steam_path, build_id, language)
            # History
            config = load_config()
            config["generated_manifests"].append({
                "appid": app_id, "name": name, "installdir": install_dir,
                "timestamp": int(time.time()), "steam_path": steam_path
            })
            if steam_path:
                config["last_used_path"] = steam_path
            save_config(config)
            self._send_json(result)

        elif path == "/api/generate-lua":
            app_id = data.get("appid", "")
            name = data.get("name", "")
            dlc_list = data.get("dlcs", [])
            save_to_disk = data.get("save", False)
            content = generate_lua_script(app_id, name, dlc_list)
            result = {"content": content, "filename": f"{app_id}.lua", "success": True}
            if save_to_disk:
                os.makedirs(SCRIPTS_DIR, exist_ok=True)
                fp = os.path.join(SCRIPTS_DIR, f"{app_id}.lua")
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(content)
                result["saved_to"] = fp
            self._send_json(result)

        elif path == "/api/generate-goldberg":
            app_id = data.get("appid", "")
            dlc_list = data.get("dlcs", [])
            content = generate_goldberg_dlc(app_id, dlc_list)
            self._send_json({"content": content, "filename": "DLC.txt", "success": True})

        elif path == "/api/generate-creamapi":
            app_id = data.get("appid", "")
            dlc_list = data.get("dlcs", [])
            content = generate_creamapi_ini(app_id, dlc_list)
            self._send_json({"content": content, "filename": "cream_api.ini", "success": True})

        elif path == "/api/install-files":
            # Drag & drop file installation
            files = data.get("files", [])
            steam_path = data.get("steam_path", "")
            results = []
            for f in files:
                fname = f.get("name", "")
                # Content is base64 encoded
                content_b64 = f.get("content", "")
                try:
                    content_bytes = base64.b64decode(content_b64)
                    r = install_file(fname, content_bytes, steam_path)
                    results.append(r)
                except Exception as e:
                    results.append({"success": False, "error": str(e), "name": fname})
            self._send_json({"results": results})

        elif path == "/api/set-path":
            sp = data.get("path", "")
            config = load_config()
            config["last_used_path"] = sp
            if sp and sp not in config["steam_paths"]:
                config["steam_paths"].append(sp)
            save_config(config)
            self._send_json({"success": True})

        elif path == "/api/save-lua":
            filename = data.get("filename", "")
            content = data.get("content", "")
            if not filename:
                self._send_json({"error": "Nom requis"}, 400)
                return
            if not filename.endswith(".lua"):
                filename += ".lua"
            filename = re.sub(r'[^\w\-.]', '_', filename)
            fp = os.path.join(SCRIPTS_DIR, filename)
            os.makedirs(SCRIPTS_DIR, exist_ok=True)
            with open(fp, "w", encoding="utf-8") as f:
                f.write(content)
            self._send_json({"success": True, "filepath": fp})

        elif path == "/api/delete-manifest":
            fp = data.get("filepath", "")
            if fp and os.path.isfile(fp) and fp.endswith(".acf"):
                os.remove(fp)
                self._send_json({"success": True})
            else:
                self._send_json({"error": "Fichier invalide"}, 400)

        else:
            self._send_json({"error": "Route inconnue"}, 404)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


# ============================================================
# Main
# ============================================================

def main():
    print(r"""
  __  __       ____  _                        _____           _
 |  \/  |_   _/ ___|| |_ ___  __ _ _ __ ___ |_   _|__   ___ | |
 | |\/| | | | \___ \| __/ _ \/ _` | '_ ` _ \  | |/ _ \ / _ \| |
 | |  | | |_| |___) | ||  __/ (_| | | | | | | | | (_) | (_) | |
 |_|  |_|\__, |____/ \__\___|\__,_|_| |_| |_| |_|\___/ \___/|_|
         |___/                                           v2.0
    """)
    print(f"  [*] MySteamManifestTool v2.0")
    print(f"  [>] http://localhost:{PORT}")
    print(f"  [>] Scripts: {SCRIPTS_DIR}")
    print(f"  [!] 100%% portable - Aucune modification du registre")
    print(f"  -----------------------------------------------------------")

    paths = detect_steam_paths()
    if paths:
        print(f"  [OK] Steam detecte:")
        for p in paths:
            print(f"       -> {p}")
    else:
        print(f"  [!!] Aucun dossier Steam detecte.")
    print()

    server = http.server.HTTPServer(("localhost", PORT), ManifestHandler)
    webbrowser.open(f"http://localhost:{PORT}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Serveur arrete.")
        server.server_close()


if __name__ == "__main__":
    main()
