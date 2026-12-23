import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/**
 * Indicateur compact des tableaux de bord : libellé, chiffre, précision sur une ligne.
 * Rouge « direct » quand la valeur demande une action.
 */
export function Carte({
  titre,
  valeur,
  icone,
  accent,
  alerte = false,
  sous,
  lien,
}: {
  titre: string;
  valeur: number;
  icone: ReactNode;
  /** Couleur du filet supérieur (classe Tailwind border-t-…) */
  accent: string;
  /** Fond rouge « direct » quand la valeur demande une action */
  alerte?: boolean;
  sous?: string;
  lien?: string;
}) {
  const contenu = (
    <div
      className={`card flex h-full min-w-0 flex-col border-t-[3px] px-4 py-2.5 transition-colors ${
        alerte
          ? "border-direct-700 bg-direct-600 text-white"
          : `${accent} ${lien ? "group-hover:border-x-brand-300 group-hover:border-b-brand-300 group-hover:bg-brand-50/40" : ""}`
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className={`titre-section truncate !text-[11.5px] ${alerte ? "text-white" : "text-slate-500"}`} title={titre}>
          {titre}
        </div>
        <div className={`shrink-0 [&_svg]:h-4 [&_svg]:w-4 ${alerte ? "[&_svg]:!text-white" : "opacity-80"}`}>{icone}</div>
      </div>
      <div className={`chiffres mt-1 text-[1.875rem] font-semibold leading-none ${alerte ? "text-white" : "text-brand-950"}`}>
        {valeur}
      </div>
      {sous && (
        <div className={`mt-1 truncate text-xs ${alerte ? "text-white/85" : "text-slate-500"}`} title={sous}>
          {sous}
        </div>
      )}
    </div>
  );
  return lien ? (
    <Link to={lien} className="group block h-full min-w-0 rounded-[var(--rayon-carte)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500">
      {contenu}
    </Link>
  ) : (
    contenu
  );
}
