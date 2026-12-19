import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FileSpreadsheet, Laptop, Plus, Printer, ScanBarcode, Shapes, X } from "lucide-react";
import { equipementsApi } from "@/api/informatique";
import { estErreur404, messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtatEquipement } from "@/components/Badges";
import { sujetEquipement } from "@/components/Etiquette";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { ImpressionEtiquettes } from "@/components/ImpressionEtiquettes";
import { ETATS_EQUIPEMENT, useTelechargement, useTypesEquipement } from "@/components/informatique/communs";
import { GestionTypes } from "@/components/informatique/GestionTypes";
import { Pagination } from "@/components/Pagination";
import { useToast } from "@/components/Toast";
import { formatDate, LIBELLES_ETAT_EQUIPEMENT } from "@/lib/format";
import { useDebounce } from "@/lib/useDebounce";
import type { EtatEquipement } from "@/types";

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
  const { enCours, lancer } = useTelechargement();

  useEffect(() => setPage(1), [q, type, etat, serviceQ, agentId]);

  const { data: types = [] } = useTypesEquipement();
  const filtres = { q, etat, type_id: type ? Number(type) : null, service: serviceQ, agent_id: agentId };
  const { data, isLoading, error } = useQuery({
    queryKey: ["info-equipements", filtres, page],
    queryFn: () => equipementsApi.lister({ ...filtres, inclure_reformes: etat === "reforme", page, page_size: PAGE_SIZE }),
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
              <button
                type="button"
                className="btn-secondary"
                disabled={enCours !== null}
                onClick={() => lancer("/informatique/exports/equipements.xlsx", { q, etat, type_id: filtres.type_id, service: serviceQ }, "parc_informatique.xlsx")}
                title="Exporter la liste filtrée"
              >
                <FileSpreadsheet className="h-4 w-4 text-emerald-600" /> Excel
              </button>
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

      <div className="card mb-4 grid grid-cols-1 gap-3 p-4 md:grid-cols-[1fr_200px_180px_180px]">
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
          <button type="button" className="btn-ghost btn-sm" onClick={() => setParams({})} title="Retirer ce filtre">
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
                    <th>Identifiant</th>
                    <th>Équipement</th>
                    <th>Affecté à</th>
                    <th>Emplacement</th>
                    <th>Garantie</th>
                    <th>État</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((e) => (
                    <tr key={e.id} className="cursor-pointer hover:bg-slate-50" onClick={() => navigate(`/informatique/equipements/${e.id}`)}>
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
                      <td className="text-sm">{e.emplacement ?? "—"}</td>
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
    </div>
  );
}
