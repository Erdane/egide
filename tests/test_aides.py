"""Les aides : des fiches complètes et sourcées, filtrées par pays, âge et situation."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from egide import aides
from egide.app import creer_app
from egide.plafonds import PLAFONDS

NOEL = date(2026, 12, 25)
CHAMPS = {"cle", "nom", "nom_local", "theme", "resume", "montant", "montant_max_an", "conditions", "revenus", "residence", "age_min",
          "age_max", "age_note", "profils", "exige", "demarche", "organisme", "lien", "telephone", "delai", "cumul", "etat", "fin",
          "a_venir", "source_url", "source_date", "statut", "note"}


def cles(reponse: dict) -> set[str]:
    return {a["cle"] for t in reponse["themes"] for a in t["aides"]}


def test_chaque_fiche_est_complete_et_sourcee():
    themes = {t[0] for t in aides.THEMES}
    vues = set()
    for pays in aides.PAYS:
        for a in aides.aides(pays):
            assert set(a) == CHAMPS, a["cle"]
            assert a["cle"].startswith(pays + "-") and a["cle"] not in vues, a["cle"]
            vues.add(a["cle"])
            assert a["nom"] and a["resume"] and a["demarche"] and a["theme"] in themes, a["cle"]
            assert a["lien"].startswith("http") and a["source_url"].startswith("http") and a["source_date"], a["cle"]
            assert a["etat"] in {"ouvert", "ferme", "annonce"} and a["statut"] in {"officiel", "a-verifier"}, a["cle"]
            assert a["profils"] and set(a["profils"]) <= aides.CLES_PROFILS | {"tous"}, a["cle"]
            assert set(a["exige"]) <= set(a["profils"]), a["cle"]
            assert not a["fin"] or date.fromisoformat(a["fin"]), a["cle"]
    assert len(vues) == 259


def test_l_age_ouvre_et_ferme():
    # le RSA commence à 25 ans, Mobili-Jeune s'arrête avant 30, l'aide au loyer espagnole va jusqu'à 35 compris
    a29, a30 = (cles(aides.chercher("fr", n, set(), NOEL)) for n in (29, 30))
    assert "fr-rsa" in a29 and "fr-mobili-jeune" in a29 and "fr-mobili-jeune" not in a30
    assert "es-alquiler-emancipacion-joven" in cles(aides.chercher("es", 35, {"locataire"}, NOEL))


def test_la_situation_filtre():
    salarie = cles(aides.chercher("fr", 30, {"salarie"}, NOEL))
    assert "fr-prime-activite" in salarie
    # un congé parental sans enfant, une aide d'agent de l'État sans l'être : pas montrés
    assert not salarie & {"fr-prepare", "fr-conge-paternite", "fr-aide-installation-fonctionnaire", "fr-apl"}
    # attendre un enfant ouvre aussi les aides des parents
    assert {"fr-conge-paternite", "fr-prime-naissance"} <= cles(aides.chercher("fr", 30, {"salarie", "enceinte"}, NOEL))


def test_les_aides_qui_visent_la_situation_passent_devant():
    r = aides.chercher("fr", 30, {"salarie", "locataire"}, NOEL)
    for t in r["themes"]:
        vises = [a["vise"] for a in t["aides"]]
        assert vises == sorted(vises, reverse=True), t["cle"]


def test_une_aide_se_ferme_toute_seule():
    choix = {"salarie"}
    avant, apres = aides.chercher("fr", 30, choix, NOEL), aides.chercher("fr", 30, choix, date(2027, 1, 1))
    assert "fr-aide-grands-rouleurs" in avant["bientot"] and "fr-aide-grands-rouleurs" in cles(avant)
    assert "fr-aide-grands-rouleurs" not in cles(apres) and not apres["bientot"].count("fr-aide-grands-rouleurs")
    assert "fr-aide-grands-rouleurs" in {a["cle"] for a in apres["a_part"]}
    assert aides.chercher("fr", 30, choix, date(2026, 12, 31))["total"] == avant["total"]      # le dernier jour compte


@pytest.fixture
def client(tmp_path):
    return TestClient(creer_app(tmp_path), base_url="http://localhost:3009")


def test_api_et_page(client):
    r = client.get("/api/aides", params={"pays": "es", "age": 30, "profils": "salarie,locataire"}).json()
    assert r["total"] == len(cles(r)) > 20 and len(r["situations"]) == len(aides.PROFILS)
    assert client.get("/api/aides", params={"pays": "it"}).status_code == 422
    assert client.get("/api/aides", params={"age": 12}).status_code == 422
    assert client.get("/api/aides", params={"profils": "pirate"}).status_code == 422
    for page in ("/", "/aides"):
        t = client.get(page).text
        assert 'href="/commun.css"' in t and 'href="/aides"' in t
    assert "--laiton" in client.get("/commun.css").text
    assert "Revenus" in client.get("/revenus.js").text


def test_les_plafonds_viennent_des_fiches():
    fiches = {a["cle"]: a for pays in aides.PAYS for a in aides.aides(pays)}
    for cle, p in PLAFONDS.items():
        texte = re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3})", "", fiches[cle]["revenus"])
        lus = {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:,\d+)?", texte)}
        bornes = [b for v in (p["seul"], p["couple"]) if v for b in v if b is not None]
        assert set(map(float, bornes)) <= lus, (cle, set(bornes) - lus)
        assert p["base"] in {"rfr", "part", "net", "brut"} and not (p["varie"] == "" and None in p["seul"]), cle
        assert p["mois"] == ("par mois" in fiches[cle]["revenus"] and p["seul"][0] < 3000), cle


NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="node absent")
def test_le_salaire_face_aux_plafonds():
    """Des salaires inventés, comparés dans le vrai fichier de la page."""
    fichier = Path(aides.__file__).parent / "static" / "revenus.js"
    code = """
    const R = require(process.argv[1]), P = JSON.parse(process.argv[2]);
    const a = (cle, net, mois, ...choix) => R.avis(P[cle], R.estimer(cle.slice(0, 2), net, mois), new Set(choix))?.etat ?? null;
    console.log(JSON.stringify({
      lus: ["2 000", "2.000 €", "2000,50", "2\u202f000", "", "abc", "-5", "0", "900000"].map(R.lireMontant),
      repere: Math.round(R.estimer("fr", 2050, 12).an.rfr),
      lep: [1500, 2060, 3000].map((n) => a("fr-lep", n, 12)),
      treizieme: [12, 13].map((m) => a("fr-lep", 1950, m)),
      ptz: [2000, 3200, 6000].map((n) => a("fr-ptz", n, 12)),
      couple: [2000, 6000].map((n) => a("fr-lep", n, 12, "couple")), parent: a("fr-lep", 3000, 12, "parent"),
      primes: [0, 9000].map((x) => ["fr-lep", "fr-rsa"].map((c) => R.avis(P[c], R.estimer("fr", c === "fr-rsa" ? 500 : 1500, 12, x), new Set()).etat)),
      mensuel: [12, 14].map((m) => a("es-subsidio-cotizaciones-insuficientes", 700, m)), perso: a("es-deduction-bas-salaires", 3000, 12, "couple"),
      naissance: a("fr-prime-naissance", 9000, 12, "parent"), sans: a("fr-prime-activite", 2000, 12),
    }));"""
    r = json.loads(subprocess.run([NODE, "-e", code, str(fichier), json.dumps(PLAFONDS)], capture_output=True, text=True, check=True).stdout)
    assert r["lus"] == [2000, 2000, 2000.5, 2000, None, None, None, None, None]
    assert abs(r["repere"] - 22770) < 22770 * 0.02            # le repère officiel de l'aide « grands rouleurs »
    assert r["lep"] == ["passe", "limite", "depasse"] and r["treizieme"] == ["passe", "limite"]
    assert r["ptz"] == ["passe", "varie", "depasse"]
    assert r["couple"] == ["foyer", "depasse"] and r["parent"] == "foyer"      # on n'écarte rien sans connaître le foyer
    assert r["primes"] == [["passe", "passe"], ["depasse", "passe"]]           # une prime compte dans l'année, pas dans le mois
    assert r["mensuel"] == ["passe", "passe"] and r["perso"] == "depasse"
    assert r["naissance"] == "varie" and r["sans"] is None


def test_le_salaire_ne_part_pas():
    page = (Path(aides.__file__).parent / "static" / "aides.html").read_text(encoding="utf-8")
    envois = re.findall(r"fetch\(([^)]*)\)|URLSearchParams\(\{([^}]*)\}", page)
    assert envois and not any("salaire" in "".join(e).lower() or "S.mois" in "".join(e) for e in envois)


def test_les_reponses_preparees_ne_se_montrent_qu_a_leur_compte(client, tmp_path):
    assert client.get("/api/aides/depart").json() == {"depart": None}
    ident = client.get("/api/etat").json()["profil"]["id"]
    (tmp_path / "data" / "aides-depart.json").write_text(json.dumps({
        "version": "essai-1", "profil": ident, "comptes": ["Moi@exemple.fr"], "source": "un essai", "pays": "fr", "salaire": 1234,
        "mois": 13, "primes": 100, "choix": ["salarie"]}), encoding="utf-8")
    lu = client.get("/api/aides/depart").json()["depart"]
    assert lu["salaire"] == 1234 and lu["nom"] and "comptes" not in lu
    assert client.get("/api/aides/depart", params={"profil": ident + 1}).json()["depart"] is None
    par_tailscale = {"x-forwarded-for": "100.64.0.9"}
    for entetes, vu in (({}, False), ({"tailscale-user-login": "autre@exemple.fr"}, False), ({"tailscale-user-login": "moi@exemple.fr"}, True)):
        r = client.get("/api/aides/depart", headers=par_tailscale | entetes).json()["depart"]
        assert (r is not None) is vu, entetes
