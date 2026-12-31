import { useEffect, useRef } from "react";

const EVENEMENTS = ["mousemove", "mousedown", "keydown", "wheel", "touchstart", "scroll"] as const;
const VERIFICATION_MS = 15_000;
/** Le serveur est prévenu de l'activité au plus une fois par minute (la session expire aussi côté serveur). */
const SIGNAL_SERVEUR_MS = 60_000;

/**
 * Appelle `surExpiration` après `delaiMs` sans activité clavier ou souris (poste partagé),
 * et `signaler` au plus une fois par minute pendant que l'utilisateur travaille.
 */
export function useDeconnexionInactivite(
  actif: boolean,
  delaiMs: number,
  surExpiration: () => void,
  signaler?: () => void,
): void {
  const derniere = useRef(Date.now());
  const dernierSignal = useRef(Date.now());
  const rappel = useRef(surExpiration);
  const rappelSignal = useRef(signaler);
  rappel.current = surExpiration;
  rappelSignal.current = signaler;

  useEffect(() => {
    if (!actif) return;
    derniere.current = Date.now();
    dernierSignal.current = Date.now();
    const activite = () => {
      const maintenant = Date.now();
      if (maintenant - derniere.current >= delaiMs) {
        // Le délai était déjà dépassé avant ce mouvement : il ne doit pas faire disparaître
        // l'expiration en remettant simplement le compteur à zéro (fenêtre entre deux vérifications
        // périodiques, VERIFICATION_MS).
        derniere.current = maintenant;
        rappel.current();
        return;
      }
      derniere.current = maintenant;
      if (maintenant - dernierSignal.current >= SIGNAL_SERVEUR_MS) {
        dernierSignal.current = maintenant;
        rappelSignal.current?.();
      }
    };
    for (const e of EVENEMENTS) window.addEventListener(e, activite, { passive: true });
    const minuterie = window.setInterval(() => {
      if (Date.now() - derniere.current >= delaiMs) rappel.current();
    }, VERIFICATION_MS);
    return () => {
      for (const e of EVENEMENTS) window.removeEventListener(e, activite);
      window.clearInterval(minuterie);
    };
  }, [actif, delaiMs]);
}
