import { useEffect, useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FilePlus2, FolderOpen, Search } from "lucide-react";
import { documentsApi, personnelApi, type Echeance } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { LIBELLES_CATEGORIE, options, type CategorieDocument } from "@/components/rh/communs";
import { DocumentForm, TableDocuments } from "@/components/rh/Documents";
import { useDebounce } from "@/lib/useDebounce";

const PAGE_SIZE = 20;

export function DocumentsPage() {
  const { peut } = useAuth();
  const gestion = peut("rh.gestion");
  const [recherche, setRecherche] = useState("");
  const q = useDebounce(recherche, 300);
  const [categorie, setCategorie] = useState<CategorieDocument | "">("");
  const [echeance, setEcheance] = useState<Echeance>("");
  const [page, setPage] = useState(1);
  const [ajout, setAjout] = useState(false);

  useEffect(() => setPage(1), [q, categorie, echeance]);

  const filtres = { q, categorie, echeance };
  const { data, isLoading, error } = useQuery({
    queryKey: ["rh", "documents", filtres, page],
    queryFn: () => documentsApi.lister({ ...filtres, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });
  const agents = useQuery({
    queryKey: ["rh", "personnel", "choix"],
    queryFn: () => personnelApi.lister({ actif: true, page_size: 500 }),
    enabled: ajout,
  });

  return (
    <div>
      <EnTetePage
        titre="Documents"
        sousTitre="Pièces des dossiers, avec leurs dates d'expiration."
        actions={
          gestion && (
            <button type="button" className="btn-primary" onClick={() => setAjout(true)}>
              <FilePlus2 className="h-4 w-4" /> Ajouter un document
            </button>
          )
        }
      />

      <div className="barre-filtres mb-4 flex flex-wrap justify-end gap-2">
        <select className="input w-48" aria-label="Expiration" value={echeance} onChange={(e) => setEcheance(e.target.value as Echeance)}>
          <option value="">Toutes les validités</option>
          <option value="expire">Expirés</option>
          <option value="30">Expirent sous 30 jours</option>
          <option value="90">Expirent sous 90 jours</option>
        </select>
        <select className="input w-48" aria-label="Catégorie" value={categorie} onChange={(e) => setCategorie(e.target.value as CategorieDocument | "")}>
          <option value="">Toutes les catégories</option>
          {options(LIBELLES_CATEGORIE)}
        </select>
        <div className="relative w-72">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input pl-9" placeholder="Titre, fichier, agent…" value={recherche} onChange={(e) => setRecherche(e.target.value)} />
        </div>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide icone={<FolderOpen className="h-10 w-10" />} titre="Aucun document" description="Aucun document ne correspond à ces critères." />
        ) : (
          <>
            <TableDocuments documents={data.items} gestion={gestion} avecAgent />
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />
          </>
        )}
      </div>

      {ajout && (
        <DocumentForm
          agents={(agents.data?.items ?? []).map((a) => ({
            valeur: a.id,
            libelle: a.nom_complet,
            detail: [a.matricule, a.service_nom].filter(Boolean).join(" · "),
          }))}
          onFermer={() => setAjout(false)}
        />
      )}
    </div>
  );
}
