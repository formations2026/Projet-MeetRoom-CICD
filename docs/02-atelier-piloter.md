# Atelier 2 – Piloter et protéger (45 min)

**Objectif :** une branche `main` protégée par la CI, et un échec diagnostiqué de bout en bout : lecture du journal, relance, correction.

---

## Étape 1 – Ajouter les déclencheurs (10 min)

Dans `.github/workflows/ci.yml`, remplacez le bloc `on:` et ajoutez `concurrency` juste en dessous :

```yaml
on:
  push:
    branches: [main]
    tags: ["v*"]
    paths-ignore: ["docs/**", "**.md"]
  pull_request:
    branches: [main]
  schedule:
    - cron: "30 6 * * 1"        # lundi 6 h 30 UTC (1 h 30 à Montréal en hiver)
  workflow_dispatch:
    inputs:
      publier:
        description: "Publier l'image dans GHCR ?"
        type: boolean
        default: true

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

Puis, dans le job `image`, remplacez la ligne `PUBLIER` pour tenir compte du lancement manuel :

```yaml
    env:
      PUBLIER: ${{ github.event_name != 'pull_request' && (github.event_name != 'workflow_dispatch' || inputs.publier) }}
```

À comprendre :
- **`paths-ignore`** : modifier la documentation ne relance pas toute la CI.
- **`schedule`** : un scan chaque lundi, car de nouvelles failles sont publiées sans que votre code change. **cron est en UTC** : `30 6 * * 1` = lundi 6 h 30 UTC, soit 1 h 30 à Montréal en hiver. Le workflow planifié tourne sur la branche par défaut et peut être retardé aux heures chargées.
- **`workflow_dispatch`** : bouton **Run workflow** dans l'onglet Actions, avec une case « Publier l'image dans GHCR ? ».
- **`concurrency`** : un nouveau push sur la même branche annule le run précédent.

```powershell
git commit -am "ci: déclencheurs cron et manuel, concurrence" ; git push
```

Lancez le workflow à la main, sans publier :

```powershell
gh workflow run ci.yml -f publier=false
gh run watch
```

Ou dans l'interface : **Actions → CI MeetRoom → Run workflow**.

- [ ] Le run manuel apparaît avec l'événement `workflow_dispatch`, et les étapes de publication sont *skipped*.

---

## Étape 2 – Protéger `main` avec un ruleset (10 min)

**Settings → Rules → Rulesets → New ruleset → New branch ruleset**

| Champ | Valeur |
|---|---|
| Ruleset name | `protection-main` |
| Enforcement status | **Active** |
| Target branches | **Add target → Include default branch** |
| Restrict deletions | ✔ |
| Block force pushes | ✔ |
| Require a pull request before merging | ✔, *Required approvals* : **0** en formation (1 en équipe) |
| Require status checks to pass | ✔, *Add checks* : **test** et **image** ; cocher *Require branches to be up to date* |

Enregistrez avec **Create**.

> Les checks n'apparaissent dans la liste que s'ils ont déjà tourné au moins une fois : c'est le cas depuis l'atelier 1.

Testez la règle :

```powershell
git commit --allow-empty -m "test: push direct"
git push      # doit être refusé : "Changes must be made through a pull request"
git reset --hard HEAD~1
```

- [ ] Le push direct sur `main` est refusé.

---

## Étape 3 – Casser un test et constater le blocage (10 min)

```powershell
git switch -c feat/export-ical
```

Dans `app/main.py`, fonction `export_ical`, remplacez `media_type="text/calendar"` par `media_type="text/plain"` : c'est la régression à trouver.

```powershell
git commit -am "feat: export iCal (version boguée)" ; git push -u origin feat/export-ical
gh pr create --fill
```

Dans la PR : le check **test** est rouge, **image** est *skipped*, et le bouton de fusion affiche **Merging is blocked**.

- [ ] La PR est bloquée par la règle.

---

## Étape 4 – Lire le journal (5 min)

Dans l'interface : PR → **Details** à côté du check **test** → étape *Tests et couverture*. Cherchez la **première** erreur :

```text
FAILED tests/test_api.py::test_ical_export - AssertionError: assert False
E        +    where <built-in method startswith ...> = 'text/plain; charset=utf-8'.startswith
1 failed, 11 passed
```

Depuis le terminal :

```powershell
gh run list --branch feat/export-ical --limit 1
gh run view <id-du-run> --log-failed
```

Le rapport JUnit est aussi dans l'artefact `rapport-tests`, conservé grâce à `if: always()`.

- [ ] Vous avez identifié le test et la ligne en cause.

---

## Étape 5 – Relancer, puis corriger (10 min)

**a. Relancer le job en échec, sans rien changer :**

```powershell
gh run rerun <id-du-run> --failed
gh run watch
```

Le job échoue de nouveau. **Une relance rejoue le même commit** : elle sert pour un incident d'infrastructure (réseau, registre indisponible), pas pour un vrai bug.

Essayez aussi la relance avec journaux détaillés : bouton **Re-run jobs → Re-run failed jobs**, case **Enable debug logging**.

**b. Corriger :** remettez `media_type="text/calendar"`, puis

```powershell
git commit -am "fix: type MIME de l'export iCal" ; git push
```

La CI repart seule sur la PR. Quand **test** et **image** sont verts, fusionnez : `gh pr merge --squash --delete-branch`.

- [ ] PR verte, fusionnée ; une nouvelle image est publiée depuis `main`.

---

## Bonus – Voir la concurrence en action

Sur une branche avec une PR ouverte, poussez deux commits à quelques secondes d'intervalle. Dans l'onglet Actions, le premier run passe à **Cancelled** : `cancel-in-progress` a fait son travail.

## Questions pour le partage

1. À quelle heure locale votre cron s'exécutera-t-il cet été ?
2. Un administrateur peut-il contourner le ruleset ? Où le voit-on (*Bypass list*) ?
3. Quand faut-il relancer plutôt que corriger ?
