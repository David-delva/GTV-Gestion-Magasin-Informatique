import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowRightLeft } from "lucide-react";
import { affectationsApi, mouvementsInfoApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { EnTeteTriable } from "@/components/TableauAvance";
import { BoutonsExport } from "@/components/BoutonsExport";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { useTri } from "@/lib/tri";
import { formatDateHeure } from "@/lib/format";

const PAGE_SIZE = 25;
type Vue = "en_cours" | "retards" | "toutes" | "mouvements";

/** Qui a quel équipement : affectations et prêts en cours, retards, historique des mouvements du parc. */
export function AffectationsPage() {
  const { peut } = useAuth();
  const [vue, setVue] = useState<Vue>("en_cours");
  const [type, setType] = useState<"" | "affectation" | "pret">("");
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));

  useEffect(() => setPage(1), [vue, type]);

  const liste = useQuery({
    queryKey: ["info-affectations", vue, type, page, tri.valeur],
    queryFn: () =>
      affectationsApi.lister({
        en_cours: vue === "toutes" ? undefined : true,
        en_retard: vue === "retards" ? true : undefined,
        type,
        tri: tri.valeur,
        page,
        page_size: PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
    enabled: vue !== "mouvements",
  });
  const mouvements = useQuery({
    queryKey: ["info-mouvements", page],
    queryFn: () => mouvementsInfoApi.lister({ page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
    enabled: vue === "mouvements",
  });

  const onglets: { code: Vue; libelle: string }[] = [
    { code: "en_cours", libelle: "En cours" },
    { code: "retards", libelle: "Prêts en retard" },
    { code: "toutes", libelle: "Tout l'historique" },
    { code: "mouvements", libelle: "Mouvements du parc" },
  ];
  const erreur = vue === "mouvements" ? mouvements.error : liste.error;

  return (
    <div>
      <EnTetePage
        titre="Affectations et mouvements"
        sousTitre="Les affectations se font depuis la fiche de l'équipement."
        actions={
          peut("informatique.exports") && (
            <BoutonsExport
              url="/informatique/exports/affectations"
              params={{ en_cours: vue === "toutes" ? undefined : true }}
              nom="affectations"
            />
          )
        }
      />

      <div className="barre-filtres mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1">
          {onglets.map((o) => (
            <button
              key={o.code}
              type="button"
              onClick={() => setVue(o.code)}
              className={`rounded-md px-3 py-1.5 text-sm ${vue === o.code ? "bg-white font-medium text-brand-800 shadow-sm" : "text-slate-600"}`}
            >
              {o.libelle}
            </button>
          ))}
        </div>
        {vue !== "mouvements" && vue !== "retards" && (
          <select className="input w-48" value={type} onChange={(e) => setType(e.target.value as "" | "affectation" | "pret")}>
            <option value="">Affectations et prêts</option>
            <option value="affectation">Affectations</option>
            <option value="pret">Prêts</option>
          </select>
        )}
      </div>

      {erreur && <MessageErreur message={messageErreur(erreur)} />}

      <div className="card overflow-hidden">
        {vue === "mouvements" ? (
          mouvements.isLoading ? (
            <Chargement />
          ) : !mouvements.data || mouvements.data.items.length === 0 ? (
            <EtatVide icone={<ArrowRightLeft className="h-10 w-10" />} titre="Aucun mouvement" />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="table-base">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Équipement</th>
                      <th>Mouvement</th>
                      <th>Destinataire</th>
                      <th>Motif</th>
                      <th>Par</th>
                    </tr>
                  </thead>
                  <tbody>
                    {mouvements.data.items.map((m) => (
                      <tr key={m.id}>
                        <td className="text-sm">{formatDateHeure(m.date)}</td>
                        <td>
                          <Link to={`/informatique/equipements/${m.equipement_id}`} className="font-mono text-sm text-brand-700 hover:underline">
                            {m.equipement_identifiant}
                          </Link>
                        </td>
                        <td className="text-sm font-medium">{m.libelle}</td>
                        <td className="text-sm">{[m.agent_nom, m.service, m.emplacement].filter(Boolean).join(" · ") || "—"}</td>
                        <td className="max-w-xs truncate text-sm text-slate-600">{m.motif ?? "—"}</td>
                        <td className="text-sm text-slate-600">{m.operateur_nom ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={page} pageSize={PAGE_SIZE} total={mouvements.data.total} onPage={setPage} />
            </>
          )
        ) : liste.isLoading ? (
          <Chargement />
        ) : !liste.data || liste.data.items.length === 0 ? (
          <EtatVide icone={<ArrowRightLeft className="h-10 w-10" />} titre={vue === "retards" ? "Aucun prêt en retard" : "Aucune affectation"} />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <EnTeteTriable champ="equipement" tri={tri}>Équipement</EnTeteTriable>
                    <EnTeteTriable champ="type" tri={tri}>Type</EnTeteTriable>
                    <EnTeteTriable champ="agent" tri={tri}>Agent / service</EnTeteTriable>
                    <th>Emplacement</th>
                    <EnTeteTriable champ="date_debut" tri={tri}>Depuis</EnTeteTriable>
                    {vue === "toutes" ? <EnTeteTriable champ="date_fin" tri={tri}>Fin</EnTeteTriable> : <EnTeteTriable champ="date_retour_prevue" tri={tri}>Retour prévu</EnTeteTriable>}
                  </tr>
                </thead>
                <tbody>
                  {liste.data.items.map((a) => (
                    <tr key={a.id} className={a.en_retard ? "bg-red-50/60" : undefined}>
                      <td>
                        <Link to={`/informatique/equipements/${a.equipement_id}`} className="font-mono text-sm text-brand-700 hover:underline">
                          {a.equipement_identifiant}
                        </Link>
                        <div className="text-xs text-slate-500">{a.equipement_designation}</div>
                      </td>
                      <td className="text-sm">{a.type === "pret" ? "Prêt" : "Affectation"}</td>
                      <td className="text-sm">{[a.agent_nom, a.service].filter(Boolean).join(" · ") || "—"}</td>
                      <td className="text-sm">{a.emplacement ?? "—"}</td>
                      <td className="text-sm">{formatDateHeure(a.date_debut)}</td>
                      <td className="text-sm">
                        {vue === "toutes" && a.date_fin ? (
                          formatDateHeure(a.date_fin)
                        ) : a.date_retour_prevue ? (
                          <span className={a.en_retard ? "font-medium text-red-700" : ""}>{formatDateHeure(a.date_retour_prevue)}</span>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} total={liste.data.total} onPage={setPage} />
          </>
        )}
      </div>
    </div>
  );
}
