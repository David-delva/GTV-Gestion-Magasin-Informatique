import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Laptop, Loader2, Plus, Printer, ScanBarcode, Shapes, X } from "lucide-react";
import { equipementsApi } from "@/api/informatique";
import { estErreur404, messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtatEquipement } from "@/components/Badges";
import { BoutonsExport } from "@/components/BoutonsExport";
import { sujetEquipement } from "@/components/Etiquette";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { ImpressionEtiquettes } from "@/components/ImpressionEtiquettes";
import { ETATS_EQUIPEMENT, useTypesEquipement } from "@/components/informatique/communs";
import { GestionTypes } from "@/components/informatique/GestionTypes";
import { Pagination } from "@/components/Pagination";
import { BarreSelection, CaseSelection, EnTeteTriable } from "@/components/TableauAvance";
import { useToast } from "@/components/Toast";
import { formatDate, LIBELLES_ETAT_EQUIPEMENT } from "@/lib/format";
import { useSelection } from "@/lib/selection";
import { useTri } from "@/lib/tri";
import { useDebounce } from "@/lib/useDebounce";
import type { Equipement, EtatEquipement } from "@/types";

const PAGE_SIZE = 20;

export function EquipementsPage() {
  const { peut } = useAuth();
  const gestion = peut("informatique.gestion");
  const navigate = useNavigate();
  const toast = useToast();
  const champ = useRef<HTMLInputElement>(null);
  const [saisie, setSaisie] = useState("");
  const q = useDebounce(saisie, 300);
  const [type, setType] = useState("");
  const [etat, setEtat] = useState<EtatEquipement | "">("");
  const [service, setService] = useState("");
  const serviceQ = useDebounce(service, 300);
  const [page, setPage] = useState(1);
  const [params, setParams] = useSearchParams();
  const agentId = Number(params.get("agent")) || null;
  const [typesOuvert, setTypesOuvert] = useState(false);
  const [etiquettesOuvert, setEtiquettesOuvert] = useState(false);
  const [etiquettesSelection, setEtiquettesSelection] = useState(false);
  const queryClient = useQueryClient();
  const tri = useTri(useCallback(() => setPage(1), []));
  const selection = useSelection<Equipement>();
  const [actionMasse, setActionMasse] = useState<"" | "emplacement" | "service" | "type">("");
  const [valeurMasse, setValeurMasse] = useState("");
  const [envoiMasse, setEnvoiMasse] = useState(false);

  useEffect(() => setPage(1), [q, type, etat, serviceQ, agentId]);

  const appliquerMasse = async () => {
    if (!actionMasse) return;
    if (actionMasse === "type" && !valeurMasse) return toast.avertissement("Choisissez le nouveau type.");
    setEnvoiMasse(true);
    try {
      const valeur = actionMasse === "type" ? Number(valeurMasse) : valeurMasse || null;
      const r = await equipementsApi.actionsMasse(selection.ids, actionMasse, valeur);
      await queryClient.invalidateQueries({ queryKey: ["info-equipements"] });
      toast.succes(`${r.modifies} équipement(s) modifié(s).`, {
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

  const { data: types = [] } = useTypesEquipement();
  const filtres = { q, etat, type_id: type ? Number(type) : null, service: serviceQ, agent_id: agentId };
  const { data, isLoading, error } = useQuery({
    queryKey: ["info-equipements", filtres, page, tri.valeur],
    queryFn: () =>
      equipementsApi.lister({ ...filtres, inclure_reformes: etat === "reforme", tri: tri.valeur, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  // Douchette : le scan se termine par « Entrée » → ouverture directe de la fiche
  const surTouche = async (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Enter") return;
    const code = saisie.trim();
    if (!code) return;
    try {
      const eq = await equipementsApi.parCode(code);
      navigate(`/informatique/equipements/${eq.id}`);
    } catch (err) {
      if (estErreur404(err)) toast.info(`Aucun équipement avec le code « ${code} » : résultats filtrés par recherche.`);
      else toast.erreur(messageErreur(err));
      champ.current?.select();
    }
  };

  return (
    <div>
      <EnTetePage
        titre="Équipements"
        sousTitre={data ? `${data.total} équipement(s)` : undefined}
        actions={
          <>
            {peut("informatique.exports") && (
              <BoutonsExport
                url="/informatique/exports/equipements"
                params={{ q, etat, type_id: filtres.type_id, service: serviceQ }}
                nom="parc_informatique"
              />
            )}
            {data && data.items.length > 0 && (
              <button type="button" className="btn-secondary" onClick={() => setEtiquettesOuvert(true)}>
                <Printer className="h-4 w-4" /> Étiquettes de la page
              </button>
            )}
            {gestion && (
              <button type="button" className="btn-secondary" onClick={() => setTypesOuvert(true)}>
                <Shapes className="h-4 w-4" /> Types
              </button>
            )}
            {gestion && (
              <Link to="/informatique/equipements/nouveau" className="btn-primary">
                <Plus className="h-4 w-4" /> Ajouter
              </Link>
            )}
          </>
        }
      />
      <GestionTypes ouvert={typesOuvert} onFermer={() => setTypesOuvert(false)} />
      <ImpressionEtiquettes ouvert={etiquettesOuvert} materiels={(data?.items ?? []).map(sujetEquipement)} onFermer={() => setEtiquettesOuvert(false)} />

      <div className="barre-grille card barre-liste mb-4 grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-[1fr_200px_180px_180px]">
        <div className="relative">
          <ScanBarcode className="pointer-events-none absolute left-3 top-2.5 h-5 w-5 text-slate-400" />
          <input
            ref={champ}
            autoFocus
            value={saisie}
            onChange={(e) => setSaisie(e.target.value)}
            onKeyDown={surTouche}
            className="input pl-10"
            placeholder="Scanner ou rechercher (identifiant, n° de série, marque, agent…)"
          />
        </div>
        <select className="input" value={type} onChange={(e) => setType(e.target.value)}>
          <option value="">Tous les types</option>
          {types.map((t) => (
            <option key={t.id} value={t.id}>
              {t.nom}
            </option>
          ))}
        </select>
        <select className="input" value={etat} onChange={(e) => setEtat(e.target.value as EtatEquipement | "")}>
          <option value="">Tous (hors réformés)</option>
          {ETATS_EQUIPEMENT.map((e) => (
            <option key={e} value={e}>
              {LIBELLES_ETAT_EQUIPEMENT[e]}
            </option>
          ))}
        </select>
        <input className="input" placeholder="Service" value={service} onChange={(e) => setService(e.target.value)} />
      </div>

      {agentId !== null && (
        <div className="mb-4 flex items-center gap-2 text-sm text-slate-600">
          Équipements de l'agent{data?.items[0]?.agent_nom ? ` ${data.items[0].agent_nom}` : ""}
          <button
            type="button"
            className="btn-ghost btn-sm"
            onClick={() =>
              setParams((p) => {
                const n = new URLSearchParams(p);
                n.delete("agent");
                return n;
              })
            }
            title="Retirer ce filtre"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide icone={<Laptop className="h-10 w-10" />} titre="Aucun équipement" description={q || type || etat || serviceQ ? "Modifiez les filtres." : undefined} />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <th className="col-case">
                      <CaseSelection etat={selection.etatPage(data.items)} onChange={() => selection.basculerPage(data.items)} libelle="Cocher toute la page" />
                    </th>
                    <EnTeteTriable champ="identifiant" tri={tri}>Identifiant</EnTeteTriable>
                    <EnTeteTriable champ="type" tri={tri}>Équipement</EnTeteTriable>
                    <EnTeteTriable champ="agent" tri={tri}>Affecté à</EnTeteTriable>
                    <EnTeteTriable champ="emplacement" tri={tri}>Emplacement</EnTeteTriable>
                    <EnTeteTriable champ="fin_garantie" tri={tri}>Garantie</EnTeteTriable>
                    <EnTeteTriable champ="etat" tri={tri}>État</EnTeteTriable>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((e) => (
                    <tr
                      key={e.id}
                      className={`cursor-pointer hover:bg-slate-50 ${selection.estCoche(e.id) ? "ligne-cochee" : ""}`}
                      onClick={() => navigate(`/informatique/equipements/${e.id}`)}
                    >
                      <td className="col-case" onClick={(ev) => ev.stopPropagation()}>
                        <CaseSelection etat={selection.estCoche(e.id)} onChange={() => selection.basculer(e)} libelle={`Sélectionner ${e.identifiant}`} />
                      </td>
                      <td className="font-mono text-sm font-medium text-brand-800">{e.identifiant}</td>
                      <td>
                        <div className="font-medium text-slate-800">{e.designation}</div>
                        <div className="text-xs text-slate-500">
                          {e.type_nom}
                          {e.numero_serie ? ` · S/N ${e.numero_serie}` : ""}
                        </div>
                      </td>
                      <td className="text-sm">
                        {e.agent_nom ?? "—"}
                        {e.service && <div className="text-xs text-slate-500">{e.service}</div>}
                      </td>
                      <td className="max-w-[14rem] truncate text-sm" title={e.emplacement ?? undefined}>{e.emplacement ?? "—"}</td>
                      <td className="text-sm">
                        {e.fin_garantie ? (
                          <span className={e.garantie_active === false ? "text-slate-400" : ""}>{formatDate(e.fin_garantie)}</span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td>
                        <BadgeEtatEquipement etat={e.etat} />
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

      <BarreSelection nombre={selection.nombre} onVider={selection.vider}>
        <button type="button" className="btn-secondary btn-sm" onClick={() => setEtiquettesSelection(true)}>
          <Printer className="h-3.5 w-3.5" /> Étiquettes
        </button>
        {peut("informatique.exports") && (
          <BoutonsExport url="/informatique/exports/equipements" params={{ ids: selection.ids.join(","), inclure_reformes: true }} nom="parc_selection" titre="la sélection" />
        )}
        {gestion && (
          <>
            <select
              className="input w-auto"
              value={actionMasse}
              onChange={(ev) => {
                setActionMasse(ev.target.value as typeof actionMasse);
                setValeurMasse("");
              }}
              aria-label="Modifier la sélection"
            >
              <option value="">Modifier…</option>
              <option value="emplacement">Emplacement</option>
              <option value="service">Service</option>
              <option value="type">Type</option>
            </select>
            {(actionMasse === "emplacement" || actionMasse === "service") && (
              <input
                className="input w-48"
                value={valeurMasse}
                onChange={(ev) => setValeurMasse(ev.target.value)}
                placeholder={actionMasse === "service" ? "Nouveau service (vide = effacer)" : "Nouvel emplacement (vide = effacer)"}
                aria-label="Nouvelle valeur"
              />
            )}
            {actionMasse === "type" && (
              <select className="input w-auto" value={valeurMasse} onChange={(ev) => setValeurMasse(ev.target.value)} aria-label="Nouveau type">
                <option value="">Nouveau type…</option>
                {types
                  .filter((t) => t.actif)
                  .map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.nom}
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
      <ImpressionEtiquettes ouvert={etiquettesSelection} materiels={selection.items.map(sujetEquipement)} onFermer={() => setEtiquettesSelection(false)} />
    </div>
  );
}
