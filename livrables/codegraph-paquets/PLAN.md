# Plan — codegraph → Metba09/Package-codegraph

Source : https://github.com/colbymchenry/codegraph.git @ 79c6674298221bc35e46b06aefbb0de7ccdab8e3

| # | Notebook | Branche | Type |
|---|---|---|---|
| 1 | `01_codegraph_runtime.ipynb` | `codegraph-runtime` | custom |
| 2 | `02_codegraph_dev.ipynb` | `codegraph-dev` | custom |

**Avant de lancer** (une seule fois pour les 2 notebooks)
1. Créer le dépôt `https://github.com/Metba09/Package-codegraph` — **privé recommandé** (vérifier la licence de `codegraph` avant toute redistribution publique).
2. Créer un jeton GitHub *fine-grained* (**Contents : lecture/écriture**, limité à ce dépôt, durée courte) et le stocker dans **Secrets Colab** (icône 🔑 de la barre latérale gauche) sous le nom `GITHUB_TOKEN`, **Accès au notebook** activé (à refaire dans chaque notebook). Le jeton n'est jamais écrit dans une cellule ni dans une URL.
3. Exécuter les cellules **de haut en bas**. Chaque notebook pousse **sa propre branche** puis met à jour le catalogue (branche `main`).

| # | Paquet | Branche | Type | Contenu |
|---|---|---|---|---|
| 1 | `runtime` | `codegraph-runtime` | custom | CodeGraph officiel 1.6.7 linux-x64 (Node inclus), prêt à l'emploi |
| 2 | `dev` | `codegraph-dev` | custom | code récent + Node 22 + cache npm + noyau Rust compilé + crates vendorisées |

Les notebooks sont **indépendants** : on peut n'en lancer qu'un. Relancer un notebook écrase sa branche.
