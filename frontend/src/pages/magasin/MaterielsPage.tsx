import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FileSpreadsheet, FolderTree, Plus, Printer, ScanBarcode, Search } from "lucide-react";
import { categoriesApi, materielsApi } from "@/api/endpoints";
import { estErreur404, messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtat } from "@/components/Badges";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { GestionCategories } from "@/components/GestionCategories";
import { ImpressionEtiquettes } from "@/components/ImpressionEtiquettes";
import { Pagination } from "@/components/Pagination";
import { useToast } from "@/components/Toast";
import { formatFCFA, LIBELLES_ETAT } from "@/lib/format";
import { useDebounce } from "@/lib/useDebounce";
import { telecharger } from "@/lib/telecharger";
import type { EtatMateriel } from "@/types";

const ETATS: EtatMateriel[] = ["disponible", "en_pret", "en_reparation", "hors_service"];
const PAGE_SIZE = 20;

export function MaterielsPage() {
  const { peut } = useAuth();
  const peutGerer = peut("magasin.gestion");
  const navigate = useNavigate();
  const toast = useToast();
  const champ = useRef<HTMLInputElement>(null);
  const [saisie, setSaisie] = useState("");
  const [categorie, setCategorie] = useState("");
  const [etat, setEtat] = useState<EtatMateriel | "">("");
  const [page, setPage] = useState(1);
  const q = useDebounce(saisie, 300);
  const [categoriesOuvert, setCategoriesOuvert] = useState(false);
  const [etiquettesOuvert, setEtiquettesOuvert] = useState(false);

  useEffect(() => {
    setPage(1);
  }, [q, categorie, etat]);

  const { data: categories = [] } = useQuery({ queryKey: ["categories"], queryFn: categoriesApi.lister });
  const { data, isLoading, error } = useQuery({
    queryKey: ["materiels", { q, categorie, etat, page }],
    queryFn: () =>
      materielsApi.lister({
        q,
        categorie_id: categorie ? Number(categorie) : null,
        etat,
        page,
        page_size: PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
  });

  const [exportEnCours, setExportEnCours] = useState(false);
  const exporter = async () => {
    setExportEnCours(true);
    try {
      const nom = await telecharger(
        "/magasin/exports/materiels.xlsx",
        { q, categorie_id: categorie ? Number(categorie) : null, etat },
        "materiel.xlsx",
      );
      toast.succes(`Export « ${nom} » prêt.`);
    } catch (err) {
      toast.erreur(messageErreur(err));
    } finally {
      setExportEnCours(false);
    }
  };

  // Douchette : le scan se termine par « Entrée » → recherche exacte par code-barre
  const surTouche = async (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Enter") return;
    const code = saisie.trim();
    if (!code) return;
    try {
      const m = await materielsApi.parCode(code);
      navigate(`/magasin/materiels/${m.id}`);
    } catch (err) {
      if (estErreur404(err)) {
        toast.info(`Aucun code-barre « ${code} » : résultats filtrés par recherche.`);
      } else {
        toast.erreur(messageErreur(err));
      }
      champ.current?.select();
    }
  };

  return (
    <div>
      <EnTetePage
        titre="Matériel"
        sousTitre={data ? `${data.total} article(s)` : undefined}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={exporter} disabled={exportEnCours} title="Exporter la liste filtrée">
              <FileSpreadsheet className="h-4 w-4 text-emerald-600" /> {exportEnCours ? "Export…" : "Excel"}
            </button>
            {data && data.items.length > 0 && (
              <button type="button" className="btn-secondary" onClick={() => setEtiquettesOuvert(true)} title="Étiquettes des matériels affichés">
                <Printer className="h-4 w-4" /> Étiquettes de la page
              </button>
            )}
            {peutGerer && (
              <button type="button" className="btn-secondary" onClick={() => setCategoriesOuvert(true)}>
                <FolderTree className="h-4 w-4" /> Catégories
              </button>
            )}
            {peutGerer && (
              <Link to="/magasin/materiels/nouveau" className="btn-primary">
                <Plus className="h-4 w-4" /> Ajouter
              </Link>
            )}
          </>
        }
      />
      <GestionCategories ouvert={categoriesOuvert} onFermer={() => setCategoriesOuvert(false)} />
      <ImpressionEtiquettes ouvert={etiquettesOuvert} materiels={data?.items ?? []} onFermer={() => setEtiquettesOuvert(false)} />

      <div className="card mb-4 grid grid-cols-1 gap-3 p-4 md:grid-cols-[1fr_220px_200px]">
        <div className="relative">
          <ScanBarcode className="pointer-events-none absolute left-3 top-2.5 h-5 w-5 text-slate-400" />
          <input
            ref={champ}
            autoFocus
            value={saisie}
            onChange={(e) => setSaisie(e.target.value)}
            onKeyDown={surTouche}
            className="input pl-10"
            placeholder="Scanner un code-barre ou rechercher (référence, désignation)…"
          />
        </div>
        <select className="input" value={categorie} onChange={(e) => setCategorie(e.target.value)}>
          <option value="">Toutes les catégories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nom}
            </option>
          ))}
        </select>
        <select className="input" value={etat} onChange={(e) => setEtat(e.target.value as EtatMateriel | "")}>
          <option value="">Tous les états</option>
          {ETATS.map((x) => (
            <option key={x} value={x}>
              {LIBELLES_ETAT[x]}
            </option>
          ))}
        </select>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide
            icone={<Search className="h-10 w-10" />}
            titre="Aucun matériel trouvé"
            description={q || categorie || etat ? "Modifiez la recherche ou les filtres." : "Le catalogue est vide."}
            action={
              peutGerer && !q ? (
                <Link to="/magasin/materiels/nouveau" className="btn-primary">
                  <Plus className="h-4 w-4" /> Ajouter un matériel
                </Link>
              ) : undefined
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <th>Référence</th>
                    <th>Désignation</th>
                    <th>Catégorie</th>
                    <th>Code-barre</th>
                    <th>État</th>
                    <th className="!text-right">Valeur</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((m) => (
                    <tr
                      key={m.id}
                      className="cursor-pointer hover:bg-brand-50/50"
                      onClick={() => navigate(`/magasin/materiels/${m.id}`)}
                    >
                      <td className="font-medium text-brand-800">{m.reference}</td>
                      <td className="max-w-xs truncate">{m.designation}</td>
                      <td>{m.categorie_nom ?? "—"}</td>
                      <td className="font-mono text-xs">{m.code_barre ?? "—"}</td>
                      <td>
                        <BadgeEtat etat={m.etat} />
                      </td>
                      <td className="text-right">{formatFCFA(m.valeur_achat)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </>
        )}
      </div>
    </div>
  );
}
