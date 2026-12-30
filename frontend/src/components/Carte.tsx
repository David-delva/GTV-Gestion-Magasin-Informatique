import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/**
 * Bandeau d'indicateurs : un seul bloc découpé par des filets (et non une carte par chiffre).
 * Les colonnes sont données par `className` ; le nombre de cases doit remplir les rangées.
 */
export function Bandeau({ className = "", children }: { className?: string; children: ReactNode }) {
  return <div className={`card grid shrink-0 gap-px overflow-hidden !bg-slate-200 ${className}`}>{children}</div>;
}

/** Nom d'une rangée du bandeau : à gauche sur grand écran, au-dessus des chiffres sinon. */
export function EnteteRangee({ titre, icone }: { titre: string; icone?: ReactNode }) {
  return (
    <h2 className="titre-section col-span-full flex items-center gap-2 bg-slate-50 px-4 py-1.5 !text-brand-800 lg:col-span-1 lg:py-2 [&_svg]:h-4 [&_svg]:w-4">
      {icone}
      {titre}
    </h2>
  );
}

/**
 * Indicateur d'un bandeau : libellé, chiffre, précision sur une ligne.
 * La couleur est réservée aux exceptions : rouge « direct » quand la valeur demande une action.
 */
export function Carte({
  titre,
  valeur,
  alerte = false,
  sous,
  lien,
  className = "",
}: {
  titre: string;
  valeur: number | string;
  alerte?: boolean;
  sous?: string;
  lien?: string;
  className?: string;
}) {
  const contenu = (
    <div
      className={`flex h-full min-w-0 flex-col justify-center px-4 py-2 transition-colors ${
        alerte ? "bg-direct-50" : "bg-white"
      } ${lien ? (alerte ? "group-hover:bg-direct-100" : "group-hover:bg-brand-50") : ""}`}
    >
      <div className={`truncate text-[13px] font-medium ${alerte ? "text-direct-700" : "text-slate-500"}`} title={titre}>
        {titre}
      </div>
      <div
        className={`chiffres mt-1 truncate text-[1.75rem] font-semibold leading-none ${alerte ? "text-direct-600" : "text-brand-950"}`}
      >
        {valeur}
      </div>
      {sous !== undefined && (
        <div className="mt-1 truncate text-xs text-slate-500" title={sous}>
          {sous}
        </div>
      )}
    </div>
  );
  return lien ? (
    <Link
      to={lien}
      className={`group block min-w-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-brand-500 ${className}`}
    >
      {contenu}
    </Link>
  ) : (
    <div className={`min-w-0 ${className}`}>{contenu}</div>
  );
}
