import type { ReactNode } from "react";
import { Link } from "react-router-dom";

/**
 * Panneau de tableau de bord : en-tête fixe, contenu qui défile à l'intérieur.
 * À partir de lg, il prend la hauteur que lui donne la grille : la page ne défile pas.
 */
export function Panneau({
  titre,
  icone,
  compteur,
  lien,
  libelleLien = "Tout voir",
  alerte = false,
  actions,
  className = "",
  children,
}: {
  titre: string;
  icone?: ReactNode;
  compteur?: number;
  lien?: string;
  libelleLien?: string;
  /** Bordure rouge quand le panneau contient quelque chose à traiter */
  alerte?: boolean;
  /** Boutons compacts à droite de l'en-tête (à la place du lien « Tout voir ») */
  actions?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={`card flex min-h-0 min-w-0 flex-col overflow-hidden ${alerte ? "!border-red-200" : ""} ${className}`}>
      <div className="flex shrink-0 items-center justify-between gap-3 border-b border-slate-200 px-4 py-2.5">
        <h2 className="flex min-w-0 items-center gap-2 text-sm font-semibold text-brand-900">
          {icone && <span className="shrink-0 [&_svg]:h-4 [&_svg]:w-4">{icone}</span>}
          <span className="truncate">{titre}</span>
          {compteur !== undefined && (
            <span
              className={`chiffres rounded-[3px] px-1.5 py-0.5 text-xs font-semibold leading-none ${
                alerte && compteur > 0 ? "bg-direct-600 text-white" : "bg-slate-100 text-slate-600"
              }`}
            >
              {compteur}
            </span>
          )}
        </h2>
        {actions && <div className="flex shrink-0 items-center gap-1.5">{actions}</div>}
        {lien && (
          <Link to={lien} className="shrink-0 text-xs font-medium text-brand-700 hover:underline">
            {libelleLien}
          </Link>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto [&_thead_th]:sticky [&_thead_th]:top-0 [&_thead_th]:z-[1]">{children}</div>
    </section>
  );
}

/** Message court quand un panneau n'a rien à montrer. */
export function PanneauVide({ icone, texte }: { icone?: ReactNode; texte: string }) {
  return (
    <div className="flex h-full min-h-[6rem] flex-col items-center justify-center gap-2 px-4 py-6 text-center text-sm text-slate-400">
      {icone && <span className="[&_svg]:h-7 [&_svg]:w-7">{icone}</span>}
      {texte}
    </div>
  );
}
