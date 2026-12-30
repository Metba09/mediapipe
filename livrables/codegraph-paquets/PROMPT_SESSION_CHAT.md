# CodeGraph en session de Chat Claude.ai

À coller dans une nouvelle conversation, **après** avoir exécuté les notebooks dans Colab.
Le dépôt `Metba09/Package-codegraph` est privé : la session doit pouvoir le lire (dépôt rattaché ou jeton à lecture seule).
Sinon, télécharger la branche en ZIP sur GitHub et la joindre à la conversation.

---
Installe CodeGraph sans Claude Code depuis mon dépôt, sans rien télécharger d'autre :

```sh
git clone --depth 1 -b codegraph-runtime https://github.com/Metba09/Package-codegraph pkg-runtime
sh pkg-runtime/scripts/setup.sh  ~/pkgs/codegraph/runtime
sh pkg-runtime/scripts/check.sh  ~/pkgs/codegraph/runtime
. ~/pkgs/codegraph/runtime/env.sh
```
Puis indexe mon projet (`cd projet && codegraph init`) et réponds avec `codegraph explore`, `callers`, `callees`, `impact`,
en citant fichier:ligne.

Pour modifier CodeGraph lui-même : même procédure avec la branche `codegraph-dev`, puis
`sh ~/pkgs/codegraph/dev/codegraph-dev/build.sh`.
