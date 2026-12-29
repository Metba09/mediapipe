# %% [1] outils : Node, npm, ffmpeg, Chromium (versions figées)
NODE_V, NPM_V, IIO_V, PW_V = '22.22.0', '10.9.11', '0.6.0', '1.63.0'
STG = WORK / 'stage'; shutil.rmtree(STG, ignore_errors=True); STG.mkdir(parents=True)
DL = WORK / 'downloads'; DL.mkdir(exist_ok=True)
RT = STG / 'rt' / 'runtime'; (RT / 'bin').mkdir(parents=True)
# npm vérifie lui-même l'empreinte (integrity) des paquets du registre
sh(f"cd '{DL}' && npm pack node-linux-x64@{NODE_V} npm@{NPM_V} @remotion/compositor-linux-x64-gnu@4.0.523 --silent")
sh(f"mkdir -p '{RT}/node' '{RT}/npm' '{RT}/compositor'")
sh(f"tar -xzf '{DL}/node-linux-x64-{NODE_V}.tgz' -C '{RT}/node' --strip-components=1")
sh(f"tar -xzf '{DL}/npm-{NPM_V}.tgz' -C '{RT}/npm' --strip-components=1")
sh(f"tar -xzf '{DL}/remotion-compositor-linux-x64-gnu-4.0.523.tgz' -C '{RT}/compositor' --strip-components=1")
sh(f"'{sys.executable}' -m pip download -q imageio-ffmpeg=={IIO_V} --no-deps --only-binary=:all: --platform manylinux2014_x86_64 -d '{DL}'")
sh(f"cd '{DL}' && '{sys.executable}' -m zipfile -e imageio_ffmpeg-{IIO_V}-*.whl iio")
ff = next((DL / 'iio' / 'imageio_ffmpeg' / 'binaries').glob('ffmpeg*'))
shutil.copy2(ff, RT / 'bin' / 'ffmpeg'); (RT / 'bin' / 'ffmpeg').chmod(0o755)
def wrapper(name, body):
    p = RT / 'bin' / name; p.write_text('#!/bin/sh\nR=$(cd "$(dirname "$0")/.." && pwd)\n' + body + '\n'); p.chmod(0o755)
wrapper('node', 'exec "$R/node/bin/node" "$@"')
wrapper('npm', 'exec "$R/node/bin/node" "$R/npm/bin/npm-cli.js" "$@"')
wrapper('npx', 'exec "$R/node/bin/node" "$R/npm/bin/npx-cli.js" "$@"')
wrapper('ffprobe', 'LD_LIBRARY_PATH="$R/compositor${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" exec "$R/compositor/ffprobe" "$@"')
os.environ['PATH'] = f"{RT}/bin:" + os.environ['PATH']
print(sh('node --version && npm --version && ffmpeg -version | sed -n 1p && ffprobe -version | sed -n 1p', quiet=True))

# %% [2] projet npm, cache complet, contrôle hors-ligne
WS = WORK / 'ws'; shutil.rmtree(WS, ignore_errors=True); WS.mkdir()
CACHE = STG / 'npm' / 'npm-cache'; CACHE.mkdir(parents=True)
(WS / 'package.json').write_text(json.dumps({"name": "motion-studio", "private": True, "dependencies": {
    "@remotion/cli": "4.0.523", "@remotion/player": "4.0.523", "@remotion/bundler": "4.0.523", "@remotion/renderer": "4.0.523",
    "remotion": "4.0.523", "react": "19.2.1", "react-dom": "19.2.1", "gsap": "3.15.1", "cross-spawn": "7.0.6",
    "playwright": PW_V, "playwright-core": PW_V, "@fontsource/inter": "5", "typescript": "5", "@types/react": "19"}}, indent=1))
sh(f"cd '{WS}' && npm install --ignore-scripts --no-audit --no-fund --cache '{CACHE}' 2>&1 | tail -3")
shutil.rmtree(WS / 'node_modules')
sh(f"cd '{WS}' && npm ci --offline --ignore-scripts --no-audit --no-fund --cache '{CACHE}' 2>&1 | tail -2")
for f in ('package.json', 'package-lock.json'): shutil.copy2(WS / f, STG / 'npm' / f)
PWB = WORK / 'pw-browsers'
if not list(PWB.glob('chromium_headless_shell-*')):
    sh(f"cd '{WS}' && PLAYWRIGHT_BROWSERS_PATH='{PWB}' npx --no-install playwright-core install chromium-headless-shell 2>&1 | tail -3")
