# motion-skills — notebook Colab de mise en paquet (2026-12-29)

Source : iart-ai/motion-skills @ eaa73411. Cible : branche `motion-skills-studio` de `Metba09/Package-motion-skills` (dépôt privé à créer).

- `01_motion_skills_studio.ipynb` : notebook à exécuter dans Colab (secret `GITHUB_TOKEN`).
- `spec.json`, `studio.custom.py` : sources du notebook (générateur du skill repo-vers-paquets-colab).

Version 2 (après audit) : plus aucun dpkg à l'installation (39 bibliothèques embarquées en repli), test d'habillage corrigé,
probe-mp4.sh corrigé dans le paquet, mention « réseau coupé » conditionnelle.
Testé hors Colab (Ubuntu 24.04) : notebook entier avec dépôt distant factice, rendus réseau coupé, repli avec bibliothèques système masquées.
Non testé : Colab, téléchargement de Chromium (préchargé), vrai sandbox de Chat.
