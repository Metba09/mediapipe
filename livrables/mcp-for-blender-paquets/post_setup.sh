#!/bin/sh
# Après extraction : venv sur le Python embarqué, installation hors-ligne, bibliothèques manquantes, lanceur bmcp.
set -eu
DEST=$1
PY="$DEST/python/bin/python3"
if [ ! -e "$DEST/.pip-ok" ]; then
  rm -rf "$DEST/venv"
  "$PY" -m venv "$DEST/venv"
  "$DEST/venv/bin/pip" install -q --no-index --disable-pip-version-check --no-deps \
      --find-links "$DEST/wheels" --find-links "$DEST/_archives" -r "$DEST/app/requirements-lock.txt"
  : > "$DEST/.pip-ok"
fi
# Ne lier que les bibliothèques que le système n'a pas (ne jamais masquer celles de la machine).
rm -rf "$DEST/syslib"; mkdir -p "$DEST/syslib"
KNOWN=$( (command -v ldconfig >/dev/null && ldconfig -p) || /sbin/ldconfig -p 2>/dev/null || true)
for f in "$DEST"/app/syslib/*.so.*; do
  n=$(basename "$f")
  printf '%s\n' "$KNOWN" | grep -qF "$n " || ln -s "$f" "$DEST/syslib/$n"
done
cat > "$DEST/env.sh" <<EOT
export PATH="$DEST/bin:$DEST/venv/bin:\$PATH"
export LD_LIBRARY_PATH="$DEST/syslib\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
export DISABLE_TELEMETRY=true
export BLENDERMCP_NO_UPDATE_CHECK=1
EOT
mkdir -p "$DEST/bin"
cat > "$DEST/bin/bmcp" <<EOT
#!/bin/sh
. "$DEST/env.sh"
exec "$DEST/venv/bin/python" "$DEST/app/runtime/bmcp.py" "\$@"
EOT
chmod +x "$DEST/bin/bmcp"
. "$DEST/env.sh"
"$DEST/venv/bin/python" -c 'import bpy; print("Blender", bpy.app.version_string, "prêt")'