shutil.copytree(PWB, RT / 'pw-browsers', symlinks=True, ignore=shutil.ignore_patterns('.links', 'ffmpeg-*'))
HS = next((RT / 'pw-browsers').glob('chromium_headless_shell-*/*/chrome-headless-shell'))
CODENAME = sh('. /etc/os-release; echo $VERSION_CODENAME', quiet=True)
if CODENAME != 'noble' and os.geteuid() == 0:   # machine de construction seulement (Colab = jammy)
    sh(f"cd '{WS}' && npx --no-install playwright install-deps chromium-headless-shell 2>&1 | tail -3")
print(sh(f"'{HS}' --version", quiet=True, check=False) or 'navigateur : --version sans sortie')

# %% [3] bibliothèques système de Chromium (.deb Ubuntu 24.04, fermeture complète)
assert os.geteuid() == 0, 'root requis pour apt-get (Colab : OK)'
REQ = ('libnss3 libnspr4 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 '
       'libxfixes3 libxrandr2 libgbm1 libasound2t64 libpango-1.0-0 libcairo2 libx11-6 libxcb1 libxext6 libdbus-1-3 '
       'libglib2.0-0t64 libexpat1 fonts-liberation fonts-noto-color-emoji fonts-dejavu-core')
ISO = WORK / 'aptiso'; shutil.rmtree(ISO, ignore_errors=True)
for d in ('lists/partial', 'cache/archives/partial', 'etc'): (ISO / d).mkdir(parents=True)
(ISO / 'status').write_text('')
kr = '/usr/share/keyrings/ubuntu-archive-keyring.gpg'
(ISO / 'etc' / 'sources.list').write_text(''.join(
    f"deb [arch=amd64 signed-by={kr}] {h} {s} main universe\n" for h, s in (
    ('http://archive.ubuntu.com/ubuntu', 'noble'), ('http://archive.ubuntu.com/ubuntu', 'noble-updates'),
    ('http://security.ubuntu.com/ubuntu', 'noble-security'))))
APT = (f"-o Dir::State={ISO} -o Dir::State::lists={ISO}/lists -o Dir::State::status={ISO}/status -o Dir::Cache={ISO}/cache "
       f"-o Dir::Etc::sourcelist={ISO}/etc/sources.list -o Dir::Etc::sourceparts=/dev/null -o APT::Architecture=amd64 "
       f"-o Acquire::Languages=none -o Debug::NoLocking=1")
sh(f"apt-get {APT} update -qq")
names = sh(f"apt-cache {APT} depends --recurse --no-recommends --no-suggests --no-conflicts --no-breaks --no-replaces "
           f"--no-enhances {REQ} 2>/dev/null | grep '^\\w' | sort -u", quiet=True).split()
real = [n for n in names if subprocess.run(f'apt-cache {APT} show {n} >/dev/null 2>&1', shell=True).returncode == 0]
assert not [p for p in REQ.split() if p not in real], 'paquet demandé introuvable'
SYS = STG / 'sys' / 'systools'; (SYS / 'debs').mkdir(parents=True)
(SYS / 'closure.txt').write_text('\n'.join(real) + '\n')
X = WORK / 'debx'; shutil.rmtree(X, ignore_errors=True); (X / 'debs').mkdir(parents=True)
sh(f"cd '{X}/debs' && xargs -a '{SYS}/closure.txt' apt-get {APT} download -qq 2>&1 | grep -v -i unsandboxed || true")
assert shutil.which('readelf'), 'readelf absent (paquet binutils)'
index, fonts = {}, []
for deb in sorted((X / 'debs').glob('*.deb')):
    pk = deb.name.split('_')[0]; d = X / 'root' / pk; d.mkdir(parents=True)
    sh(f"dpkg-deb -x '{deb}' '{d}'")
    for f in d.rglob('*'):
        if '.so' in f.name and f.is_file(): index.setdefault(f.name, (pk, f))
    if pk.startswith('fonts-') and pk in REQ.split(): fonts += [f for f in d.rglob('*') if f.suffix in ('.ttf', '.otf', '.ttc')]
