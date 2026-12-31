import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderTree, Loader2, Plus, Printer, ScanBarcode, Search } from "lucide-react";
import { categoriesApi, materielsApi } from "@/api/endpoints";
import { estErreur404, messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtat } from "@/components/Badges";
import { BoutonsExport } from "@/components/BoutonsExport";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { GestionCategories } from "@/components/GestionCategories";
import { ImpressionEtiquettes } from "@/components/ImpressionEtiquettes";
import { Pagination } from "@/components/Pagination";
import { BarreSelection, CaseSelection, EnTeteTriable } from "@/components/TableauAvance";
import { useToast } from "@/components/Toast";
import { formatFCFA, LIBELLES_ETAT } from "@/lib/format";
import { useSelection } from "@/lib/selection";
import { useTri } from "@/lib/tri";
import { useDebounce } from "@/lib/useDebounce";
import type { EtatMateriel, Materiel } from "@/types";

const ETATS: EtatMateriel[] = ["disponible", "en_pret", "en_reparation", "hors_service"];
const PAGE_SIZE = 20;

export function MaterielsPage() {
  const { peut } = useAuth();
  const peutGerer = peut("magasin.gestion");
  const peutExporter = peut("magasin.exports");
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
  const [etiquettesSelection, setEtiquettesSelection] = useState(false);
  const queryClient = useQueryClient();
  const tri = useTri(useCallback(() => setPage(1), []));
  const selection = useSelection<Materiel>();
  const [actionMasse, setActionMasse] = useState<"" | "etat" | "emplacement" | "categorie">("");
  const [valeurMasse, setValeurMasse] = useState("");
  const [envoiMasse, setEnvoiMasse] = useState(false);

  useEffect(() => {
    setPage(1);
  }, [q, categorie, etat]);

  const appliquerMasse = async () => {
    if (!actionMasse) return;
    if (actionMasse === "etat" && !valeurMasse) return toast.avertissement("Choisissez le nouvel état.");
    setEnvoiMasse(true);
    try {
      const valeur = actionMasse === "categorie" ? (valeurMasse ? Number(valeurMasse) : null) : valeurMasse || null;
      const r = await materielsApi.actionsMasse(selection.ids, actionMasse, valeur);
      await queryClient.invalidateQueries({ queryKey: ["materiels"] });
      toast.succes(`${r.modifies} matériel(s) modifié(s).`, {
        detail: r.inchanges ? `${r.inchanges} déjà à cette valeur.` : "Chaque modification est inscrite au journal.",
      });
      selection.vider();
      setActionMasse("");
      setValeurMasse("");
    } catch (e) {
      toast.erreur(messageErreur(e));
    } finally {
      setEnvoiMasse(false);
    }
  };

  const { data: categories = [] } = useQuery({ queryKey: ["categories"], queryFn: categoriesApi.lister });
  const { data, isLoading, error } = useQuery({
    queryKey: ["materiels", { q, categorie, etat, page, tri: tri.valeur }],
    queryFn: () =>
      materielsApi.lister({
        q,
        categorie_id: categorie ? Number(categorie) : null,
        etat,
        tri: tri.valeur,
        page,
        page_size: PAGE_SIZE,
      }),
    placeholderData: keepPreviousData,
  });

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
            {peutExporter && (
              <BoutonsExport
                url="/magasin/exports/materiels"
                params={{ q, categorie_id: categorie ? Number(categorie) : null, etat }}
                nom="materiel"
              />
            )}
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

      <div className="barre-grille card barre-liste mb-4 grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-[1fr_220px_200px]">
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
                    <th className="col-case">
                      <CaseSelection etat={selection.etatPage(data.items)} onChange={() => selection.basculerPage(data.items)} libelle="Cocher toute la page" />
                    </th>
                    <EnTeteTriable champ="reference" tri={tri}>Référence</EnTeteTriable>
                    <EnTeteTriable champ="designation" tri={tri}>Désignation</EnTeteTriable>
                    <EnTeteTriable champ="categorie" tri={tri}>Catégorie</EnTeteTriable>
                    <th className="hidden large:table-cell">Code-barre</th>
                    <EnTeteTriable champ="etat" tri={tri}>État</EnTeteTriable>
                    <EnTeteTriable champ="valeur_achat" tri={tri} droite>Valeur</EnTeteTriable>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((m) => (
                    <tr
                      key={m.id}
                      className={`cursor-pointer hover:bg-brand-50/50 ${selection.estCoche(m.id) ? "ligne-cochee" : ""}`}
                      onClick={() => navigate(`/magasin/materiels/${m.id}`)}
                    >
                      <td className="col-case" onClick={(e) => e.stopPropagation()}>
                        <CaseSelection etat={selection.estCoche(m.id)} onChange={() => selection.basculer(m)} libelle={`Sélectionner ${m.reference}`} />
                      </td>
                      <td className="font-medium text-brand-800">{m.reference}</td>
                      <td className="max-w-xs truncate">{m.designation}</td>
                      <td>{m.categorie_nom ?? "—"}</td>
                      <td className="hidden font-mono text-xs !text-slate-500 large:table-cell">{m.code_barre ?? "—"}</td>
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

      <BarreSelection nombre={selection.nombre} onVider={selection.vider}>
        <button type="button" className="btn-secondary btn-sm" onClick={() => setEtiquettesSelection(true)}>
          <Printer className="h-3.5 w-3.5" /> Étiquettes
        </button>
        {peutExporter && (
          <BoutonsExport url="/magasin/exports/materiels" params={{ ids: selection.ids.join(",") }} nom="materiel_selection" titre="la sélection" />
        )}
        {peutGerer && (
          <>
            <select
              className="input w-auto"
              value={actionMasse}
              onChange={(e) => {
                setActionMasse(e.target.value as typeof actionMasse);
                setValeurMasse("");
              }}
              aria-label="Modifier la sélection"
            >
              <option value="">Modifier…</option>
              <option value="etat">État</option>
              <option value="emplacement">Emplacement</option>
              <option value="categorie">Catégorie</option>
            </select>
            {actionMasse === "etat" && (
              <select className="input w-auto" value={valeurMasse} onChange={(e) => setValeurMasse(e.target.value)} aria-label="Nouvel état">
                <option value="">Nouvel état…</option>
                {(["disponible", "en_reparation", "hors_service"] as const).map((x) => (
                  <option key={x} value={x}>
                    {LIBELLES_ETAT[x]}
                  </option>
                ))}
              </select>
            )}
            {actionMasse === "emplacement" && (
              <input className="input w-48" value={valeurMasse} onChange={(e) => setValeurMasse(e.target.value)} placeholder="Nouvel emplacement (vide = effacer)" aria-label="Nouvel emplacement" />
            )}
            {actionMasse === "categorie" && (
              <select className="input w-auto" value={valeurMasse} onChange={(e) => setValeurMasse(e.target.value)} aria-label="Nouvelle catégorie">
                <option value="">Sans catégorie</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nom}
                  </option>
                ))}
              </select>
            )}
            {actionMasse && (
              <button type="button" className="btn-primary btn-sm" onClick={appliquerMasse} disabled={envoiMasse}>
                {envoiMasse && <Loader2 className="h-3.5 w-3.5 animate-spin" />} Appliquer à {selection.nombre}
              </button>
            )}
          </>
        )}
      </BarreSelection>
      <ImpressionEtiquettes ouvert={etiquettesSelection} materiels={selection.items} onFermer={() => setEtiquettesSelection(false)} />
    </div>
  );
}
