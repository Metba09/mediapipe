# Paquet « dev » : code au commit exact, Node, cache npm, noyau Rust compilé hors-ligne depuis les crates vendorisées.
import urllib.request

def npm_fetch(name, ver, out):
    meta = json.load(urllib.request.urlopen(f'https://registry.npmjs.org/{name}/{ver}', timeout=120))
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(meta['dist']['tarball'], out)
    algo, b64 = meta['dist']['integrity'].split('-', 1)
    assert base64.b64encode(hashlib.new(algo, out.read_bytes()).digest()).decode() == b64, f'empreinte npm invalide : {name}'
    print(f'{name}@{ver} vérifié ({algo})')
    return out

ST = WORK / 'stage' / 'codegraph-dev'; shutil.rmtree(ST, ignore_errors=True); ST.mkdir(parents=True)
shutil.copytree(SRC, ST / 'source', symlinks=True, ignore=shutil.ignore_patterns('.git', 'node_modules', 'target', 'prebuilds'))
(ST / 'source' / 'SOURCE_COMMIT.txt').write_text(f'{SOURCE_REPO}\n{SRC_SHA}\nversion {VERSION}\n')

# Node + npm, depuis le registre npm (empreintes vérifiées)
NODE = ST / 'node'
for name, ver, key in (('node-linux-x64', PK['node_version'], 'node'), ('npm', PK['npm_version'], 'npm')):
    t = npm_fetch(name, ver, WORK / 'dl' / f'{key}.tgz')
    d = WORK / 'x' / key; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    sh(f"tar -xzf '{t}' -C '{d}'")
    if key == 'node':
        (NODE / 'bin').mkdir(parents=True)
        shutil.copy2(d / 'package' / 'bin' / 'node', NODE / 'bin' / 'node'); (NODE / 'bin' / 'node').chmod(0o755)
        lic = d / 'package' / 'LICENSE'
        if lic.exists(): shutil.copy2(lic, NODE / 'LICENSE')
    else:
        shutil.copytree(d / 'package', NODE / 'lib' / 'npm')
(NODE / 'bin' / 'npm').write_text('#!/bin/sh\nexec "$(dirname "$0")/node" "$(dirname "$0")/../lib/npm/bin/npm-cli.js" "$@"\n')
(NODE / 'bin' / 'npm').chmod(0o755)

ENV_DEV = """export PATH="$D/codegraph-dev/node/bin:$PATH"
export npm_config_cache="$D/codegraph-dev/npm-cache" npm_config_update_notifier=false npm_config_audit=false npm_config_fund=false
export CODEGRAPH_TELEMETRY=0 DO_NOT_TRACK=1 CODEGRAPH_NO_UPDATE_CHECK=1 CODEGRAPH_NO_DAEMON=1 CODEGRAPH_NO_WATCH=1
"""
def env_cmd():
    return f"D='{WORK/'stage'}'; " + ENV_DEV.replace('\n', '; ')

# cache npm complet, rempli puis vérifié hors-ligne
BUILD = WORK / 'build'; shutil.rmtree(BUILD, ignore_errors=True); shutil.copytree(ST / 'source', BUILD, symlinks=True)
sh(env_cmd() + "npm ci --ignore-scripts", cwd=BUILD, timeout=1200)
shutil.rmtree(BUILD / 'node_modules')
sh(env_cmd() + "npm ci --offline --ignore-scripts && npm run build", cwd=BUILD, timeout=1200)

# Rust : crates vendorisées, puis compilation --offline du noyau (preuve que le vendor suffit)
os.environ['PATH'] = str(pathlib.Path.home() / '.cargo/bin') + ':' + os.environ['PATH']
if not shutil.which('cargo'):
    sh(f"curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain {PK['rust_version']}", timeout=900)
K = BUILD / 'codegraph-kernel'
sh(f"cargo vendor --locked '{ST}/vendor' >/dev/null", cwd=K, timeout=900)
def cargo_cfg(vendor):
    return f'[source.crates-io]\nreplace-with = "vendored-sources"\n[source.vendored-sources]\ndirectory = "{vendor}"\n'
cfg = WORK / 'cargo-vendor.toml'; cfg.write_text(cargo_cfg(ST / 'vendor'))
print('compilation du noyau (environ 5 min sur 2 cœurs)…', flush=True)
sh(f"cargo build --release --locked --offline --config '{cfg}'", cwd=K, timeout=3000)
(ST / 'kernel').mkdir()
node_lib = ST / 'kernel' / 'codegraph-kernel.node'
shutil.copy2(K / 'target/release/libcodegraph_kernel.so', node_lib)
sh(f"strip '{node_lib}'")
sh(env_cmd() + f"node -e \"require('{node_lib}'); console.log('noyau natif chargé')\"")
glibc = sh(f"objdump -T '{node_lib}' | grep -o 'GLIBC_[0-9.]*' | sort -Vu | tail -1", quiet=True)
print('glibc requise par le noyau :', glibc)

