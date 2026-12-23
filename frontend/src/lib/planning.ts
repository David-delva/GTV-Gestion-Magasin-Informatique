// Calculs du planning des réservations : jours affichés et position des barres.
// Toutes les dates « AAAA-MM-JJ » sont des jours de Libreville (UTC+1 toute l'année, sans heure d'été).

const JOUR_MS = 86_400_000;
const DECALAGE_MS = 3_600_000; // UTC+1

const NOMS_JOURS = ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."];

export interface JourPlanning {
  iso: string;
  nom: string;
  numero: number;
  mois: number;
  weekend: boolean;
  aujourdhui: boolean;
}

/** Début du jour (00:00 à Libreville) en millisecondes UTC. */
export function debutJourMs(iso: string): number {
  return Date.parse(`${iso}T00:00:00+01:00`);
}

/** Jour de Libreville d'un instant (millisecondes UTC). */
export function jourDe(ms: number): string {
  return new Date(ms + DECALAGE_MS).toISOString().slice(0, 10);
}

export function ajouterJours(iso: string, n: number): string {
  return jourDe(debutJourMs(iso) + n * JOUR_MS + DECALAGE_MS);
}

/** Lundi de la semaine qui contient le jour donné. */
export function lundiDe(iso: string): string {
  const jour = new Date(`${iso}T12:00:00Z`).getUTCDay(); // 0 = dimanche
  return ajouterJours(iso, jour === 0 ? -6 : 1 - jour);
}

export function premierDuMois(iso: string): string {
  return `${iso.slice(0, 8)}01`;
}

export function dernierDuMois(iso: string): string {
  const [a, m] = iso.split("-").map(Number);
  const suivant = m === 12 ? `${a + 1}-01-01` : `${a}-${String(m + 1).padStart(2, "0")}-01`;
  return ajouterJours(suivant, -1);
}

export function joursPeriode(du: string, au: string, aujourdhui: string): JourPlanning[] {
  const jours: JourPlanning[] = [];
  for (let iso = du, garde = 0; iso <= au && garde < 400; iso = ajouterJours(iso, 1), garde++) {
    const d = new Date(`${iso}T12:00:00Z`);
    const semaine = d.getUTCDay();
    jours.push({
      iso,
      nom: NOMS_JOURS[semaine],
      numero: d.getUTCDate(),
      mois: d.getUTCMonth() + 1,
      weekend: semaine === 0 || semaine === 6,
      aujourdhui: iso === aujourdhui,
    });
  }
  return jours;
}

/** Position d'une période sur la frise [du 00:00, au 24:00[ en pourcentages ; null si hors de la frise. */
export function positionBarre(
  debutIso: string,
  finIso: string,
  du: string,
  au: string,
): { gauche: number; largeur: number; coupeAvant: boolean; coupeApres: boolean } | null {
  const origine = debutJourMs(du);
  const terme = debutJourMs(au) + JOUR_MS;
  const debut = Date.parse(debutIso);
  const fin = Date.parse(finIso);
  if (!(fin > origine && debut < terme) || fin <= debut) return null;
  const total = terme - origine;
  const a = Math.max(debut, origine);
  const b = Math.min(fin, terme);
  return {
    gauche: ((a - origine) / total) * 100,
    largeur: ((b - a) / total) * 100,
    coupeAvant: debut < origine,
    coupeApres: fin > terme,
  };
}

/** Position de l'instant présent sur la frise (null si hors période). */
export function positionMaintenant(du: string, au: string, maintenant = Date.now()): number | null {
  const origine = debutJourMs(du);
  const terme = debutJourMs(au) + JOUR_MS;
  if (maintenant < origine || maintenant >= terme) return null;
  return ((maintenant - origine) / (terme - origine)) * 100;
}

/** Indice du jour sous le pointeur (x relatif à la piste, en pixels). */
export function indiceJour(x: number, largeurPiste: number, nbJours: number): number {
  if (largeurPiste <= 0 || nbJours <= 0) return 0;
  return Math.min(nbJours - 1, Math.max(0, Math.floor((x / largeurPiste) * nbJours)));
}
