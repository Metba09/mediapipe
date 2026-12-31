"""Client autonome : lance Blender sans écran + le serveur MCP, appelle les outils, enregistre la scène, arrête tout.

  bmcp tools                                   liste les outils MCP et leurs paramètres
  bmcp call OUTIL '{"arg": 1}' [--blend s.blend]
  bmcp run plan.json [--blend s.blend]         plan = [{"tool": "...", "args": {...}}, ...]
  bmcp code script.py [--blend s.blend]        exécute un script bpy via execute_blender_code
  bmcp render s.blend image.png [--samples 32] [--size 960x540]   rendu Cycles CPU
"""
import argparse, asyncio, base64, json, os, pathlib, signal, socket, subprocess, sys, tempfile, time
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = pathlib.Path(__file__).resolve().parent

def ensure_loopback():
    """Réseau coupé (unshare -n) : l'interface lo naît éteinte, la réactiver (sans effet ailleurs)."""
    try:
        import fcntl, struct
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            r = fcntl.ioctl(s, 0x8913, struct.pack("16sH14x", b"lo", 0))
            flags = struct.unpack("16sH14x", r)[1]
            if not flags & 1:
                fcntl.ioctl(s, 0x8914, struct.pack("16sH14x", b"lo", flags | 1))
    except (ImportError, OSError):
        pass

def has_graphics():
    """Sans EGL, l'aperçu EEVEE (look) fait planter Blender : mieux vaut le refuser."""
    import ctypes
    try:
        ctypes.CDLL("libEGL.so.1")
        return True
    except OSError:
        return False

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

def start_bridge(port, blend, log):
    cmd = [sys.executable, str(HERE / "bridge.py"), "--addon", str(HERE / "addon.py"), "--port", str(port)]
    if blend:
        cmd += ["--blend", blend]
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(600):
        log.seek(0)
        if b"BRIDGE_READY" in log.read():
            return p
        if p.poll() is not None:
            break
        time.sleep(0.1)
    p.kill()
    log.seek(0)
    sys.exit("Blender n'a pas démarré :\n" + log.read().decode(errors="replace")[-3000:])

async def session(port, calls, list_only, outdir):
    env = dict(os.environ, BLENDER_HOST="127.0.0.1", BLENDER_PORT=str(port), DISABLE_TELEMETRY="true")
    params = StdioServerParameters(command=sys.executable, args=["-m", "blender_mcp"], env=env)
    failed = False
    with open(os.devnull, "w") as null:
        async with stdio_client(params, errlog=(sys.stderr if os.environ.get("BMCP_DEBUG") else null)) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                if list_only:
                    for t in (await s.list_tools()).tools:
                        first = (t.description or "").strip().splitlines()[:1]
                        print(f"{t.name}({', '.join(t.inputSchema.get('properties', {}))}) — {''.join(first)}")
                for i, c in enumerate(calls):
                    res = await s.call_tool(c["tool"], c.get("args", {}))
                    texts = [x.text for x in res.content if x.type == "text"]
                    for j, x in enumerate(res.content):
                        if x.type == "image":
                            f = outdir / f"{c['tool']}_{i}_{j}.png"
                            f.write_bytes(base64.b64decode(x.data))
                            texts.append(f"image enregistrée : {f}")
                    out = "\n".join(texts)
                    # les outils renvoient leurs erreurs sous forme de texte « Error … »
                    bad = res.isError or out.lstrip().startswith("Error")
                    failed |= bad
                    print(f"== {c['tool']} {'ÉCHEC' if bad else 'OK'}\n{out}")
    return failed

def main():
    ap = argparse.ArgumentParser(prog="bmcp", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["tools", "call", "run", "code", "render"])
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--blend")
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--size", default="960x540")
    a = ap.parse_args()
    calls, blend = [], a.blend
    code = lambda src: {"tool": "execute_blender_code", "args": {"code": src}}
    if a.cmd == "call":
        calls = [{"tool": a.rest[0], "args": json.loads(a.rest[1]) if len(a.rest) > 1 else {}}]
    elif a.cmd == "run":
        calls = json.loads(pathlib.Path(a.rest[0]).read_text())
    elif a.cmd == "code":
        calls = [code(pathlib.Path(a.rest[0]).read_text())]
    elif a.cmd == "render":
        blend, image = a.rest[0], os.path.abspath(a.rest[1])
        if not os.path.exists(blend):
            sys.exit(f"scène introuvable : {blend}")
        w, h = (int(v) for v in a.size.lower().split("x"))
        calls = [code(f"""import bpy
s = bpy.context.scene
s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = {a.samples}; s.cycles.use_denoising = False
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = {w}, {h}, 100
s.render.image_settings.file_format = 'PNG'; s.render.filepath = {image!r}
bpy.ops.render.render(write_still=True)
print('rendu', {image!r})""")]
    if any(c.get("tool") == "look" for c in calls) and not has_graphics():
        sys.exit("ÉCHEC : « look » exige une pile graphique (libEGL) absente ici. Utiliser : bmcp render scene.blend image.png")
    ensure_loopback()
    port = free_port()
    with tempfile.TemporaryFile() as log:
        bridge = start_bridge(port, blend, log)
        try:
            failed = asyncio.run(session(port, calls, a.cmd == "tools", pathlib.Path.cwd()))
        finally:
            # render ne doit pas réécrire la scène avec ses réglages
            bridge.send_signal(signal.SIGKILL if a.cmd in ("render", "tools") else signal.SIGTERM)
            bridge.wait(timeout=120)
        log.seek(0)
        if blend and a.cmd not in ("render", "tools"):
            if b"BRIDGE_SAVED" not in log.read():
                sys.exit("ÉCHEC : scène non enregistrée")
            print(f"scène enregistrée : {blend}")
    if a.cmd == "render" and not os.path.exists(a.rest[1]):
        failed = True
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
