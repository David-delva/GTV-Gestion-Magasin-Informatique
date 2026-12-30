import type {
  EtatEquipement,
  EtatMateriel,
  EtatRetour,
  EtatSortie,
  Logiciel,
  PrioriteIntervention,
  StatutIntervention,
  StatutReservation,
  TypeIntervention,
} from "@/types";

export const FUSEAU = "Africa/Libreville";
/** Libreville : UTC+1 toute l'année (pas d'heure d'été). */
const DECALAGE_LIBREVILLE = "+01:00";

const fcfa = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });

export function formatFCFA(valeur: number | null | undefined): string {
  if (valeur === null || valeur === undefined) return "—";
  return `${fcfa.format(valeur)} FCFA`;
}

const fmtDateHeure = new Intl.DateTimeFormat("fr-FR", {
  timeZone: FUSEAU,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});
const fmtDate = new Intl.DateTimeFormat("fr-FR", {
  timeZone: FUSEAU,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

export function formatDateHeure(iso: string | null | undefined): string {
  if (!iso) return "—";
  return fmtDateHeure.format(new Date(iso));
}

/** Date seule (« AAAA-MM-JJ » renvoyée par l'API pour date_achat). */
export function formatDate(valeur: string | null | undefined): string {
  if (!valeur) return "—";
  if (/^\d{4}-\d{2}-\d{2}$/.test(valeur)) {
    const [a, m, j] = valeur.split("-");
    return `${j}/${m}/${a}`;
  }
  return fmtDate.format(new Date(valeur));
}

function partiesLibreville(date: Date): { annee: string; mois: string; jour: string; heure: number } {
  const parties = new Intl.DateTimeFormat("en-CA", {
    timeZone: FUSEAU,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    hourCycle: "h23",
  }).formatToParts(date);
  const val = (type: string) => parties.find((p) => p.type === type)?.value ?? "00";
  return { annee: val("year"), mois: val("month"), jour: val("day"), heure: Number(val("hour")) };
}

/** Date du jour à Libreville au format AAAA-MM-JJ. */
export function aujourdhui(decalageJours = 0): string {
  const d = new Date(Date.now() + decalageJours * 86400000);
  const p = partiesLibreville(d);
  return `${p.annee}-${p.mois}-${p.jour}`;
}

/** Maintenant à Libreville, au format d'un <input type="datetime-local"> (AAAA-MM-JJTHH:MM). */
export function maintenantLocal(): string {
  const parties = new Intl.DateTimeFormat("en-CA", {
    timeZone: FUSEAU,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date());
  const val = (type: string) => parties.find((p) => p.type === type)?.value ?? "00";
  return `${val("year")}-${val("month")}-${val("day")}T${val("hour")}:${val("minute")}`;
}

/** Valeur par défaut du retour prévu : aujourd'hui 18:00 (ou demain 18:00 si l'heure est passée). */
export function retourParDefaut(): string {
  const p = partiesLibreville(new Date());
  const jour = p.heure >= 18 ? aujourdhui(1) : aujourdhui(0);
  return `${jour}T18:00`;
}

/** Convertit une valeur d'<input type="datetime-local"> (heure de Libreville) en ISO avec fuseau. */
export function localVersIso(valeur: string): string {
  return `${valeur}:00${DECALAGE_LIBREVILLE}`;
}

/** Inverse de localVersIso : date ISO vers une valeur d'<input type="datetime-local"> à l'heure de Libreville. */
export function isoVersLocal(iso: string): string {
  const parties = new Intl.DateTimeFormat("en-CA", {
    timeZone: FUSEAU,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(iso));
  const val = (type: string) => parties.find((p) => p.type === type)?.value ?? "00";
  return `${val("year")}-${val("month")}-${val("day")}T${val("hour")}:${val("minute")}`;
}

export function dureeLisible(heures: number | null | undefined): string {
  if (heures === null || heures === undefined) return "—";
  if (heures < 1) return `${Math.max(1, Math.round(heures * 60))} min`;
  if (heures < 48) return `${heures.toFixed(1).replace(".", ",")} h`;
  const jours = Math.floor(heures / 24);
  const reste = Math.round(heures - jours * 24);
  return reste ? `${jours} j ${reste} h` : `${jours} j`;
}

export const LIBELLES_ETAT: Record<EtatMateriel, string> = {
  disponible: "Disponible",
  en_pret: "En prêt",
  en_reparation: "En réparation",
  hors_service: "Hors service",
};

/** Libellés des rôles (mêmes textes que la matrice du backend). */
export const LIBELLES_ROLE: Record<string, string> = {
  super_admin: "Super Admin",
  admin_magasin: "Administrateur Magasin",
  magasinier: "Magasinier",
  chef_magasin: "Chef / Consultation Magasin",
  admin_informatique: "Administrateur Informatique",
  technicien: "Technicien Informatique",
  admin_rh: "Administrateur RH",
  gestionnaire_rh: "Gestionnaire RH",
  chef_service: "Chef de service",
  consultation: "Consultation",
};

export function libelleRole(code: string | null | undefined): string {
  if (!code) return "Aucun accès";
  return LIBELLES_ROLE[code] ?? code;
}

// ---------- Informatique ----------
export const LIBELLES_ETAT_EQUIPEMENT: Record<EtatEquipement, string> = {
  en_service: "En service",
  en_stock: "En stock",
  en_pret: "En prêt",
  en_maintenance: "En maintenance",
  reforme: "Réformé",
};

export const LIBELLES_STATUT_INTERVENTION: Record<StatutIntervention, string> = {
  ouverte: "Ouverte",
  en_cours: "En cours",
  en_attente_pieces: "En attente de pièces",
  terminee: "Terminée",
  annulee: "Annulée",
};

export const LIBELLES_PRIORITE: Record<PrioriteIntervention, string> = {
  basse: "Basse",
  normale: "Normale",
  haute: "Haute",
  urgente: "Urgente",
};

export const LIBELLES_TYPE_INTERVENTION: Record<TypeIntervention, string> = {
  panne: "Panne",
  preventive: "Maintenance préventive",
  installation: "Installation",
  autre: "Autre",
};

export const LIBELLES_TYPE_LICENCE: Record<Logiciel["type_licence"], string> = {
  perpetuelle: "Perpétuelle",
  abonnement: "Abonnement",
  oem: "OEM (livrée avec le poste)",
  libre: "Logiciel libre",
  autre: "Autre",
};

export const LIBELLES_ETAT_SORTIE: Record<EtatSortie, string> = {
  neuf: "Neuf",
  bon: "Bon",
  usage: "Usagé",
};

export const LIBELLES_ETAT_RETOUR: Record<EtatRetour, string> = {
  bon: "Bon état",
  endommage: "Endommagé",
  panne: "En panne",
};

export function libelleEtatSortie(v: string | null): string {
  return v && v in LIBELLES_ETAT_SORTIE ? LIBELLES_ETAT_SORTIE[v as EtatSortie] : (v ?? "—");
}

export function libelleEtatRetour(v: string | null): string {
  return v && v in LIBELLES_ETAT_RETOUR ? LIBELLES_ETAT_RETOUR[v as EtatRetour] : (v ?? "—");
}

/** Taille de fichier lisible (Ko, Mo, Go). */
export function formatTaille(octets: number | null | undefined): string {
  if (octets === null || octets === undefined) return "—";
  if (octets < 1024) return `${octets} o`;
  const unites = ["Ko", "Mo", "Go"];
  let valeur = octets / 1024;
  let i = 0;
  while (valeur >= 1024 && i < unites.length - 1) {
    valeur /= 1024;
    i += 1;
  }
  return `${valeur.toFixed(valeur < 10 ? 1 : 0).replace(".", ",")} ${unites[i]}`;
}

export const LIBELLES_STATUT_RESERVATION: Record<StatutReservation, string> = {
  confirmee: "Confirmée",
  honoree: "Honorée",
  annulee: "Annulée",
  non_honoree: "Non honorée",
};
