"""Tests d'Égide : le catalogue est cohérent, l'amorce crée le profil, l'API recopie, règle et analyse."""
from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient

from egide import catalogue
from egide.app import analyse, creer_app, reflexes


# --- le catalogue ------------------------------------------------------------------------
def test_chaque_garantie_est_rangee_et_sourcee():
    for cle, p in catalogue.PRODUITS.items():
        assert p["droits"] and p["source_url"].startswith("https://") and p["source_date"], cle
        for g in p["droits"]:
            assert g["situations"] and set(g["situations"]) <= catalogue.CLES_SITUATIONS, g["cle"]
            assert g["statut"] in {"notice", "source-tierce", "typique", "piste"}, g["cle"]
            assert g["titre"] and g["resume"], g["cle"]
    cles = [g["cle"] for p in catalogue.PRODUITS.values() for g in p["droits"]]
    assert len(cles) == len(set(cles))


def test_reflexes_et_situations_coherents():
    assert set(catalogue.REFLEXES) <= catalogue.CLES_SITUATIONS
    for options in catalogue.REFLEXES.values():
        for requis, texte in options:
            assert requis <= set(catalogue.PRODUITS) and texte


def test_les_numeros_sont_bien_formes():
    # un numéro mal recopié est pire qu'aucun : chaque numéro du catalogue a 10 chiffres (ou +33 et 9 chiffres)
    for p in catalogue.PRODUITS.values():
        for g in p["droits"]:
            for n in re.findall(r"(\+33\s?\d(?:[\s.]?\d{2}){4}|0\s?\d{3}(?:\s?\d{3}){2}|0\d(?:\s?\d{2}){4})", g["contact"]):
                chiffres = re.sub(r"\D", "", n)
                assert len(chiffres) == (11 if n.startswith("+33") else 10), (g["cle"], n)


# --- l'analyse -----------------------------------------------------------------------------
def contrats_de(*produits):
    sortie = []
    for i, k in enumerate(produits):
        p = catalogue.PRODUITS[k]
        sortie.append({"id": i, "produit": k, "nom": p["nom"], "fournisseur": p["fournisseur"],
                       "droits": [dict(g) for g in p["droits"]]})
    return sortie


def test_doublons_et_trous():
    c = contrats_de("bred-visa-classic", "boursobank-ultim", "bred-habitation")
    a = analyse(c)
    medical = next(d for d in a["doublons"] if d["theme"] == "frais-medicaux-etranger")
    assert medical["meilleur"] == "BoursoBank Carte Visa Ultim"
    assert {d["theme"] for d in a["doublons"]} >= {"rc", "fraude-carte", "caution-penale"}
    assert {t["theme"] for t in a["trous"]} == {"achats", "prevoyance"}    # la protection juridique est dans l'habitation
    # une garantie marquée absente ne compte plus
    for g in c[2]["droits"]:
        g["statut"] = "absent"
    assert "protection-juridique" in {t["theme"] for t in analyse(c)["trous"]}


def test_le_reflexe_depend_des_contrats():
    seul = reflexes(contrats_de("boursobank-ultim"))
    deux = reflexes(contrats_de("boursobank-ultim", "bred-visa-classic"))
    assert "11 000 €" in deux["sante-etranger"] and "11 000 €" not in seul["sante-etranger"]
    assert "panne" not in seul


# --- l'API ---------------------------------------------------------------------------------
@pytest.fixture
def client_vide(tmp_path):
    return TestClient(creer_app(tmp_path), base_url="http://localhost:3009")


@pytest.fixture
def client(client_vide):
    """Le dossier de départ, rempli avec tout le catalogue."""
    pid = client_vide.get("/api/etat").json()["profils"][0]["id"]
    for produit in catalogue.PRODUITS:
        client_vide.post("/api/contrats", json={"profil": pid, "produit": produit})
    return client_vide


def test_amorce_et_etat(client_vide):
    client = client_vide
    e = client.get("/api/etat").json()
    assert [p["nom"] for p in e["profils"]] == ["Mon dossier"] and e["contrats"] == []     # un dossier vide
    pid = e["profils"][0]["id"]
    for produit in catalogue.PRODUITS:
        assert client.post("/api/contrats", json={"profil": pid, "produit": produit}).status_code == 200
    e = client.get(f"/api/etat?profil={pid}").json()
    assert {c["produit"] for c in e["contrats"]} == set(catalogue.PRODUITS)
    assert sum(len(c["droits"]) for c in e["contrats"]) == sum(len(p["droits"]) for p in catalogue.PRODUITS.values())
    assert "voyage" in e["reflexes"] and e["analyse"]["doublons"]


def test_verifier_absent_annuler(client):
    e = client.get("/api/etat").json()
    g = next(g for c in e["contrats"] for g in c["droits"] if g["cle"] == "hab-rc")
    assert g["statut"] == "typique" and g["statut_origine"] == "typique"
    assert client.patch(f"/api/garanties/{g['id']}", json={"statut": "verifie", "notes": "page 12"}).json()["statut"] == "verifie"
    assert client.patch(f"/api/garanties/{g['id']}", json={"statut": "n'importe"}).status_code == 422
    retour = client.patch(f"/api/garanties/{g['id']}", json={"statut": "typique"}).json()
    assert retour["statut"] == "typique" and retour["notes"] == "page 12"


