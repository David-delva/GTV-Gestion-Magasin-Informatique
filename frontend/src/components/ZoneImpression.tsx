import type { ReactNode } from "react";
import { createPortal } from "react-dom";

/** Règles @page courantes. */
export const PAGE_A4 = "@page { size: A4 portrait; margin: 12mm; }";
export const PAGE_A4_SANS_MARGE = "@page { size: A4 portrait; margin: 0; }";

/**
 * Feuille A4 complète (210 × 297 mm) dont les marges sont dans la page elle-même.
 * À utiliser avec PAGE_A4_SANS_MARGE : sans marge @page, le navigateur n'a plus de place pour
 * imprimer ses en-têtes et pieds de page (date, adresse 127.0.0.1…), même s'ils sont cochés.
 * Les 12 mm de marge intérieure restent dans la zone imprimable de toutes les imprimantes.
 * Hauteur 296 mm (et non 297) : évite une page blanche due aux arrondis.
 */
export function FeuilleA4({ children }: { children: ReactNode }) {
  return (
    <div className="flex flex-col overflow-hidden bg-white" style={{ width: "210mm", height: "296mm", padding: "12mm", boxSizing: "border-box" }}>
      {children}
    </div>
  );
}

interface Props {
  /** Règle CSS @page (format et marges du papier). */
  page: string;
  children: ReactNode;
}

/**
 * Contenu imprimé par window.print() : rendu hors de #root (caché à l'écran, seul visible à l'impression).
 * Un seul composant ZoneImpression doit être monté à la fois.
 */
export function ZoneImpression({ page, children }: Props) {
  return createPortal(
    <div id="zone-impression">
      <style>{page}</style>
      {children}
    </div>,
    document.body,
  );
}
