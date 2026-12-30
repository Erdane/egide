"""Les aides publiques de la France et de l'Espagne, pour une personne de 25 à 35 ans.

Les fiches sont dans `donnees/aides-fr.json` et `donnees/aides-es.json`, une par ligne. Chacune cite la page
officielle où elle a été lue (`source_url`, `source_date`). `statut` vaut « officiel », ou « a-verifier » quand la
page n'a pas pu être relue ou qu'elle est ancienne. Aides nationales seulement : ni régions, ni communes.

`profils` dit à qui l'aide s'adresse (« tous » : à tout le monde) ; `exige` les situations sans lesquelles elle n'a
pas de sens (un congé parental sans enfant) : il en faut au moins une.
"""
from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from .plafonds import PLAFONDS

DONNEES = Path(__file__).parent / "donnees"
PAYS = {"fr": "France", "es": "Espagne"}
AGE_MIN, AGE_MAX = 25, 35
BIENTOT = 45          # jours avant la fin d'une aide où elle passe en tête

THEMES = [
    ("revenus", "Revenus"),
    ("logement", "Louer un logement"),
    ("achat-logement", "Acheter un logement"),
    ("energie-travaux", "Énergie et travaux"),
    ("emploi", "Trouver un emploi"),
    ("chomage", "Chômage"),
    ("formation-etudes", "Études et formation"),
    ("entreprise", "Créer son activité"),
    ("famille", "Enfants et famille"),
    ("sante", "Santé"),
    ("handicap", "Handicap, maladie, aidants"),
    ("transport", "Transports et voiture"),
    ("impots", "Impôts et épargne"),
    ("mobilite", "Entre la France, l'Espagne et l'Europe"),
    ("culture-vacances", "Culture et vacances"),
    ("justice-urgence", "Justice et coups durs"),
]
PROFILS = [
    ("salarie", "J'ai un emploi"),
    ("demandeur-emploi", "Je cherche un emploi"),
    ("independant", "Je suis à mon compte"),
    ("createur", "Je crée une entreprise"),
    ("etudiant", "J'étudie"),
    ("alternant", "Je suis en alternance"),
    ("fonctionnaire", "Je travaille pour l'État"),
    ("bas-revenus", "J'ai de petits revenus"),
    ("locataire", "Je loue mon logement"),
    ("futur-proprietaire", "Je veux acheter"),
    ("proprietaire", "Je suis propriétaire"),
    ("couple", "Je vis en couple"),
    ("enceinte", "J'attends un enfant"),
    ("parent", "J'ai un enfant"),
    ("parent-isole", "J'élève seul(e) un enfant"),
    ("handicap", "J'ai un handicap"),
    ("malade", "J'ai une maladie longue"),
    ("aidant", "J'aide un proche malade"),
    ("installe-depuis-peu", "Je viens d'arriver"),
]
CLES_PROFILS = {p[0] for p in PROFILS}
# Une situation en entraîne d'autres : on élève seul un enfant, donc on a un enfant
ENTRAINE = {"parent-isole": {"parent"}, "enceinte": {"parent"}}


@lru_cache
def aides(pays: str) -> tuple[dict, ...]:
    return tuple(json.loads((DONNEES / f"aides-{pays}.json").read_text(encoding="utf-8")))


def etat_du_jour(aide: dict, jour: date) -> str:
    """« ouvert », « annonce » ou « ferme » : une aide dont la date de fin est passée se ferme toute seule."""
    if aide["etat"] == "ouvert" and aide["fin"] and date.fromisoformat(aide["fin"]) < jour:
        return "ferme"
    return aide["etat"]


def convient(aide: dict, age: int, choix: set[str]) -> bool:
    """L'aide s'adresse-t-elle à une personne de cet âge, dans ces situations ? Sans situation : on garde tout."""
    if (aide["age_min"] or 0) > age or (aide["age_max"] or 999) < age:
        return False
    if not choix:
        return True
    choix = choix.union(*(ENTRAINE.get(c, set()) for c in choix))
    if aide["exige"] and not choix & set(aide["exige"]):
        return False
    return "tous" in aide["profils"] or bool(choix & set(aide["profils"]))


def chercher(pays: str, age: int, choix: set[str], jour: date) -> dict:
    """Les aides qui conviennent, rangées par thème : d'abord celles qui visent la situation, puis les plus élevées."""
    gardees, bientot, a_part = {}, [], []
    for a in aides(pays):
        if not convient(a, age, choix):
            continue
        fiche = {**a, "etat": etat_du_jour(a, jour), "vise": bool(choix & set(a["profils"])),
                 "jours_restants": (date.fromisoformat(a["fin"]) - jour).days if a["fin"] else None,
                 "derniere_annee": a["age_max"] == age, "plafond": PLAFONDS.get(a["cle"])}
        if fiche["etat"] != "ouvert":
            a_part.append(fiche)
            continue
        gardees.setdefault(a["theme"], []).append(fiche)
        if fiche["jours_restants"] is not None and fiche["jours_restants"] <= BIENTOT:
            bientot.append(a["cle"])
    for liste in gardees.values():
        liste.sort(key=lambda f: (not f["vise"], -(f["montant_max_an"] or 0)))
    return {"pays": pays, "age": age, "total": sum(map(len, gardees.values())), "bientot": bientot, "a_part": a_part,
            "themes": [{"cle": cle, "titre": titre, "aides": gardees[cle]} for cle, titre in THEMES if cle in gardees]}
