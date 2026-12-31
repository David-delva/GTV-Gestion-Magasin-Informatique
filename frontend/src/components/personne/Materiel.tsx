import { Link } from "react-router-dom";
import type { ReactNode } from "react";

export interface LigneMateriel {
  id: number;
  lien: string;
  nom: string;
  detail: string;
  marque?: ReactNode;
}

/** Une rubrique de la colonne de droite : du matériel détenu ou déjà rendu, chaque ligne menant à sa fiche. */
export function RubriqueMateriel({ titre, vide, lignes }: { titre: string; vide: string; lignes: LigneMateriel[] }) {
  return (
    <div className="mt-4 first:mt-0">
      <h3 className="text-base font-semibold text-brand-900">
        {titre} ({lignes.length})
      </h3>
      {lignes.length === 0 ? (
        <p className="py-3 text-sm text-slate-500">{vide}</p>
      ) : (
        <ul className="mt-1 divide-y divide-slate-100">
          {lignes.map((l) => (
            <li key={l.id} className="flex items-center gap-3 py-2">
              <div className="min-w-0 flex-1">
                <Link to={l.lien} className="block truncate text-sm font-medium text-brand-700 hover:underline" title={l.nom}>
                  {l.nom}
                </Link>
                <div className="text-xs text-slate-500">{l.detail}</div>
              </div>
              {l.marque}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