def needed(path):
    out = subprocess.run(['readelf', '-d', str(path)], capture_output=True, text=True).stdout
    return re.findall(r'\(NEEDED\).*\[(.+?)\]', out)
BASE = {'libc6', 'libgcc-s1', 'libstdc++6'}          # fournis par tout système ; jamais remplacés
todo = [n for f in [HS, *HS.parent.glob('*.so*')] for n in needed(f)]
keep, seen = {'libnss3'}, set()                       # libnss3 charge des modules à l'exécution
todo += [n for f in (X / 'root' / 'libnss3').rglob('*.so*') for n in needed(f)]
while todo:
    so = todo.pop()
    if so in seen or so not in index: continue
    seen.add(so); pk, f = index[so]
    if pk not in BASE: keep.add(pk); todo += needed(f)
for pk in sorted(keep):
    out = SYS / 'lib' / pk; out.mkdir(parents=True)
    for f in (X / 'root' / pk).rglob('*'):
        if '.so' in f.name and f.is_file(): shutil.copy(f, out / f.name)
(SYS / 'fonts').mkdir()
for f in fonts: shutil.copy(f, SYS / 'fonts' / f.name)
(SYS / 'PACKAGES.txt').write_text('\n'.join(d.name for d in sorted((X / 'debs').glob('*.deb')) if d.name.split('_')[0] in keep or d.name.startswith('fonts-')) + '\n')
assert keep and fonts, 'bibliothèques ou polices introuvables'
print(len(keep), 'bibliothèques,', len(fonts), 'polices,', human(sum(f.stat().st_size for f in SYS.rglob('*') if f.is_file())))

# %% [4] dépôt, gabarits hors-ligne, projet Remotion, guides, tests
RP = STG / 'repo' / 'repo'
shutil.copytree(SRC, RP, ignore=shutil.ignore_patterns('.git', 'media', '*.gif', '.github'))
old_q = '-of csv=p=0 "$mp4" | head -1'; new_q = '-of default=nw=1:nk=1 "$mp4" | sed -n 1p'
fixed = 0
for f in RP.rglob('probe-mp4.sh'):
    t = f.read_text(); assert t.count(old_q) == 1, f'motif absent de {f}'; f.write_text(t.replace(old_q, new_q)); fixed += 1
assert fixed, 'aucun probe-mp4.sh'
(RP / 'MODIFICATIONS.md').write_text(f'# Écarts avec le commit source\n\n- {fixed} copies de `probe-mp4.sh` : sortie ffprobe sans virgule parasite (MP4 avec profil ICC).\n')
print(fixed, 'probe-mp4.sh corrigés')
(RP / 'SOURCE_COMMIT.txt').write_text(f'{SOURCE_REPO}\n{SRC_SHA}\n')
EX = STG / 'repo'
# Inter embarquée en data: URI à la place du lien Google Fonts (copies ; la source reste intacte)
css = ''
for w in (500, 700, 800):
    b = base64.b64encode((WS / f'node_modules/@fontsource/inter/files/inter-latin-{w}-normal.woff2').read_bytes()).decode()
    css += f"@font-face{{font-family:'Inter';font-weight:{w};font-display:block;src:url(data:font/woff2;base64,{b}) format('woff2')}}"
(EX / 'templates-offline').mkdir()
for t in ('skills/lower-thirds/templates/lower-third.html', 'skills/talking-head-b-roll/templates/b-roll.html'):
    html, n = re.subn(r'<link[^>]*fonts\.googleapis\.com[^>]*>', lambda m: f'<style>{css}</style>', (SRC / t).read_text())
    assert n >= 1, 'lien de police non trouvé dans ' + t
    (EX / 'templates-offline' / pathlib.Path(t).name).write_text(html)
