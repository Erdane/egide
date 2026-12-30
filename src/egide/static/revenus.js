"use strict";
/* Le salaire face aux plafonds des aides. Tout se passe ici, dans le navigateur : le salaire n'est jamais envoyé.
   On saisit le net par mois avant impôt, le nombre de mois payés (13 avec un 13e mois, 14 pour les « pagas ») et les
   autres primes de l'année, qui comptent dans les plafonds par an mais pas dans les plafonds par mois.

   Ce sont des estimations :
   - revenu fiscal de référence : 0,93 fois le net annuel. Le net imposable est un peu plus haut que le net avant impôt,
     puis l'impôt retire 10 %. Repère officiel de l'aide « grands rouleurs » : 2 050 € net par mois pour 22 770 € par an ;
   - brut : le net fait environ 78 % du brut en France (salarié du privé non cadre), 93,5 % en Espagne avant impôt.
   Une marge de 5 % autour du plafond (10 % quand on passe par le brut) donne donc « tout près », pas oui ou non. */
const Revenus = (() => {
  const PART_FISCALE = 0.93, NET_SUR_BRUT = { fr: 0.78, es: 0.935 };

  /* « 2 100 », « 2100,50 », « 2.100 € » : un nombre, ou null si ce n'est pas un salaire. */
  function lireMontant(texte) {
    let t = String(texte ?? "").replace(/[\s\u00a0\u202f€']/g, "");
    if (!t) return null;
    t = /^\d{1,3}([.,]\d{3})+$/.test(t) ? t.replace(/[.,]/g, "") : t.replace(",", ".");
    if (!/^\d+(\.\d{1,2})?$/.test(t)) return null;
    const n = Number(t);
    return n > 0 && n <= 50000 ? n : null;
  }

  function estimer(pays, net, mois, primes = 0) {
    const brut = net / NET_SUR_BRUT[pays], an = net * mois + (primes || 0);
    return { an: { net: an, brut: an / NET_SUR_BRUT[pays], rfr: an * PART_FISCALE, part: an * PART_FISCALE }, mois: { net, brut } };
  }

  /* L'avis sur une aide : « passe », « depasse », « limite », « varie » ou « foyer ». null : pas de plafond chiffré.
     On n'écarte une aide que si le salaire seul suffit à dépasser le plafond le plus haut du foyer. */
  function avis(p, estimation, choix) {
    if (!p || !estimation) return null;
    const valeur = estimation[p.mois ? "mois" : "an"][p.base];
    const couple = choix.has("couple") && !p.perso;
    const enfant = !p.perso && ["parent", "parent-isole", "enceinte"].some((c) => choix.has(c));
    const reponse = (etat, bornes) => ({ etat, valeur, bornes, pour: couple && p.couple ? "couple" : "seul" });
    if (couple && !p.couple) return reponse("foyer", p.seul);
    const bornes = couple ? p.couple : p.seul, [bas, haut] = bornes, marge = p.base === "brut" ? 0.1 : 0.05;
    if (haut !== null && valeur > haut * (1 + marge)) return reponse(enfant ? "foyer" : "depasse", bornes);
    if (couple) return reponse("foyer", bornes);
    if (valeur < bas * (1 - marge)) return reponse("passe", bornes);
    if (haut === null || (haut > bas && valeur < haut * (1 - marge) )) return reponse("varie", bornes);
    return reponse("limite", bornes);
  }
  return { lireMontant, estimer, avis };
})();
if (typeof module !== "undefined") module.exports = Revenus;
