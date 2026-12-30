import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FileSignature, Search } from "lucide-react";
import { contratsApi, type Echeance } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { LIBELLES_TYPE_CONTRAT, options, useServicesRh, type TypeContrat } from "@/components/rh/communs";
import { TableContrats } from "@/components/rh/Contrats";
import { useTri } from "@/lib/tri";
import { useDebounce } from "@/lib/useDebounce";

const PAGE_SIZE = 20;

export function ContratsPage() {
  const { peut } = useAuth();
  const [params, setParams] = useSearchParams();
  const echeance = (params.get("echeance") ?? "") as Echeance;
  const [recherche, setRecherche] = useState("");
  const q = useDebounce(recherche, 300);
  const [serviceId, setServiceId] = useState("");
  const [type, setType] = useState<TypeContrat | "">("");
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));
  const services = useServicesRh();

  useEffect(() => setPage(1), [q, serviceId, type, echeance]);

  const filtres = { q, service_id: serviceId ? Number(serviceId) : undefined, type, echeance, tri: tri.valeur };
  const { data, isLoading, error } = useQuery({
    queryKey: ["rh", "contrats", filtres, page],
    queryFn: () => contratsApi.lister({ ...filtres, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  const filtrer = (v: string) =>
    setParams(
      (p) => {
        const n = new URLSearchParams(p);
        if (v) n.set("echeance", v);
        else n.delete("echeance");
        return n;
      },
      { replace: true },
    );

  return (
    <div>
      <EnTetePage titre="Contrats" sousTitre="Échéances et renouvellements. Un contrat s'ajoute depuis la fiche de l'agent." />

      <div className="barre-filtres mb-4 flex flex-wrap justify-end gap-2">
        <select className="input w-52" aria-label="Échéance" value={echeance} onChange={(e) => filtrer(e.target.value)}>
          <option value="">Toutes les échéances</option>
          <option value="expire">Expirés, non renouvelés</option>
          <option value="30">Sous 30 jours</option>
          <option value="60">Sous 60 jours</option>
          <option value="90">Sous 90 jours</option>
        </select>
        <select className="input w-44" aria-label="Type" value={type} onChange={(e) => setType(e.target.value as TypeContrat | "")}>
          <option value="">Tous les types</option>
          {options(LIBELLES_TYPE_CONTRAT)}
        </select>
        <select className="input w-44" aria-label="Service" value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
          <option value="">Tous les services</option>
          {(services.data ?? []).map((s) => (
            <option key={s.id} value={s.id}>
              {s.nom}
            </option>
          ))}
        </select>
        <div className="relative w-72">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input pl-9" placeholder="Agent, matricule, référence…" value={recherche} onChange={(e) => setRecherche(e.target.value)} />
        </div>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide icone={<FileSignature className="h-10 w-10" />} titre="Aucun contrat" description="Aucun contrat ne correspond à ces critères." />
        ) : (
          <>
            <TableContrats contrats={data.items} gestion={peut("rh.gestion")} avecAgent tri={tri} />
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />
          </>
        )}
      </div>
    </div>
  );
}
