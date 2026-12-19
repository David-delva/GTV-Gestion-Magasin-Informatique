/** Marqueurs propres à la session de l'utilisateur connecté (sessionStorage). */
export const CLE_ALERTE_RETARDS = "gtvgestion.alerte-retards-vue";

/** L'alerte « prêts en retard » sera de nouveau affichée à la prochaine connexion. */
export function reinitialiserAlerteRetards(): void {
  sessionStorage.removeItem(CLE_ALERTE_RETARDS);
}
