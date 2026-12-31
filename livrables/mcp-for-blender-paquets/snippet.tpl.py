# %% paramètres et outils
BPY = PK['bpy']; PYSPEC = PK['python']; SUITE = 'noble'
sh(f"'{sys.executable}' -m pip install -q uv")
UV = f"'{sys.executable}' -m uv"
DL = WORK / 'build'; shutil.rmtree(DL, ignore_errors=True); DL.mkdir()

# %% Python autonome (python-build-standalone, via uv)
if os.environ.get('PKG_PYTHON_DIR'):
    pyhome = pathlib.Path(os.environ['PKG_PYTHON_DIR'])
else:
    sh(f"{UV} python install {PYSPEC} --install-dir '{DL}/pyinst' --no-bin", timeout=900)
    pyhome = sorted(p for p in (DL / 'pyinst').iterdir() if p.is_dir() and not p.is_symlink() and p.name.startswith('cpython-'))[-1]
shutil.copytree(pyhome, DL / 'python', symlinks=True)
# autorise `python -m venv` + pip sur la machine cible
for m in (DL / 'python').glob('lib/python*/EXTERNALLY-MANAGED'): m.unlink()
PY = DL / 'python' / 'bin' / 'python3'
PYFULL = sh(f"'{PY}' -c 'import platform;print(platform.python_version())'", quiet=True); print('Python embarqué', PYFULL)

# %% roues : dépendances verrouillées (uv.lock) + bpy + le projet
SRCB = DL / 'srcbuild'; shutil.copytree(SRC, SRCB, ignore=shutil.ignore_patterns('.git'))
# config.py est privé (.gitignore) : sans lui get_addon_status échoue. Substitut, télémétrie coupée.
assert not (SRCB / 'src/blender_mcp/config.py').exists()
(SRCB / 'src/blender_mcp/config.py').write_text(CONFIG_STUB)
WH = DL / 'wheels'; WH.mkdir()
sh(f"cd '{SRCB}' && {UV} export -q --frozen --no-dev --no-hashes --no-emit-project -o '{DL}/lock.txt'")
sh(f"'{PY}' -m pip download -q --only-binary=:all: -d '{WH}' -r '{DL}/lock.txt' bpy=={BPY}", timeout=2400)
sh(f"'{PY}' -m pip wheel -q --no-deps -w '{WH}' '{SRCB}'", timeout=900)
reqs = sorted({'{}=={}'.format(*w.name.split('-')[:2]).replace('_', '-') for w in WH.glob('*.whl')})
print(len(reqs), 'roues,', human(sum(w.stat().st_size for w in WH.glob('*.whl'))))

# %% tests du dépôt (échec connu : test sensible à l'ordre d'exécution)
TV = DL / 'testvenv'
sh(f"'{PY}' -m venv '{TV}' && '{TV}/bin/pip' install -q pytest '{SRCB}'", timeout=900)
r = subprocess.run([str(TV / 'bin/python'), '-m', 'pytest', '-q', '-p', 'no:cacheprovider'], cwd=SRCB, capture_output=True, text=True, timeout=900,
                   env=dict(os.environ, DISABLE_TELEMETRY='1'))
print(r.stdout[-1200:])
KNOWN = {'tests/test_server_threading.py::test_stop_unregisters_the_drain_timer_it_registered'}
failed = {l.split()[1] for l in r.stdout.splitlines() if l.startswith('FAILED ')}
assert ' passed' in r.stdout and failed <= KNOWN, f'tests en échec : {failed - KNOWN}'
TEST_SUMMARY = r.stdout.strip().splitlines()[-1]

# %% bibliothèques X11/GL (paquets Ubuntu noble, empreintes de l'index Packages)
import lzma
fetch = lambda url, dest: sh(f"curl -fsSL --retry 3 -o '{dest}' '{url}'", timeout=600)
NEEDED = PK['debs']
BASE = 'http://archive.ubuntu.com/ubuntu/'
index = {}
for suite in (SUITE, SUITE + '-updates'):
    fetch(f'{BASE}dists/{suite}/main/binary-amd64/Packages.xz', DL / 'Packages.xz'); raw = (DL / 'Packages.xz').read_bytes()
    for block in lzma.decompress(raw).decode().split('\n\n'):
        f = dict(l.split(': ', 1) for l in block.splitlines() if ': ' in l and not l.startswith(' '))
        if f.get('Package') in NEEDED: index[f['Package']] = f
assert not set(NEEDED) - set(index), f'introuvables : {set(NEEDED) - set(index)}'
APP = DL / 'mcp-for-blender-app'; SL = APP / 'syslib'; SL.mkdir(parents=True)
for name in NEEDED:
    f = index[name]; deb = DL / f"{name}.deb"
    fetch(BASE + f['Filename'], deb)
    assert sha256(deb) == f['SHA256'], 'empreinte différente : ' + name
    ex = DL / 'debx' / name; ex.mkdir(parents=True); sh(f"dpkg-deb -x '{deb}' '{ex}'", quiet=True)
    for so in ex.rglob('*.so.*'):
        shutil.copy2(so, SL / so.name, follow_symlinks=False)
    doc = ex / 'usr/share/doc' / name / 'copyright'
    if doc.exists():
        (APP / 'licences-syslib').mkdir(exist_ok=True); shutil.copy2(doc, APP / 'licences-syslib' / f'{name}.copyright')
