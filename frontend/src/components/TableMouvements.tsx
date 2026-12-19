import { Link } from "react-router-dom";
import { FileText } from "lucide-react";
import { BadgeMouvement } from "@/components/Badges";
import { formatDateHeure, libelleEtatRetour } from "@/lib/format";
import type { Mouvement } from "@/types";

interface Props {
  mouvements: Mouvement[];
  afficherMateriel?: boolean;
  peutRetourner?: boolean;
  /** Affiche un bouton « Bon » par ligne (impression du bon de sortie / retour). */
  onBon?: (m: Mouvement) => void;
}

export function TableMouvements({ mouvements, afficherMateriel = true, peutRetourner = false, onBon }: Props) {
  const colonneActions = peutRetourner || onBon !== undefined;
  return (
    <div className="overflow-x-auto">
      <table className="table-base">
        <thead>
          <tr>
            <th>Sortie</th>
            {afficherMateriel && <th>Matériel</th>}
            <th>Emprunteur</th>
            <th>Motif</th>
            <th>Retour prévu</th>
            <th>Retour effectif</th>
            <th>Statut</th>
            {colonneActions && <th />}
          </tr>
        </thead>
        <tbody>
          {mouvements.map((m) => (
            <tr key={m.id} className={m.en_retard ? "bg-red-50/40" : undefined}>
              <td>{formatDateHeure(m.date_mouvement)}</td>
              {afficherMateriel && (
                <td>
                  <Link to={`/magasin/materiels/${m.materiel_id}`} className="font-medium text-brand-700 hover:underline">
                    {m.materiel_reference}
                  </Link>
                  <div className="max-w-[220px] truncate text-xs text-slate-400">{m.materiel_designation}</div>
                </td>
              )}
              <td>
                {m.emprunteur_nom}
                {m.emprunteur_service && <div className="text-xs text-slate-400">{m.emprunteur_service}</div>}
              </td>
              <td className="max-w-[220px] truncate" title={m.motif ?? undefined}>
                {m.motif ?? "—"}
              </td>
              <td className={m.en_retard ? "font-semibold text-red-600" : undefined}>
                {formatDateHeure(m.date_retour_prevue)}
              </td>
              <td>
                {formatDateHeure(m.date_retour_effective)}
                {m.etat_retour && <div className="text-xs text-slate-400">{libelleEtatRetour(m.etat_retour)}</div>}
              </td>
              <td>
                <BadgeMouvement mouvement={m} />
              </td>
              {colonneActions && (
                <td className="text-right">
                  <div className="flex justify-end gap-1.5">
                    {onBon && (
                      <button type="button" className="btn-secondary btn-sm" onClick={() => onBon(m)} title="Bon de sortie">
                        <FileText className="h-3.5 w-3.5" /> Bon
                      </button>
                    )}
                    {peutRetourner && m.en_cours && (
                      <Link to={`/magasin/mouvements/${m.id}/retour`} className="btn-success btn-sm">
                        Retour
                      </Link>
                    )}
                  </div>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
