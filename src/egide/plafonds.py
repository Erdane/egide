"""Les plafonds de revenus des aides, en chiffres : la page les compare au salaire saisi (`static/revenus.js`).

Le salaire n'arrive jamais ici : ce module donne les plafonds, le navigateur fait la comparaison. Une aide n'est dans
cette table que si sa fiche donne un plafond net. Celles qui sont ouvertes à tous avec un montant variable, ou dont le
calcul demande un simulateur (prime d'activité, aide au logement, AAH), restent « Selon tes revenus ».

`base` : ce que le plafond regarde.
  rfr   le revenu fiscal de référence du foyer, par an
  part  le revenu fiscal de référence divisé par les parts, par an
  net   ce qu'on touche, avant impôt
  brut  le salaire brut
`seul` et `couple` : (plafond le plus bas, plafond le plus haut). Le second vaut None quand il monte encore sans que la
fiche dise jusqu'où (nombre d'enfants, région). `varie` dit de quoi dépend l'écart. `perso` : le reste du foyer ne compte pas.
"""
from __future__ import annotations


def p(base: str, seul, couple=None, *, mois: bool = False, varie: str = "", perso: bool = False) -> dict:
    def bornes(v):
        return None if v is None else list(v) if isinstance(v, tuple) else [v, v]
    return {"base": base, "mois": mois, "seul": bornes(seul), "couple": bornes(couple), "varie": varie, "perso": perso}


ZONE, REGION, PROVINCE = "la zone du logement", "la région", "la province"
ENFANTS = "le nombre d'enfants"

PLAFONDS = {
    # --- France
    "fr-ptz": p("rfr", (28500, 49000), (42750, 73500), varie=ZONE),
    "fr-pas": p("rfr", (28500, 49000), varie=ZONE),
    "fr-bail-reel-solidaire": p("rfr", (33771, 38844), (54235, 76105), varie=ZONE),
    "fr-location-accession": p("rfr", (33771, 38844), (54235, 76105), varie=ZONE),
    "fr-ass": p("net", 1363.60, 2142.80, mois=True),
    "fr-ati": p("net", 651.69, mois=True, perso=True),
    "fr-cheque-energie": p("rfr", 11000),
    "fr-maprimerenov-geste": p("rfr", (31185, 40851), varie=REGION),
    "fr-offre-pompe-chaleur": p("rfr", (22259, 29253), varie=REGION),
    "fr-maprimeadapt": p("rfr", (22259, None), varie=REGION),
    "fr-pret-avance-renovation": p("rfr", (22259, 29253), varie=REGION),
    "fr-prime-naissance": p("rfr", (49054, None), (37118, None), varie=ENFANTS),
    "fr-prime-adoption": p("rfr", (49054, None), (37118, None), varie=ENFANTS),
    "fr-allocation-base-paje": p("rfr", (49054, None), (37118, None), varie=ENFANTS),
    "fr-complement-familial": p("rfr", (54724, None), (44735, None), varie=ENFANTS),
    "fr-ars": p("rfr", (28956, None), (28956, None), varie=ENFANTS),
    "fr-lep": p("rfr", 23028, 35326),
    "fr-aide-juridictionnelle": p("rfr", 19433),
    "fr-mobili-jeune": p("brut", 2276.82, mois=True, perso=True),
    "fr-logement-social": p("rfr", (30424, 34996), (48859, 68562), varie=REGION),
    "fr-aide-installation-fonctionnaire": p("part", 28047),
    "fr-rsa": p("net", 651.69, mois=True),
    "fr-complementaire-sante-solidaire": p("net", 14069, 21103),
    "fr-aide-medicale-etat": p("net", 10421, 15632),
    "fr-leasing-social": p("part", 16880),
    "fr-aide-grands-rouleurs": p("part", 22770),
    # --- Espagne : les plafonds se lisent en brut
    "es-avales-ico-vivienda": p("brut", (37800, 63000), varie=PROVINCE, perso=True),
    "es-compra-municipios-pequenos": p("brut", 42000),
    "es-subsidio-cotizaciones-insuficientes": p("brut", 915.75, mois=True, perso=True),
    "es-subsidio-agotamiento": p("brut", 915.75, mois=True),
    "es-subsidio-victimas-violencia": p("brut", 915.75, mois=True, perso=True),
    "es-subsidio-emigrante-retornado": p("brut", 915.75, mois=True, perso=True),
    "es-bono-social-electrico": p("brut", 12600),
    "es-nacimiento-familias-vulnerables": p("brut", (15356, None), (15356, None), varie=ENFANTS),
    "es-beca-mec-universidad": p("brut", 14818),
    "es-beca-mec-fp": p("brut", 14818),
    "es-deduction-bas-salaires": p("brut", 20048.45, perso=True),
    "es-reduction-revenus-travail": p("net", 19747.50, perso=True),
    "es-ayuda-victimas-violencia-genero": p("brut", 915.75, mois=True, perso=True),
    "es-asistencia-juridica-gratuita": p("brut", 14400, 18000),
    "es-cuenta-pago-basica": p("brut", 21600, 25200),
    "es-alquiler-emancipacion-joven": p("brut", 42000),
    "es-bono-alquiler-joven": p("brut", 25200),
    "es-ayuda-alquiler-general": p("brut", 42000),
    "es-vivienda-victimas-desahucio": p("brut", 25200),
}
