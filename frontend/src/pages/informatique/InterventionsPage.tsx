import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Plus, Search, Wrench } from "lucide-react";
import { interventionsApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { EnTeteTriable } from "@/components/TableauAvance";
import { BadgePriorite, BadgeStatutIntervention } from "@/components/Badges";
import { BoutonsExport } from "@/components/BoutonsExport";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { NouvelleIntervention } from "@/components/informatique/NouvelleIntervention";
import { Pagination } from "@/components/Pagination";
import { useTri } from "@/lib/tri";
import { formatDate, LIBELLES_PRIORITE, LIBELLES_STATUT_INTERVENTION, LIBELLES_TYPE_INTERVENTION } from "@/lib/format";
import { useDebounce } from "@/lib/useDebounce";
import type { PrioriteIntervention, StatutIntervention, TypeIntervention } from "@/types";

const PAGE_SIZE = 20;

export function InterventionsPage() {
  const { peut } = useAuth();
  const navigate = useNavigate();
  const [saisie, setSaisie] = useState("");
  const q = useDebounce(saisie, 300);
  const [statut, setStatut] = useState<StatutIntervention | "" | "ouvertes">("ouvertes");
  const [priorite, setPriorite] = useState<PrioriteIntervention | "">("");
  const [type, setType] = useState<TypeIntervention | "">("");
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));
  const [nouvelle, setNouvelle] = useState(false);

  useEffect(() => setPage(1), [q, statut, priorite, type]);

  const { data, isLoading, error } = useQuery({
    queryKey: ["info-interventions", q, statut, priorite, type, page, tri.valeur],
    queryFn: () =>
      interventionsApi.lister({
        q,
        statut: statut === "ouvertes" ? "" : statut,
        ouvertes: statut === "ouvertes" ? true : undefined,
        priorite,
        type,
        tri: tri.valeur,
        page,
        page_size: PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
  });

  return (
    <div>
      <EnTetePage
        titre="Interventions"
        sousTitre="Pannes, maintenance préventive et installations."
        actions={
          <>
            {peut("informatique.exports") && (
              <BoutonsExport url="/informatique/exports/interventions" nom="interventions" titre="les interventions" />
            )}
            {peut("informatique.maintenance") && (
              <button type="button" className="btn-primary" onClick={() => setNouvelle(true)}>
                <Plus className="h-4 w-4" /> Nouvelle intervention
              </button>
            )}
          </>
        }
      />
      <NouvelleIntervention ouvert={nouvelle} onFermer={() => setNouvelle(false)} />

      <div className="barre-grille card barre-liste mb-4 grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-[1fr_200px_160px_180px]">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input pl-9" placeholder="N°, équipement, description…" value={saisie} onChange={(e) => setSaisie(e.target.value)} />
        </div>
        <select className="input" value={statut} onChange={(e) => setStatut(e.target.value as StatutIntervention | "" | "ouvertes")}>
          <option value="ouvertes">Non terminées</option>
          <option value="">Tous les statuts</option>
          {(Object.keys(LIBELLES_STATUT_INTERVENTION) as StatutIntervention[]).map((s) => (
            <option key={s} value={s}>
              {LIBELLES_STATUT_INTERVENTION[s]}
            </option>
          ))}
        </select>
        <select className="input" value={priorite} onChange={(e) => setPriorite(e.target.value as PrioriteIntervention | "")}>
          <option value="">Toutes priorités</option>
          {(Object.keys(LIBELLES_PRIORITE) as PrioriteIntervention[]).map((p) => (
            <option key={p} value={p}>
              {LIBELLES_PRIORITE[p]}
            </option>
          ))}
        </select>
        <select className="input" value={type} onChange={(e) => setType(e.target.value as TypeIntervention | "")}>
          <option value="">Tous les types</option>
          {(Object.keys(LIBELLES_TYPE_INTERVENTION) as TypeIntervention[]).map((t) => (
            <option key={t} value={t}>
              {LIBELLES_TYPE_INTERVENTION[t]}
            </option>
          ))}
        </select>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide icone={<Wrench className="h-10 w-10" />} titre="Aucune intervention" />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <EnTeteTriable champ="numero" tri={tri}>N°</EnTeteTriable>
                    <EnTeteTriable champ="equipement" tri={tri}>Équipement</EnTeteTriable>
                    <EnTeteTriable champ="type" tri={tri}>Type</EnTeteTriable>
                    <th>Description</th>
                    <EnTeteTriable champ="date_demande" tri={tri}>Demande</EnTeteTriable>
                    <EnTeteTriable champ="priorite" tri={tri}>Priorité</EnTeteTriable>
                    <EnTeteTriable champ="statut" tri={tri}>Statut</EnTeteTriable>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((i) => (
                    <tr key={i.id} className="cursor-pointer hover:bg-slate-50" onClick={() => navigate(`/informatique/interventions/${i.id}`)}>
                      <td className="font-mono text-sm font-medium text-brand-800">{i.numero}</td>
                      <td>
                        <div className="font-mono text-sm">{i.equipement_identifiant}</div>
                        <div className="text-xs text-slate-500">{i.equipement_designation}</div>
                      </td>
                      <td className="text-sm">{LIBELLES_TYPE_INTERVENTION[i.type]}</td>
                      <td className="max-w-xs truncate text-sm">{i.description}</td>
                      <td className="text-sm">{formatDate(i.date_demande)}</td>
                      <td>
                        <BadgePriorite priorite={i.priorite} />
                      </td>
                      <td>
                        <BadgeStatutIntervention statut={i.statut} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />
          </>
        )}
      </div>
    </div>
  );
}
