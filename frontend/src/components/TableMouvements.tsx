import { Link } from "react-router-dom";
import { FileText } from "lucide-react";
import { BadgeMouvement } from "@/components/Badges";
import { EnTeteTriable } from "@/components/TableauAvance";
import { formatDateHeure, libelleEtatRetour } from "@/lib/format";
import type { Tri } from "@/lib/tri";
import type { Mouvement } from "@/types";

interface Props {
  mouvements: Mouvement[];
  afficherMateriel?: boolean;
  peutRetourner?: boolean;
  /** Affiche un bouton « Bon » par ligne (impression du bon de sortie / retour). */
  onBon?: (m: Mouvement) => void;
  /** Version tableau de bord : sans motif ni retour effectif. */
  compact?: boolean;
  /** Tri par colonne (liste complète des mouvements) */
  tri?: Tri;
}

export function TableMouvements({ mouvements, afficherMateriel = true, peutRetourner = false, onBon, compact = false, tri }: Props) {
  const colonneActions = peutRetourner || onBon !== undefined;
  const entete = (champ: string, libelle: string) =>
    tri ? (
      <EnTeteTriable champ={champ} tri={tri}>
        {libelle}
      </EnTeteTriable>
    ) : (
      <th>{libelle}</th>
    );
  return (
    <div className="overflow-x-auto">
      <table className={`table-base ${compact ? "[&_td]:!px-3 [&_th]:!px-3" : ""}`}>
        <thead>
          <tr>
            {entete("date_mouvement", compact ? "Sortie / retour prévu" : "Sortie")}
            {afficherMateriel && entete("materiel", "Matériel")}
            {entete("emprunteur", "Emprunteur")}
            {!compact && entete("motif", "Motif")}
            {!compact && entete("date_retour_prevue", "Retour")}
            <th>Statut</th>
            {colonneActions && <th />}
          </tr>
        </thead>
        <tbody>
          {mouvements.map((m) => (
            <tr key={m.id} className={m.en_retard ? "bg-red-50/40" : undefined}>
              <td className="chiffres">
                {formatDateHeure(m.date_mouvement)}
                {compact && (
                  <div className={`text-xs ${m.en_retard ? "font-semibold text-red-600" : "text-slate-400"}`}>
                    prévu {formatDateHeure(m.date_retour_prevue)}
                  </div>
                )}
              </td>
              {afficherMateriel && (
                <td>
                  <Link to={`/magasin/materiels/${m.materiel_id}`} className="font-medium text-brand-700 hover:underline">
                    {m.materiel_reference}
                  </Link>
                  <div className={`${compact ? "max-w-[160px]" : "max-w-[220px]"} truncate text-xs text-slate-400`} title={m.materiel_designation}>
                    {m.materiel_designation}
                  </div>
                </td>
              )}
              <td className={compact ? "max-w-[170px] truncate" : undefined} title={compact ? m.emprunteur_nom : undefined}>
                {m.emprunteur_nom}
                {m.emprunteur_service && <div className="text-xs text-slate-400">{m.emprunteur_service}</div>}
              </td>
              {!compact && (
                <td className="w-full min-w-[8rem] max-w-0 truncate" title={m.motif ?? undefined}>
                  {m.motif ?? "—"}
                </td>
              )}
              {!compact && (
                // Rendu : date effective (+ état) ; sinon date prévue, en rouge si dépassée
                <td>
                  {m.date_retour_effective ? (
                    <>
                      {formatDateHeure(m.date_retour_effective)}
                      <div className="text-xs text-slate-400">
                        {m.etat_retour ? libelleEtatRetour(m.etat_retour) : "Rendu"} · prévu {formatDateHeure(m.date_retour_prevue)}
                      </div>
                    </>
                  ) : (
                    <>
                      <span className={m.en_retard ? "font-semibold text-red-600" : undefined}>
                        {formatDateHeure(m.date_retour_prevue)}
                      </span>
                      <div className={`text-xs ${m.en_retard ? "text-red-500" : "text-slate-400"}`}>
                        {m.en_retard ? "dépassé, non rendu" : "prévu"}
                      </div>
                    </>
                  )}
                </td>
              )}
              <td>
                <BadgeMouvement mouvement={m} />
              </td>
              {colonneActions && (
                <td className="text-right">
                  <div className="flex justify-end gap-1.5">
                    {onBon && (
                      <button
                        type="button"
                        className="btn-ghost btn-sm"
                        onClick={() => onBon(m)}
                        title="Imprimer le bon de sortie"
                        aria-label={`Bon de sortie ${m.materiel_reference}`}
                      >
                        <FileText className="h-4 w-4" />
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
