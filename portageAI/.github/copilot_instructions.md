# Instructions de développement

## Environnement et dépendances

- Utiliser `uv` pour gérer l'environnement, les dépendances et lancer les commandes Python.
- Synchroniser l'environnement avec `uv sync` après une modification des dépendances.
- Modifier les dépendances avec `uv add <paquet>` ou `uv add --dev <paquet>` plutôt qu'avec `pip`.
- Garder `uv.lock` synchronisé avec `pyproject.toml`.
- Utiliser `uv run <commande>` pour lancer les outils et les tests dans l'environnement du projet.

## Structure et qualité du code

- Respecter la structure existante sous `src/` et les responsabilités de chaque module; garder les routes HTTP dans `cli/src/portageai_cli` et la logique d'agent dans `portageai/src/portageai`.
- Préférer des changements ciblés, des annotations de types et les conventions déjà présentes.
- Ne pas ajouter de dépendance ou de nouvelle couche d'abstraction sans nécessité.
- Ne jamais ajouter de clés API ni d'autres secrets au code ou aux fichiers suivis par Git.
- Écrire les tests en pytest regroupé en objet

## Programmation orientée objet

- Utiliser des classes lorsque des données et leur comportement sont liés, ou lorsqu'un objet doit protéger un état et ses invariants.
- Donner à chaque classe une responsabilité claire; préférer la composition à l'héritage lorsque cela simplifie les dépendances.
- Garder les fonctions simples et sans état comme fonctions; ne pas créer de classes uniquement pour encapsuler quelques fonctions sans état.
- Éviter les classes trop générales, les hiérarchies profondes et les abstractions qui ne répondent pas à un besoin concret.

## Gestion des erreurs

- Valider les entrées aux frontières du système et signaler les erreurs avec un message explicite et exploitable.
- Intercepter uniquement les exceptions attendues; éviter les captures générales qui masquent la cause ou poursuivent comme si l'opération avait réussi.
- Lorsqu'une exception est traduite, préserver sa cause avec `raise ... from exc` et ajouter le contexte utile.
- Ne pas remplacer un échec par une valeur par défaut silencieuse; respecter le format d'erreur déjà utilisé par le module ou l'API.
- Ne jamais exposer de secrets ni de données sensibles dans les messages d'erreur ou les journaux.

## Tests, lint et formatage

- Après une modification, lancer les tests ciblés avec `uv run pytest <chemin_du_test>`; si aucun test pertinent n'existe, lancer la vérification adaptée au changement et signaler ce qui n'a pas été vérifié.
- Utiliser le linter et le formateur configurés par le projet avant de conclure qu'une modification est prête.
- Utiliser `uv run ruff check --fix .` et `uv run ruff format --check .` pour normaliser le code source.
