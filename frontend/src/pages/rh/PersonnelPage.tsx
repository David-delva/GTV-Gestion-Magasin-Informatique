import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Plus, Search, Users } from "lucide-react";
import { personnelApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Statut } from "@/components/Badges";
import { BoutonsExport } from "@/components/BoutonsExport";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { AgentForm } from "@/components/rh/AgentForm";
import { LIBELLES_STATUT_AGENT, options, usePostesRh, useServicesRh, type StatutAgent } from "@/components/rh/communs";
import { LienAgent, useOuvrirFiche } from "@/components/rh/LienAgent";
import { PhotoAgent } from "@/components/rh/PhotoAgent";
import { EnTeteTriable } from "@/components/TableauAvance";
import { formatDate } from "@/lib/format";
import { useTri } from "@/lib/tri";
import { useDebounce } from "@/lib/useDebounce";

const PAGE_SIZE = 20;

export function PersonnelPage() {
  const { peut } = useAuth();
  const ouvrirFiche = useOuvrirFiche();
  const [paramsUrl] = useSearchParams();
  const gestion = peut("rh.gestion");
  const [recherche, setRecherche] = useState(() => paramsUrl.get("q") ?? "");
  const q = useDebounce(recherche, 300);
  const [serviceId, setServiceId] = useState("");
  const [posteId, setPosteId] = useState("");
  const [statut, setStatut] = useState(() => (paramsUrl.get("statut") ?? "") as StatutAgent | "");
  const [presence, setPresence] = useState<"1" | "0" | "">("1");
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));
  const [creation, setCreation] = useState(() => gestion && paramsUrl.get("nouveau") === "1");
  const services = useServicesRh();
  const postes = usePostesRh();

  useEffect(() => setPage(1), [q, serviceId, posteId, statut, presence]);

  const filtres = {
    q: q || undefined,
    service_id: serviceId ? Number(serviceId) : undefined,
    poste_id: posteId ? Number(posteId) : undefined,
    statut: statut || undefined,
    actif: presence === "" ? undefined : presence === "1",
    tri: tri.valeur,
  };
  const { data, isLoading, error } = useQuery({
    queryKey: ["rh", "personnel", filtres, page],
    queryFn: () => personnelApi.lister({ ...filtres, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  return (
    <div>
      <EnTetePage
        titre="Personnel"
        sousTitre="Dossiers numériques des agents."
        actions={
          <>
            {peut("rh.exports") && <BoutonsExport url="/rh/agents/export" params={filtres} nom="personnel" />}
            {gestion && (
              <button type="button" className="btn-primary" onClick={() => setCreation(true)}>
                <Plus className="h-4 w-4" /> Nouvel agent
              </button>
            )}
          </>
        }
      />

      <div className="barre-filtres mb-4 flex flex-wrap justify-end gap-2">
        <select className="input w-44" aria-label="Service" value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
          <option value="">Tous les services</option>
          {(services.data ?? []).map((s) => (
            <option key={s.id} value={s.id}>
              {s.nom}
            </option>
          ))}
        </select>
        <select className="input w-44" aria-label="Poste" value={posteId} onChange={(e) => setPosteId(e.target.value)}>
          <option value="">Tous les postes</option>
          {(postes.data ?? []).map((p) => (
            <option key={p.id} value={p.id}>
              {p.nom}
            </option>
          ))}
        </select>
        <select className="input w-40" aria-label="Statut" value={statut} onChange={(e) => setStatut(e.target.value as StatutAgent | "")}>
          <option value="">Tous les statuts</option>
          {options(LIBELLES_STATUT_AGENT)}
        </select>
        <select className="input w-44" aria-label="Présence" value={presence} onChange={(e) => setPresence(e.target.value as "1" | "0" | "")}>
          <option value="1">En activité</option>
          <option value="0">Sortis des effectifs</option>
          <option value="">Tous les dossiers</option>
        </select>
        <div className="relative w-72">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input pl-9" placeholder="Nom ou matricule…" value={recherche} onChange={(e) => setRecherche(e.target.value)} />
        </div>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide icone={<Users className="h-10 w-10" />} titre="Aucun dossier" description="Aucun agent ne correspond à ces critères." />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <EnTeteTriable champ="nom_complet" tri={tri}>Nom</EnTeteTriable>
                    <EnTeteTriable champ="service" tri={tri}>Service / poste</EnTeteTriable>
                    <EnTeteTriable champ="statut" tri={tri}>Statut</EnTeteTriable>
                    <th>Contact</th>
                    <EnTeteTriable champ="date_embauche" tri={tri}>Embauche</EnTeteTriable>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((a) => (
                    <tr key={a.id} className={`cursor-pointer ${a.actif ? "" : "opacity-60"}`} onClick={() => ouvrirFiche(a.id)}>
                      <td>
                        <div className="flex items-center gap-3">
                          <PhotoAgent agentId={a.id} photo={a.photo} nom={a.nom_complet} className="h-10 w-8 shrink-0 rounded-md text-xs" />
                          <div className="min-w-0">
                            <LienAgent id={a.id} className="font-medium text-brand-700 hover:underline">
                              {a.nom_complet}
                            </LienAgent>
                            {a.matricule && <div className="text-xs text-slate-500">Mle {a.matricule}</div>}
                          </div>
                        </div>
                      </td>
                      <td className="max-w-[16rem]">
                        <div className="truncate">{a.service_nom ?? "—"}</div>
                        {a.poste_nom && <div className="truncate text-xs text-slate-500" title={a.poste_nom}>{a.poste_nom}</div>}
                      </td>
                      <td>
                        {LIBELLES_STATUT_AGENT[a.statut]}
                        {!a.actif && (
                          <div>
                            <Statut ton="gris">Sorti</Statut>
                          </div>
                        )}
                      </td>
                      <td className="max-w-[14rem]">
                        <div className="truncate">{a.telephone ?? "—"}</div>
                        {a.email && <div className="truncate text-xs text-slate-500" title={a.email}>{a.email}</div>}
                      </td>
                      <td>{formatDate(a.date_embauche)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />
          </>
        )}
      </div>

      {creation && <AgentForm onFermer={() => setCreation(false)} onEnregistre={(a) => ouvrirFiche(a.id)} />}
    </div>
  );
}
