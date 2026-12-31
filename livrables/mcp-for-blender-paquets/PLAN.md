# Plan — mcp-for-blender → Metba09/Package-mcp-for-blender

Source : https://github.com/ahujasid/mcp-for-blender.git @ b4b723bbe1f26c3c24ac14802c31eabddc50b0d9

| # | Notebook | Branche | Type |
|---|---|---|---|
| 1 | `01_mcp_for_blender_full.ipynb` | `mcp-for-blender-full` | custom |

**Avant de lancer** (une seule fois pour les 1 notebooks)
1. Créer le dépôt `https://github.com/Metba09/Package-mcp-for-blender` — **privé recommandé** (vérifier la licence de `mcp-for-blender` avant toute redistribution publique).
2. Créer un jeton GitHub *fine-grained* (**Contents : lecture/écriture**, limité à ce dépôt, durée courte) et le stocker dans **Secrets Colab** (icône 🔑 de la barre latérale gauche) sous le nom `GITHUB_TOKEN`, **Accès au notebook** activé (à refaire dans chaque notebook). Le jeton n'est jamais écrit dans une cellule ni dans une URL.
3. Exécuter les cellules **de haut en bas**. Chaque notebook pousse **sa propre branche** puis met à jour le catalogue (branche `main`).

| # | Paquet | Branche | Type | Contenu |
|---|---|---|---|---|
| 1 | `full` | `mcp-for-blender-full` | custom | Blender sans écran + serveur MCP, autonome et hors-ligne |

Les notebooks sont **indépendants** : on peut n'en lancer qu'un. Relancer un notebook écrase sa branche.