# cache npm : on ne garde que le contenu utile
shutil.rmtree(ST / 'npm-cache' / '_logs', ignore_errors=True)

(ST / 'exemple').mkdir()
(ST / 'exemple' / 'math.ts').write_text('export function add(a: number, b: number) { return a + b; }\nexport function total(xs: number[]) { return xs.reduce((s, x) => add(s, x), 0); }\n')
(ST / 'build.sh').write_text("""#!/bin/sh
# Recompile CodeGraph depuis le code récent, sans réseau. Usage : sh build.sh
set -eu
H=$(cd "$(dirname "$0")" && pwd)
. "$H/../env.sh"
mkdir -p "$H/source/codegraph-kernel/prebuilds/linux-x64"
cp "$H/kernel/codegraph-kernel.node" "$H/source/codegraph-kernel/prebuilds/linux-x64/"
cd "$H/source"
npm ci --offline --ignore-scripts
npm run build
echo "OK : node $H/source/dist/bin/codegraph.js"
""")

post = ('#!/bin/sh\nset -eu\nD=$1\n{ echo "D=\\"$D\\""; cat <<\'FIN\'\n' + ENV_DEV + 'FIN\n} > "$D/env.sh"\n'
        'printf \'[source.crates-io]\\nreplace-with = "vendored-sources"\\n[source.vendored-sources]\\ndirectory = "%s"\\n\' "$D/codegraph-dev/vendor" > "$D/codegraph-dev/cargo-vendor.toml"\n')
check = """. "$BUNDLE_DEST/env.sh"
H="$BUNDLE_DEST/codegraph-dev"
sh "$H/build.sh" >build.log 2>&1 || { tail -20 build.log; exit 1; }
mkdir p && cp "$H/exemple/math.ts" p/
cd p
node "$H/source/dist/bin/codegraph.js" init >/dev/null 2>&1
node "$H/source/dist/bin/codegraph.js" callers add | grep total >/dev/null
cd "$H/source"
npx --no-install vitest run __tests__/security.test.ts >"$HOME/test.log" 2>&1 || { tail -20 "$HOME/test.log"; exit 1; }
grep -E 'Tests ' "$HOME/test.log"
echo "OK : recompilation hors-ligne, indexation et security.test.ts"
"""
PKGDIR = WORK / 'pkg'; shutil.rmtree(PKGDIR, ignore_errors=True); (PKGDIR / 'data').mkdir(parents=True)
make_tar_xz(ST, PKGDIR / 'data' / 'codegraph-dev.tar.xz')
shutil.rmtree(BUILD, ignore_errors=True)
PKG_META = dict(
    title=f'CodeGraph {VERSION} — développement hors-ligne (commit {SRC_SHA[:8]})',
    description='Code récent, Node, cache npm, noyau Rust compilé et crates vendorisées : modifier, recompiler et tester sans réseau.',
    contents=['codegraph-dev/source', 'codegraph-dev/node (Node %s + npm)' % PK['node_version'], 'codegraph-dev/npm-cache',
              'codegraph-dev/kernel/codegraph-kernel.node (%s requise)' % glibc, 'codegraph-dev/vendor (crates Rust)', 'codegraph-dev/build.sh'],
    required_tools=[], check_cmd=check, post_setup=post,
    licenses_md=detect_license(SRC) + "- Node, npm, paquets npm et crates Rust : leurs licences propres, non auditées.\n",
    tested=['npm ci --offline puis npm run build', 'compilation --offline du noyau Rust à la construction', 'indexation et __tests__/security.test.ts'],
    not_tested=['la suite de tests complète (1112 fichiers)', 'recompilation du noyau sur la machine cible (Rust non inclus dans le paquet)', 'interface web et serveur MCP'],
    extra="""
## Développer
```sh
sh ~/pkgs/codegraph/dev/codegraph-dev/build.sh
. ~/pkgs/codegraph/dev/env.sh && cd ~/pkgs/codegraph/dev/codegraph-dev/source
npx --no-install vitest run __tests__/graph.test.ts
```
Indexer CodeGraph avec lui-même (carte interrogeable de son propre code, ~1 min 30, ~250 Mo) :
`node dist/bin/codegraph.js init` puis `node dist/bin/codegraph.js explore "..."`.

Recompiler le noyau, si `cargo` est présent sur la machine (la chaîne Rust n'est pas fournie) :
`cd codegraph-kernel && cargo build --release --offline --config ../../cargo-vendor.toml`
""")