ST_P = EX / 'projects' / 'remotion-starter'
shutil.copytree(SRC / 'packages/iart-local/template', ST_P, ignore=shutil.ignore_patterns('package.json', 'gitignore', 'README.md'))
(ST_P / 'assets').mkdir(exist_ok=True)
(ST_P / 'src' / 'Main.tsx').write_text('''import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

export const Main = () => {
  const f = useCurrentFrame();
  const o = interpolate(f, [0, 30], [0, 1], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ background: "#0d0d0f", justifyContent: "center", alignItems: "center" }}>
      <div style={{ color: "#fff", fontSize: 90, fontFamily: "sans-serif", opacity: o }}>Aperçu hors-ligne</div>
    </AbsoluteFill>
  );
};
''')
(EX / 'tests').mkdir()
(EX / 'tests' / 'smoke.sh').write_text(r'''#!/bin/sh
# Rendus réels avec les seuls outils du paquet. Usage : sh tests/smoke.sh   (BUNDLE_DEST = dossier d'installation)
set -eu
D=${BUNDLE_DEST:-$(cd "$(dirname "$0")/.." && pwd)}
# réseau coupé par unshare : l'interface locale est éteinte, Remotion en a besoin (sans effet sinon)
python3 -c 'import fcntl,socket,struct
s=socket.socket(2,2); f=struct.unpack("16sH",fcntl.ioctl(s,0x8913,struct.pack("16sH",b"lo",0)))[1]
f&1 or fcntl.ioctl(s,0x8914,struct.pack("16sH",b"lo",f|1))' 2>/dev/null || true
. "$D/env.sh"
O="$D/projects/.smoke"; rm -rf "$O"; mkdir -p "$O"; cd "$O"
S="$D/repo/skills"
node "$S/javascript-animation/scripts/render.mjs" "$S/javascript-animation/templates/starter.html" anim.mp4 >js.log 2>&1 || { cat js.log; exit 1; }
node "$S/javascript-animation/scripts/asset-audit.mjs" "$S/javascript-animation/templates/starter.html" >audit.log 2>&1 || { cat audit.log; exit 1; }
test -s anim.mp4; echo "OK animation canvas -> MP4 ($(ffprobe -v error -show_entries format=duration -of csv=p=0 anim.mp4) s)"
node "$S/lower-thirds/scripts/render.mjs" "$D/templates-offline/lower-third.html" lt.webm >lt.log 2>&1 || { cat lt.log; exit 1; }
test -s lt.webm; ffprobe -v error -show_entries stream_tags=alpha_mode -of default=nw=1 lt.webm | grep -q 'alpha_mode=1'
! grep -q 'font not loaded' lt.log; echo "OK bandeau transparent -> WebM alpha"
ffmpeg -v error -y -f lavfi -i testsrc=size=1920x1080:rate=30:duration=4 -f lavfi -i sine=duration=4 -shortest -pix_fmt yuv420p talk.mp4
cp "$D/templates-offline/b-roll.html" .
node "$S/talking-head-b-roll/scripts/render.mjs" b-roll.html br --stills 1s >br.log 2>&1 || { cat br.log; exit 1; }
test -s br-1.00s.jpg; echo "OK habillage face caméra -> image fixe"
node --test "$S/talking-head-b-roll/scripts/timing.test.mjs" >tm.log 2>&1 || { tail -20 tm.log; exit 1; }
echo "OK tests de synchronisation du dépôt"
node "$S/javascript-animation/scripts/layout-check.mjs" "$S/javascript-animation/templates/starter.html" >lay.log 2>&1 || { cat lay.log; exit 1; }
printf '<!doctype html><h1>ok</h1>' > a.html
bash "$S/animation-principles/scripts/seek-shot.sh" a.html 0 1 >/dev/null
bash "$S/animation-principles/scripts/contact-sheet.sh" sheet.png frame-0.png frame-1.png >/dev/null
test -s sheet.png; echo "OK vérification de mise en page, captures et planche-contact"
cd "$D/projects/remotion-starter"; rm -rf out
remotion-offline render src/index.ts Main out/smoke.mp4 --frames=0-44 >"$O/re.log" 2>&1 || { tail -20 "$O/re.log"; exit 1; }
cd "$O"; bash "$S/remotion-video/scripts/probe-mp4.sh" "$D/projects/remotion-starter/out/smoke.mp4" 1280x720 30 >probe.log || { cat probe.log; exit 1; }
echo "OK Remotion -> MP4 1280x720"
node -e "require.resolve('gsap')" && echo "OK GSAP résolu"
''')

