# Paquet « runtime » : le binaire officiel publié sur npm (Node inclus), vérifié puis essayé.
import urllib.request

def npm_fetch(name, ver, out):
    meta = json.load(urllib.request.urlopen(f'https://registry.npmjs.org/{name}/{ver}', timeout=120))
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(meta['dist']['tarball'], out)
    algo, b64 = meta['dist']['integrity'].split('-', 1)
    assert base64.b64encode(hashlib.new(algo, out.read_bytes()).digest()).decode() == b64, f'empreinte npm invalide : {name}'
    print(f'{name}@{ver} vérifié ({algo}) — {human(out.stat().st_size)}')
    return out

BV = PK['binary_version']
tgz = npm_fetch('@colbymchenry/codegraph-linux-x64', BV, WORK / 'dl' / 'codegraph-linux-x64.tgz')
ST = WORK / 'stage' / 'codegraph-runtime'; shutil.rmtree(ST, ignore_errors=True); ST.mkdir(parents=True)
sh(f"tar -xzf '{tgz}' -C '{ST}' && mv '{ST}/package' '{ST}/codegraph'")
shutil.copy2(SRC / 'LICENSE', ST / 'LICENSE.codegraph')
EX = ST / 'exemple'; EX.mkdir()
(EX / 'math.ts').write_text('export function add(a: number, b: number) { return a + b; }\nexport function total(xs: number[]) { return xs.reduce((s, x) => add(s, x), 0); }\n')
(EX / 'stats.py').write_text('def moyenne(xs):\n    return somme(xs) / len(xs)\n\ndef somme(xs):\n    return sum(xs)\n')

ENV_RT = """export PATH="$D/codegraph-runtime/codegraph/bin:$PATH"
export CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_UPDATE_CHECK=1 CODEGRAPH_NO_DAEMON=1 CODEGRAPH_NO_WATCH=1
"""
post = '#!/bin/sh\nset -eu\nD=$1\n{ echo "D=\\"$D\\""; cat <<\'FIN\'\n' + ENV_RT + 'FIN\n} > "$D/env.sh"\n'
check = """. "$BUNDLE_DEST/env.sh"
cp -r "$BUNDLE_DEST/codegraph-runtime/exemple" ./p
cd p
codegraph --version
codegraph init >/dev/null 2>&1
codegraph callers add | grep total >/dev/null
codegraph callers somme | grep moyenne >/dev/null
echo "OK : indexation TypeScript + Python et appelants vérifiés"
"""
# essai avant empaquetage
W = WORK / 'essai'; shutil.rmtree(W, ignore_errors=True); W.mkdir()
sh(f"D='{WORK/'stage'}'; " + ENV_RT.replace('\n', '; ') + f"cp -r '{EX}' p && cd p && codegraph init >/dev/null 2>&1 && codegraph callers add | grep total", cwd=W)

PKGDIR = WORK / 'pkg'; shutil.rmtree(PKGDIR, ignore_errors=True); (PKGDIR / 'data').mkdir(parents=True)
make_tar_xz(ST, PKGDIR / 'data' / 'codegraph-runtime.tar.xz')
PKG_META = dict(
    title=f'CodeGraph {BV} — exécutable Linux x64',
    description=f"Binaire officiel publié par l'éditeur (version {BV}), Node inclus. Indexer et interroger un projet sans réseau.",
    contents=['codegraph-runtime/codegraph : binaire officiel et son Node', 'codegraph-runtime/exemple : projet de démonstration'],
    required_tools=[], check_cmd=check, post_setup=post,
    licenses_md=detect_license(SRC) + "- Node.js et dépendances npm embarquées dans le binaire : leurs licences propres, non auditées.\n",
    tested=['indexation TypeScript et Python, commande callers, réseau coupé si la machine le permet'],
    not_tested=['serveur MCP', 'interface web (codegraph ui)', 'mode démon et surveillance des fichiers', 'linux arm64, macOS, Windows'],
    extra="""
## Se servir de CodeGraph après la mise en place
```sh
. ~/pkgs/codegraph/runtime/env.sh      # télémétrie et vérification de mise à jour désactivées
cd MON_PROJET && codegraph init
codegraph explore "comment fonctionne X"
codegraph callers NOM ; codegraph impact NOM
```
Ce binaire est la version publiée ; pour le code plus récent, voir le paquet `dev`.
""")
