import json, pathlib, shutil, subprocess, sys
H = pathlib.Path(__file__).parent
head = "# %% fichiers embarqués\n" + f"CONFIG_STUB = {(H/'config_stub.py').read_text()!r}\nPOST_SETUP = {(H/'post_setup.sh').read_text()!r}\n" + \
       "RUNTIME = " + repr({n: (H/'runtime'/n).read_text() for n in ('bridge.py', 'bmcp.py', 'demo.py')}) + "\n"
(H/'snippet.py').write_text(head + (H/'snippet.tpl.py').read_text())
spec = {"project": "mcp-for-blender", "source_repo": "https://github.com/ahujasid/mcp-for-blender.git",
        "source_commit": "b4b723bbe1f26c3c24ac14802c31eabddc50b0d9", "target_repo": "Metba09/Package-mcp-for-blender",
        "version_from": "pyproject.toml:project.version",
        "packages": [{"name": "full", "kind": "custom", "snippet": "snippet.py", "bpy": "5.2.6", "python": "3.13",
                      "summary": "Blender sans écran + serveur MCP, autonome et hors-ligne",
                      "debs": "libgl1 libglx0 libglvnd0 libice6 libsm6 libx11-6 libxau6 libxdmcp6 libxext6 libxfixes3 libxi6 libxrender1 libxt6t64 libbsd0 libmd0 libuuid1 libxcb1 libxkbcommon0".split()}]}
(H/'spec.json').write_text(json.dumps(spec, indent=1, ensure_ascii=False))