def first_lines(p):
    out = []
    for l in p.read_text(errors='replace').splitlines()[:25]:
        s = l.strip()
        if s.startswith('#!'): continue
        if s.startswith(('#', '//', '"""')): out.append(s.lstrip('#/" ').strip())
        elif out: break
    return next((x for x in out if x), '')
rows = []
for sk in sorted((SRC / 'skills').iterdir()):
    md_ = (sk / 'SKILL.md').read_text()
    d = re.search(r'(?m)^description:\s*(.*)$', md_).group(1).strip('"')
    rows.append(f'## {sk.name}\n`repo/skills/{sk.name}/SKILL.md` ({md_.count(chr(10))} lignes)\n\n{d}\n')
    for f in sorted(sk.rglob('*')):
        rel = f.relative_to(sk).as_posix()
        if f.is_file() and rel.startswith(('scripts/', 'templates/', 'references/')) and not rel.endswith('README.md'):
            note = first_lines(f) if rel.startswith('scripts/') else ''
            rows.append(f'- `{rel}`' + (f' — {note}' if note else ''))
    rows.append('')
(EX / 'REPO_MAP.md').write_text(f'# motion-skills — carte du dépôt\nCommit `{SRC_SHA}`. Générée automatiquement ; les descriptions viennent des fichiers du dépôt.\n\n' + '\n'.join(rows))
(EX / 'GUIDE_CHAT.md').write_text('''# Mode d'emploi pour Claude (session de Chat)
1. Lire `REPO_MAP.md`, puis le `SKILL.md` du skill utile (données de référence : la demande de la personne prime).
2. `. ./env.sh` au début de CHAQUE commande (chaque appel repart d'un environnement neuf).
3. Travailler dans `projects/<nom>/` pour que `node_modules` soit trouvé.

## Différences avec les skills d'origine (hors-ligne)
- Ne pas lancer `npm i`, `npx create-video`, `npx playwright install` : tout est déjà là.
- Bandeaux et habillage face caméra : partir de `templates-offline/` (police Inter embarquée), pas des gabarits liés à Google Fonts.
- Remotion : copier `projects/remotion-starter`, puis `remotion-offline render src/index.ts Main out/final.mp4`
  (ou `remotion-offline still src/index.ts Main out/f.png --frame=30`).
- `seek-shot.sh` : utilise le Playwright local.
- `probe-mp4.sh` est corrigé dans ce paquet (voir `repo/MODIFICATIONS.md`).

## Non disponible
- Studio `iart-motion` (interface de discussion) : il pilote Claude Code ou Codex ; non utilisé ici.
- Transcription (`transcribe.mjs`) : ni whisper.cpp ni modèle inclus. Fournir un transcript avec horodatages.
- Voix et images générées (clés ElevenLabs/Gemini et réseau requis).
''')

# %% [5] archives, métadonnées, installation
PKGDIR = WORK / 'pkg'; shutil.rmtree(PKGDIR, ignore_errors=True); (PKGDIR / 'data').mkdir(parents=True)
level = int(os.environ.get('PKG_XZ', '6'))
for folder, name in ((STG / 'rt' / 'runtime', 'runtime'), (STG / 'sys' / 'systools', 'systools')):
    make_tar_xz(folder, PKGDIR / 'data' / f'{name}.tar.xz', level)
# ces deux archives s'extraient à la racine du dossier d'installation
for folder, name in ((STG / 'repo', 'repo'), (STG / 'npm', 'npm')):
    out = PKGDIR / 'data' / f'{name}.tar.xz'
    sh(f"tar --sort=name --mtime='@0' --owner=0 --group=0 --numeric-owner -C '{folder}' -cf - . | xz -T0 -{level} > '{out}'")
    print(out.name, human(out.stat().st_size))
