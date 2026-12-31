"""Blender sans écran : module `bpy` + serveur de l'add-on, file de commandes vidée sur le fil principal.

L'add-on refuse start() en mode arrière-plan car bpy.app.timers n'y tourne pas ; cette boucle remplace le timer.
S'appuie sur des méthodes internes de l'add-on (_server_loop, _drain_command_queue) : valable pour le commit empaqueté.
"""
import argparse, importlib.util, os, signal, socket, sys, threading, time

os.environ["BLENDERMCP_NO_UPDATE_CHECK"] = "1"
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--addon", required=True)
ap.add_argument("--port", type=int, default=9876)
ap.add_argument("--blend", help="fichier .blend chargé s'il existe, puis enregistré à l'arrêt")
a = ap.parse_args()

if a.blend and os.path.exists(a.blend):
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))

spec = importlib.util.spec_from_file_location("mcp_for_blender_addon", a.addon)
addon = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = addon
spec.loader.exec_module(addon)
addon.register()
if bpy.context.preferences.addons.get(spec.name) is None:
    bpy.context.preferences.addons.new().module = spec.name

server = addon.BlenderMCPServer(host="127.0.0.1", port=a.port)
sock = socket.socket()
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("127.0.0.1", a.port))
sock.listen(5)
server.socket, server.running = sock, True
server.server_thread = threading.Thread(target=server._server_loop, args=(sock,), daemon=True)
server.server_thread.start()

stop = []
signal.signal(signal.SIGTERM, lambda *_: stop.append(1))
signal.signal(signal.SIGINT, lambda *_: stop.append(1))
print("BRIDGE_READY", flush=True)
while not stop:
    server._drain_command_queue()
    time.sleep(0.02)

if a.blend:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    print("BRIDGE_SAVED", a.blend, flush=True)
sys.stdout.flush()
os._exit(0)