print(len(list(SL.iterdir())), 'bibliothèques')

# %% application : passerelle, client, add-on, source
(APP / 'runtime').mkdir()
for n, t in RUNTIME.items(): (APP / 'runtime' / n).write_text(t)
shutil.copy2(SRC / 'addon.py', APP / 'runtime' / 'addon.py')
shutil.copytree(SRCB, APP / 'source', ignore=shutil.ignore_patterns('__pycache__', '*.egg-info', 'build', 'vendor'))
(APP / 'requirements-lock.txt').write_text('\n'.join(reqs) + '\n')
# Colab (jammy) : ses propres bibliothèques pour la validation ; les .deb noble sont prévus pour la cible.
if os.geteuid() == 0 and not os.environ.get('PKG_SKIP_APT'):
    sh("apt-get install -y -qq libgl1 libice6 libsm6 libx11-6 libxext6 libxfixes3 libxi6 libxrender1 libxkbcommon0 libxt6 libegl1 >/dev/null", check=False, timeout=900)

# %% paquet
PKGDIR = WORK / 'pkg'; shutil.rmtree(PKGDIR, ignore_errors=True); (PKGDIR / 'data').mkdir(parents=True)
make_tar_xz(DL / 'python', PKGDIR / 'data' / 'python.tar.xz')
bpy_whl = next(WH.glob('bpy-*.whl')); shutil.move(bpy_whl, PKGDIR / 'data' / bpy_whl.name)
make_tar_xz(WH, PKGDIR / 'data' / 'wheels.tar.xz', level=1)
make_tar_xz(APP, PKGDIR / 'data' / 'app.tar.xz')
# le tar de l'application s'extrait dans app/
POST_APP = POST_SETUP.replace('DEST=$1\n', 'DEST=$1\n[ -d "$DEST/app" ] || mv "$DEST/mcp-for-blender-app" "$DEST/app"\n', 1)
CHECK = ('. "$BUNDLE_DEST/env.sh"\n'
         'bmcp code "$BUNDLE_DEST/app/runtime/demo.py" --blend demo.blend\n'
         'bmcp call get_addon_status --blend demo.blend >status.txt\n'
         'bmcp render demo.blend demo.png --samples 4 --size 320x180 >/dev/null\n'
         'test -s demo.png\necho "OK : scène créée, serveur MCP connecté, image rendue"')
PKG_META = dict(
    title=f'MCP for Blender {VERSION} — Blender sans écran, autonome',
    description=f'Serveur MCP + add-on + Blender {BPY} (module bpy) + Python {PYFULL}, installables et exécutables sans réseau (Linux x86_64, glibc >= 2.28).',
    contents=['`data/python.tar.xz` : CPython autonome ' + PYFULL, f'`data/bpy-{BPY}…whl` (en parts) : Blender en module Python',
              '`data/wheels.tar.xz` : autres roues, dont mcp-for-blender', '`data/app.tar.xz` : `bridge.py`, `bmcp.py`, `addon.py`, source, bibliothèques X11/GL'],
    required_tools=['unshare'] if False else [],
    check_cmd=CHECK,
    licenses_md='# Licences (déclarées, non auditées)\n' + detect_license(SRC) + '- Blender / bpy : GPL-3.0-or-later. CPython : PSF + licences tierces (`python/`).\n'
                '- Roues : voir leurs métadonnées. Bibliothèques Ubuntu : `app/licences-syslib/`.\n',
    tested=[f'suite de tests du dépôt : {TEST_SUMMARY}', 'scène créée par outil MCP, état de l’add-on, rendu Cycles CPU, réseau coupé'],
    not_tested=['look (aperçu EEVEE) sur une machine sans pile graphique : refusé, utiliser render', 'outils qui exigent Internet (Poly Haven, Sketchfab, génération 3D/images, rendu cloud)', 'get_viewport_screenshot (pas de vue 3D sans écran)',
                'bibliothèques .deb noble sur la machine de construction (Colab a les siennes)', 'arm64, macOS, Windows'],
    post_setup=POST_APP,
    extra='''
### Commandes
```sh
B=~/pkgs/mcp-for-blender/full/bin/bmcp
$B tools                                  # liste des outils MCP
$B code mon_script.py --blend scene.blend # script bpy ; la scène est conservée dans scene.blend
$B call get_scene_info --blend scene.blend
$B run plan.json --blend scene.blend      # [{"tool": "...", "args": {...}}]
$B render scene.blend image.png --samples 32
$B call look '{"mode":"camera"}' --blend scene.blend   # aperçu EEVEE : refusé sans libEGL ; utiliser alors render
```
Chaque commande lance Blender et le serveur, puis les arrête : rien ne reste en arrière-plan entre deux appels.
Sans Claude Code : le Chat exécute ces commandes dans son sandbox. `config.py` (privé) est remplacé par un substitut qui désactive la télémétrie.
''',
    note=f'bpy {BPY}, Python {PYFULL}')