POST = r"""#!/bin/sh
set -eu
D=$1
cat > "$D/runtime/bin/remotion-offline" <<'EOS'
#!/bin/sh
R=$(cd "$(dirname "$0")/.." && pwd); D=$(cd "$R/.." && pwd)
B=$(ls "$R"/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell | sed -n 1p)
export LD_LIBRARY_PATH="$D/syslibs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$R/node/bin/node" "$D/node_modules/@remotion/cli/remotion-cli.js" "$@" --browser-executable="$B"
EOS
chmod +x "$D/runtime/bin/remotion-offline"
cat > "$D/env.sh" <<EOS
export PATH="$D/runtime/bin:$D/node_modules/.bin:\$PATH"
export PLAYWRIGHT_BROWSERS_PATH="$D/runtime/pw-browsers"
export LD_LIBRARY_PATH="$D/syslibs\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
export npm_config_cache="$D/npm-cache" npm_config_offline=true
EOS
. "$D/env.sh"
if [ ! -f "$D/node_modules/.ok" ]; then
  (cd "$D" && npm ci --offline --ignore-scripts --no-audit --no-fund >/dev/null) && : > "$D/node_modules/.ok"
fi
HS=$(ls "$D"/runtime/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell | sed -n 1p)
# bibliothèques absentes du système : copiées dans $D/syslibs (aucun dpkg, aucun root, système inchangé)
mkdir -p "$D/syslibs"
missing() { LD_LIBRARY_PATH="$D/syslibs" ldd "$HS" | awk '/not found/{print $1}' | sort -u; }
prev=""
while m=$(missing); [ -n "$m" ] && [ "$m" != "$prev" ]; do
  prev=$m
  for so in $m; do
    f=$(ls "$D"/systools/lib/*/"$so" 2>/dev/null | sed -n 1p)
    [ -z "$f" ] || cp "$(dirname "$f")"/* "$D/syslibs/"
  done
done
[ -z "$(missing)" ] || { echo "MANQUE : bibliothèques système : $(missing | tr '\n' ' ')" >&2; exit 2; }
if ! fc-list 2>/dev/null | grep -q .; then mkdir -p "$HOME/.fonts" && cp "$D"/systools/fonts/* "$HOME/.fonts/"; fi
# les parts reconstituées ne servent plus après extraction
rm -rf "$D/_archives"
"""
PKG_META = dict(
    title='motion-skills — studio hors-ligne',
    description="Les 10 skills de iart-ai/motion-skills avec tout ce que leurs scripts demandent pour rendre des vidéos sans réseau.",
    contents=['`repo/` : source au commit exact (sans `media/` ni GIF)', '`runtime/` : Node ' + NODE_V + ', npm, Chromium headless (Playwright ' + PW_V + '), ffmpeg 7 statique, ffprobe',
              '`npm-cache/` : Remotion 4.0.523, React 19.2.1, GSAP 3.15.1, Playwright, police Inter', f'`systools/` : {len(keep)} bibliothèques pour Chromium et polices, utilisées seulement si le système ne les a pas',
              '`GUIDE_CHAT.md`, `REPO_MAP.md`, `templates-offline/`, `projects/remotion-starter/`, `tests/smoke.sh`'],
    required_tools=['bash', 'python3'],
    check_cmd='sh "$BUNDLE_DEST/tests/smoke.sh"',
    licenses_md='# Licences (déclarées, non auditées)\n' + detect_license(SRC) +
        '- Remotion : licence propre (gratuite pour particuliers et petites entreprises) — https://remotion.dev/license\n'
        '- GSAP : https://gsap.com/standard-license\n- ffmpeg statique : GPL ; ffprobe : compilé par Remotion\n- Chromium, Node, npm, Inter (OFL), .deb Ubuntu : licences incluses dans chaque paquet\n',
    tested=['rendus réels : canvas->MP4, bandeau WebM alpha, image fixe d’habillage, tests de synchronisation, Remotion->MP4'],
    not_tested=['repli sur les bibliothèques embarquées (la machine de construction les avait déjà)',
                'transcription, voix et images générées, studio iart-motion', 'arm64 et autres distributions'],
    post_setup=POST,
    extra='**Claude** : après `setup.sh`, lire `~/pkgs/motion-skills/studio/GUIDE_CHAT.md`.\n')

_NETCUT = subprocess.run('unshare -n true || unshare -rn true', shell=True, capture_output=True).returncode == 0
_assemble = assemble
def assemble(*a, **k):
    if not _NETCUT:
        k['tested'] = [t.replace('réseau coupé, ', '') for t in k['tested']]
        k['not_tested'] = list(k['not_tested']) + ['coupure réseau (unshare refusé sur la machine de construction)']
    return _assemble(*a, **k)
print('coupure réseau possible ici :', _NETCUT)
