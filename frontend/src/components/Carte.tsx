import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/** Carte d'indicateur des tableaux de bord : rouge « direct » quand la valeur demande une action. */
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
  /** Couleur du filet supérieur et de l'icône (classes Tailwind) */
  accent: string;
  /** Fond rouge « direct » quand la valeur demande une action */
  alerte?: boolean;
  sous?: string;
  lien?: string;
}) {
  const contenu = (
    <div
      className={`card relative h-full overflow-hidden border-t-4 px-5 pb-4 pt-3 transition-colors ${
        alerte ? "border-direct-700 bg-direct-600 text-white" : `${accent} ${lien ? "hover:border-x-brand-300 hover:border-b-brand-300" : ""}`
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className={`titre-section ${alerte ? "text-white" : "text-slate-500"}`}>{titre}</div>
        <div className={alerte ? "[&_svg]:!text-white" : "opacity-80"}>{icone}</div>
      </div>
      <div className={`chiffres mt-1 text-[2.75rem] font-semibold leading-none ${alerte ? "text-white" : "text-brand-950"}`}>
        {valeur}
      </div>
      {sous && <div className={`mt-1 text-xs ${alerte ? "text-white/80" : "text-slate-500"}`}>{sous}</div>}
    </div>
  );
  return lien ? (
    <Link to={lien} className="block h-full">
      {contenu}
    </Link>
  ) : (
    contenu
  );
}
