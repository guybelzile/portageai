---
applyTo: 'tests/**/*.py'
---
# Python tests

* Réutiliser les fixtures depuis `tests/conftest.py` au lieu de dupliquer la configuration.
* Nommer les tests `test_<behavior>_<condition>`.
* Après une modification, lancer les tests ciblés avec `uv run pytest <chemin_du_test>`; si aucun test pertinent n'existe, lancer la vérification adaptée au changement et signaler ce qui n'a pas été vérifié.