def test_profil_contrat_et_garantie_ajoutes(client):
    pid = client.post("/api/profils", json={"nom": "Moi"}).json()["id"]
    assert client.post("/api/contrats", json={"profil": pid, "produit": "inconnu"}).status_code == 422
    cid = client.post("/api/contrats", json={"profil": pid, "nom": "Carte Gold", "fournisseur": "Banque test", "type": "carte"}).json()["id"]
    client.post("/api/garanties", json={"contrat": cid, "titre": "Garantie achats", "situations": ["carte", "pas-une-situation"],
                                        "plafond": "1 500 €"})
    client.post("/api/contrats", json={"profil": pid, "produit": "camieg"})
    e = client.get(f"/api/etat?profil={pid}").json()
    assert e["profil"]["nom"] == "Moi" and len(e["contrats"]) == 2
    perso = e["contrats"][0]["droits"][0]
    assert perso["statut"] == "perso" and perso["situations"] == ["carte"]
    client.delete(f"/api/contrats/{cid}")
    assert len(client.get(f"/api/etat?profil={pid}").json()["contrats"]) == 1


def test_echeance_et_agenda(client):
    e = client.get("/api/etat").json()
    c = e["contrats"][0]
    assert c["echeance"] == "" and c["preavis"] == 0
    assert client.get(f"/api/contrats/{c['id']}/echeance.ics").status_code == 404           # pas encore d'échéance
    assert client.patch(f"/api/contrats/{c['id']}", json={"echeance": "31/12/2026"}).status_code == 422
    assert client.patch(f"/api/contrats/{c['id']}", json={"preavis": 400}).status_code == 422
    assert client.patch(f"/api/contrats/{c['id']}", json={"echeance": "2027-13-45"}).status_code == 422
    r = client.patch(f"/api/contrats/{c['id']}", json={"echeance": "2027-03-01", "echeance_sorte": "renouvellement", "preavis": 60,
                                                         "reference": "Contrat; n°12,3"})
    assert r.status_code == 200
    c = next(x for x in client.get("/api/etat").json()["contrats"] if x["id"] == c["id"])
    assert (c["echeance"], c["echeance_sorte"], c["preavis"]) == ("2027-03-01", "renouvellement", 60)
    r = client.get(f"/api/contrats/{c['id']}/echeance.ics")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/calendar")
    assert r.headers["content-disposition"].startswith('attachment; filename="echeance-') and r.headers["content-disposition"].endswith('.ics"')
    texte = r.text
    assert "DTSTART;VALUE=DATE:20261231" in texte                     # 1er mars 2027 moins 60 jours : le jour où agir
    assert "SUMMARY:Dernier jour pour résilier ou renégocier" in texte and "RRULE:FREQ=YEARLY" in texte
    assert texte.count("BEGIN:VALARM") == 2 and "TRIGGER:-P30D" in texte and "TRIGGER:-P7D" in texte
    assert "Contrat\; n°12\\,3" in texte and texte.endswith("END:VCALENDAR\r\n") and "\r\n" in texte
    client.patch(f"/api/contrats/{c['id']}", json={"echeance": "", "echeance_sorte": "", "preavis": 0})
    assert client.get(f"/api/contrats/{c['id']}/echeance.ics").status_code == 404           # effacée


def test_echeance_d_une_carte_sans_preavis(client):
    c = client.get("/api/etat").json()["contrats"][0]
    client.patch(f"/api/contrats/{c['id']}", json={"echeance": "2028-09-30", "echeance_sorte": "carte"})
    texte = client.get(f"/api/contrats/{c['id']}/echeance.ics").text
    assert "DTSTART;VALUE=DATE:20280930" in texte and "SUMMARY:Expiration de la carte" in texte and "RRULE" not in texte


def test_les_anciennes_bases_recoivent_les_echeances(tmp_path):
    import sqlite3
    from egide.base import Base
    base = Base(tmp_path / "e.db")
    base.cx.execute("ALTER TABLE contrats DROP COLUMN echeance")
    base.cx.close()
    base = Base(tmp_path / "e.db")
    assert "echeance" in {l[1] for l in base.cx.execute("PRAGMA table_info(contrats)")}


def test_un_nom_de_site_etranger_est_refuse(tmp_path):
    # « DNS rebinding » : une page fait pointer son domaine vers ce PC et lit Égide comme son propre site
    from egide.app import hote_permis
    client = TestClient(creer_app(tmp_path), base_url="http://localhost:3009")
    assert client.get("/api/etat").status_code == 200
    r = client.get("/api/etat", headers={"host": "piege.example:3009"})
    assert r.status_code == 421 and "localhost" in r.text
    assert client.get("/api/etat", headers={"host": "pc.tail1234.ts.net:10004", "x-forwarded-for": "100.101.102.103",
                                           "tailscale-user-login": "moi@exemple.fr"}).status_code == 200
    for bon in ("localhost", "127.0.0.1:3009", "[::1]:3009", "PC.tail1234.TS.NET"):
        assert hote_permis(bon), bon
    for mauvais in (None, "", "piege.example", "ts.net.piege.example", "localhost.piege.example", "127.0.0.1@piege.example",
                    "pc.ts.net:abc", "a b.ts.net"):
        assert not hote_permis(mauvais), mauvais
    lignes = [json.loads(l) for l in (tmp_path / "logs" / "acces.jsonl").read_text().splitlines()]
    assert lignes[-2]["s"] == 421 and lignes[-2]["hote"] == "piege.example:3009"
    assert lignes[-1]["src"] == "tailscale" and lignes[-1]["qui"] == "moi@exemple.fr"
    assert "qui" not in lignes[0]


def test_les_polices_sont_servies_par_egide(client):
    for page in ("/", "/aides"):
        assert "googleapis" not in client.get(page).text
    r = client.get("/polices/syne-latin.woff2")
    assert r.status_code == 200 and r.content[:4] == b"wOF2" and "immutable" in r.headers["cache-control"]
    css = client.get("/commun.css").text
    for fichier in __import__("re").findall(r"url\(/polices/([^)]+)\)", css):
        assert client.get(f"/polices/{fichier}").status_code == 200, fichier
    assert client.get("/polices/../app.py").status_code == 404
