# Égide

Tout ce à quoi on a droit avec ses cartes bancaires, sa mutuelle et ses assurances, rangé par situation : « Il t'arrive
quoi ? ». Pour savoir enfin ce que t'apportent tes contrats, garantie par garantie.

- Page : http://localhost:3009, et sur tes appareils par Tailscale (`tailscale serve --https=10004`).
- Service Muninn `egide`, démarré avec WSL. Données : `data/egide.db` (SQLite, hors git). Rien ne sort du PC.

## La page

- **Les tampons :** 21 situations (je pars en voyage, panne de voiture, lunettes, dégât des eaux, litige…). En
  presser un ouvre le dossier.
- **Le dossier :** le bon réflexe, puis chaque garantie concernée, tous contrats confondus. Pour chacune : le
  plafond, la franchise, la condition, comment faire, qui appeler, le délai pour déclarer, et d'où vient
  l'information. Un cachet dit si c'est couvert, sous condition, à vérifier, une piste, vérifié ou non couvert.
- **La recherche :** par mot (franchise, avocat, lentilles…).
- **Le trousseau :** les contrats sous forme de cartes et d'attestations. En toucher un montre tout ce qu'il couvre,
  avec sa référence, ses notes, son échéance et l'ajout d'une garantie.
- **Les échéances :** pour chaque contrat, une date (renouvellement, fin du contrat, expiration de la carte) et un
  préavis de résiliation en jours. La section les range par jour où agir, c'est-à-dire l'échéance moins le préavis,
  avec un compte à rebours. Elle met en évidence le mois qui vient, et le trousseau affiche un badge dans les 60 jours.
  « Ajouter à mon agenda » télécharge un fichier `.ics` (`/api/contrats/<id>/echeance.ics`), que l'agenda du
  téléphone ou d'Outlook importe. Il crée un événement le jour où agir, avec un rappel un mois puis une semaine avant,
  répété chaque année pour un renouvellement.
- **En double, et ce qui manque :**
  - les doublons : plusieurs contrats pour le même besoin, avec le plus haut des plafonds ;
  - les trous : garantie achats, prévoyance, protection juridique.
- **Les numéros à garder,** rassemblés depuis toutes les garanties.
- **À vérifier dans tes contrats :** les garanties à confirmer dans les conditions particulières.
- **Profils :** un par personne. Au premier démarrage, un dossier vide, « Mon dossier », est créé : ajoute tes cartes
  et tes contrats depuis le catalogue, ou décris-les toi-même.

## Le catalogue ([`src/egide/catalogue.py`](src/egide/catalogue.py))

Chaque garantie porte son origine. Je l'ai écrite moi-même à partir des documents ci-dessous, sans IA dans
l'application :

| Contrat | Source | Fiabilité |
|---|---|---|
| Visa Ultim (BoursoBank) | Notice Chubb FRBOTY03361 au 1er janvier 2026 | lu dans la notice |
| Visa Classic (BRED) | Notice BRED non lisible : chiffres de comparateurs (Milesopedia, HelloSafe) et de la notice 2023 | à vérifier |
| CAMIEG | Tableau des garanties en vigueur au 1er juillet 2026 | lu dans la notice |
| sanergi ieg (CSM des IEG, Crédit Agricole Assurances) | Mémos options et garanties, assistance (Europ Assistance), FAQ mars 2026 | lu, sauf les renforts par option (à vérifier) |
| Assurance habitation (BRED) | Aucun document trouvé : garanties habituelles d'une multirisque habitation | à vérifier |
| Auto AXA via SATEC (contrat groupe CCAS) | Conditions générales 05/2025 et page ccas.satecassur.com/auto | lu ; garanties de formule à vérifier |
| Statut IEG | Activités sociales CCAS/CMCAS, tarif agent | piste |

Les délais de déclaration de l'habitation et de l'auto (5 jours ouvrés, 2 pour un vol, 30 jours après un arrêté de
catastrophe naturelle) sont les délais légaux minimum. Le contrat peut prévoir plus long.

Pour ajouter un produit connu : une entrée dans `PRODUITS`, des réflexes dans `REFLEXES`, et la source. Les tests
vérifient que chaque garantie est rangée dans une situation, sourcée, et que ses numéros ont le bon nombre de chiffres.

## Les aides de l'État (`/aides`)

Un second onglet, « Les aides » : 163 aides françaises et 96 aides espagnoles, pour une personne de 25 à 35 ans.

- **Le formulaire :** le pays, l'âge, et ce qui te ressemble (19 situations : j'ai un emploi, je loue, j'attends un
  enfant, je viens d'arriver…). Les réponses restent dans le navigateur.
- **Le salaire (facultatif) :** le net par mois avant impôt, payé sur 12, 13 ou 14 mois, et les autres primes. Égide estime le net annuel, le
  revenu fiscal et le brut, puis dit pour chaque aide à plafond chiffré : ton salaire passe, tout près du plafond, dépend
  de la zone, à voir avec tout le foyer. Les aides dont le plafond est dépassé sont rangées en bas, jamais supprimées. La
  comparaison se fait dans le navigateur ([`revenus.js`](src/egide/static/revenus.js)) : le salaire n'est pas envoyé.
- **La réponse :** les aides rangées en 16 thèmes, celles qui visent ta situation en premier. Chacune se déplie :
  montant, conditions, revenus, résidence (pour l'Espagne, ce qu'on demande à une personne française), âge, démarche,
  délai, cumul, organisme, site officiel, et la page où l'information a été lue, avec sa date.
- **« Se terminent bientôt » :** les aides qui ferment dans les 45 jours. Une aide dont la date de fin est passée se
  range toute seule dans « Fermées ou pas encore ouvertes ».

Les fiches sont dans [`src/egide/donnees/`](src/egide/donnees), une par ligne. Elles ont été lues le 25 décembre 2026
sur les sites officiels (service-public.gouv.fr, caf.fr, boe.es, sepe.es, seg-social.es…), puis comparées
automatiquement à ces pages. Celles qui n'ont pas pu être relues portent « À vérifier ». Aides nationales seulement :
ni régions, ni communautés autonomes, ni communes. Rien ne se met à jour tout seul : les montants changent surtout au
1er janvier et au 1er avril.

- `profils` : à qui l'aide s'adresse (« tous » : à tout le monde).
- `exige` : les situations sans lesquelles elle n'a pas de sens ; il en faut au moins une.
- Les plafonds chiffrés sont dans [`plafonds.py`](src/egide/plafonds.py) : à changer en même temps que le texte
  « revenus » de la fiche, un test vérifie que les deux disent la même chose.
- Des réponses de départ peuvent être posées dans `data/aides-depart.json` (hors du dépôt) : `version`, `profil`, `comptes`,
  `source`, `pays`, `salaire`, `mois`, `primes`, `choix`. Seuls ce PC et les comptes Tailscale de `comptes` les reçoivent.
- API : `/api/aides?pays=es&age=30&profils=salarie,locataire`.

## Commandes

```
egide serve     # la page, sur le port 3009 (Muninn la lance)
egide list      # les profils, leurs contrats, les garanties à vérifier
```

Tests : `.venv/bin/pytest -q`.
