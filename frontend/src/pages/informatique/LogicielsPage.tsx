import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppWindow, MonitorDown, Pencil, Plus, Power, Search, X } from "lucide-react";
import { logicielsApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { EnTeteTriable } from "@/components/TableauAvance";
import { BadgeActif } from "@/components/Badges";
import { BoutonsExport } from "@/components/BoutonsExport";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { texteOuNull, useOptionsEquipements } from "@/components/informatique/communs";
import { Modal } from "@/components/Modal";
import { Pagination } from "@/components/Pagination";
import { SelectRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import { useTri } from "@/lib/tri";
import { formatDate, formatFCFA, LIBELLES_TYPE_LICENCE } from "@/lib/format";
import { useDebounce } from "@/lib/useDebounce";
import type { Logiciel, LogicielIn } from "@/types";

const PAGE_SIZE = 20;
type TypeLicence = Logiciel["type_licence"];

interface Saisie {
  nom: string;
  editeur: string;
  version: string;
  type_licence: TypeLicence;
  reference_licence: string;
  nb_licences: string;
  date_acquisition: string;
  date_expiration: string;
  fournisseur: string;
  cout: string;
  observations: string;
}

function versSaisie(l?: Logiciel): Saisie {
  return {
    nom: l?.nom ?? "",
    editeur: l?.editeur ?? "",
    version: l?.version ?? "",
    type_licence: l?.type_licence ?? "perpetuelle",
    reference_licence: l?.reference_licence ?? "",
    nb_licences: l?.nb_licences != null ? String(l.nb_licences) : "",
    date_acquisition: l?.date_acquisition ?? "",
    date_expiration: l?.date_expiration ?? "",
    fournisseur: l?.fournisseur ?? "",
    cout: l?.cout != null ? String(l.cout) : "",
    observations: l?.observations ?? "",
  };
}

const entier = (v: string) => /^\d*$/.test(v.trim());

function versPayload(s: Saisie): LogicielIn {
  return {
    nom: s.nom.trim(),
    editeur: texteOuNull(s.editeur),
    version: texteOuNull(s.version),
    type_licence: s.type_licence,
    reference_licence: texteOuNull(s.reference_licence),
    nb_licences: s.nb_licences.trim() ? Number(s.nb_licences) : null,
    date_acquisition: s.date_acquisition || null,
    date_expiration: s.date_expiration || null,
    fournisseur: texteOuNull(s.fournisseur),
    cout: s.cout.trim() ? Number(s.cout) : null,
    observations: texteOuNull(s.observations),
  };
}

function Installations({ logiciel, modifiable }: { logiciel: Logiciel; modifiable: boolean }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const options = useOptionsEquipements();
  const [equipement, setEquipement] = useState<number | null>(null);
  const cle = ["info-logiciel", logiciel.id, "installations"];
  const { data = [], isLoading } = useQuery({ queryKey: cle, queryFn: () => logicielsApi.installations(logiciel.id) });

  const rafraichir = async () => {
    await queryClient.invalidateQueries({ queryKey: cle });
    await queryClient.invalidateQueries({ queryKey: ["info-logiciels"] });
  };
  const installer = useMutation({
    mutationFn: (eqId: number) => logicielsApi.installer(logiciel.id, eqId),
    onSuccess: () => {
      setEquipement(null);
      toast.succes("Installation enregistrée.");
    },
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: rafraichir,
  });
  const retirer = useMutation({
    mutationFn: (eqId: number) => logicielsApi.desinstaller(logiciel.id, eqId),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: rafraichir,
  });

  const installes = new Set(data.map((i) => i.equipement_id));
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">
        {data.length} installation(s)
        {logiciel.nb_licences != null ? ` pour ${logiciel.nb_licences} licence(s)` : ""}.
        {logiciel.depassement && <span className="ml-1 font-medium text-red-600">Plus d'installations que de licences.</span>}
      </p>
      {modifiable && (
        <div className="flex gap-2">
          <div className="flex-1">
            <SelectRecherche options={options.filter((o) => !installes.has(o.valeur))} valeur={equipement} onChange={setEquipement} placeholder="Équipement où il est installé…" />
          </div>
          <button type="button" className="btn-secondary shrink-0" disabled={equipement === null || installer.isPending} onClick={() => equipement !== null && installer.mutate(equipement)}>
            Ajouter
          </button>
        </div>
      )}
      {isLoading ? (
        <Chargement />
      ) : data.length === 0 ? (
        <p className="text-sm text-slate-400">Aucune installation enregistrée.</p>
      ) : (
        <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto">
          {data.map((i) => (
            <li key={i.id} className="flex items-center gap-3 py-2 text-sm">
              <Link to={`/informatique/equipements/${i.equipement_id}`} className="flex-1 font-mono text-brand-700 hover:underline">
                {i.equipement_identifiant}
              </Link>
              <span className="text-xs text-slate-500">{formatDate(i.date_installation)}</span>
              {modifiable && (
                <button type="button" className="btn-ghost btn-sm text-red-600" title="Retirer" onClick={() => retirer.mutate(i.equipement_id)}>
                  <X className="h-4 w-4" />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Logiciels et licences : nombre de postes, échéances, dépassements. */
export function LogicielsPage() {
  const { peut } = useAuth();
  const gestion = peut("informatique.gestion");
  const toast = useToast();
  const queryClient = useQueryClient();
  const [paramsUrl] = useSearchParams();
  // Recherche reçue de la palette Ctrl+K (?q=)
  const [recherche, setRecherche] = useState(() => paramsUrl.get("q") ?? "");
  const q = useDebounce(recherche, 300);
  const [aEcheance, setAEcheance] = useState(false);
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));
  const [formulaire, setFormulaire] = useState<{ cible?: Logiciel; saisie: Saisie } | null>(null);
  const [installations, setInstallations] = useState<Logiciel | null>(null);

  useEffect(() => setPage(1), [q, aEcheance]);

  const { data, isLoading, error } = useQuery({
    queryKey: ["info-logiciels", q, aEcheance, page, tri.valeur],
    queryFn: () => logicielsApi.lister({ q, a_echeance: aEcheance || undefined, tri: tri.valeur, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  const invalider = () => queryClient.invalidateQueries({ queryKey: ["info-logiciels"] });

  const enregistrer = useMutation({
    mutationFn: async (f: { cible?: Logiciel; saisie: Saisie }) =>
      f.cible ? logicielsApi.modifier(f.cible.id, versPayload(f.saisie)) : logicielsApi.creer(versPayload(f.saisie)),
    onSuccess: async () => {
      toast.succes("Logiciel enregistré.");
      setFormulaire(null);
      await invalider();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const basculer = useMutation({
    mutationFn: (l: Logiciel) => logicielsApi.modifier(l.id, { actif: !l.actif }),
    onSuccess: invalider,
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const s = formulaire?.saisie;
  const maj = (p: Partial<Saisie>) => setFormulaire((f) => (f ? { ...f, saisie: { ...f.saisie, ...p } } : f));
  const valide = s !== undefined && s.nom.trim() !== "" && entier(s.nb_licences) && entier(s.cout) && (!s.date_acquisition || !s.date_expiration || s.date_expiration >= s.date_acquisition);

  return (
    <div>
      <EnTetePage
        titre="Logiciels et licences"
        actions={
          <>
            {peut("informatique.exports") && (
              <BoutonsExport url="/informatique/exports/logiciels" nom="logiciels" titre="les logiciels" />
            )}
            {gestion && (
              <button type="button" className="btn-primary" onClick={() => setFormulaire({ saisie: versSaisie() })}>
                <Plus className="h-4 w-4" /> Nouveau logiciel
              </button>
            )}
          </>
        }
      />

      <div className="barre-filtres mb-4 flex flex-wrap items-center justify-end gap-3">
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={aEcheance} onChange={(e) => setAEcheance(e.target.checked)} />
          Expirées ou à renouveler
        </label>
        <div className="relative w-80">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input pl-9" placeholder="Nom, éditeur, référence…" value={recherche} onChange={(e) => setRecherche(e.target.value)} />
        </div>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide icone={<AppWindow className="h-10 w-10" />} titre="Aucun logiciel" />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <EnTeteTriable champ="nom" tri={tri}>Logiciel</EnTeteTriable>
                    <EnTeteTriable champ="type_licence" tri={tri}>Licence</EnTeteTriable>
                    <EnTeteTriable champ="nb_licences" tri={tri}>Postes</EnTeteTriable>
                    <EnTeteTriable champ="date_expiration" tri={tri}>Expiration</EnTeteTriable>
                    <EnTeteTriable champ="cout" tri={tri}>Coût</EnTeteTriable>
                    <th>Statut</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((l) => (
                    <tr key={l.id} className={!l.actif ? "opacity-60" : undefined}>
                      <td>
                        <div className="font-medium text-slate-800">
                          {l.nom} {l.version && <span className="font-normal text-slate-500">{l.version}</span>}
                        </div>
                        <div className="text-xs text-slate-500">{l.editeur ?? ""}</div>
                      </td>
                      <td className="text-sm">
                        {LIBELLES_TYPE_LICENCE[l.type_licence]}
                        {l.reference_licence && <div className="font-mono text-xs text-slate-500">{l.reference_licence}</div>}
                      </td>
                      <td className={`text-sm ${l.depassement ? "font-medium text-red-600" : ""}`}>
                        {l.nb_installations}
                        {l.nb_licences != null ? ` / ${l.nb_licences}` : ""}
                      </td>
                      <td className="text-sm">
                        {l.date_expiration ? (
                          <span className={l.expire ? "font-medium text-red-600" : l.expire_bientot ? "font-medium text-orange-600" : ""}>
                            {formatDate(l.date_expiration)}
                            {l.expire ? " (expirée)" : ""}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="text-sm">{l.cout != null ? formatFCFA(l.cout) : "—"}</td>
                      <td>
                        <BadgeActif actif={l.actif} />
                      </td>
                      <td className="text-right">
                        <div className="inline-flex gap-1">
                          <button type="button" className="btn-ghost btn-sm" title="Installations" onClick={() => setInstallations(l)}>
                            <MonitorDown className="h-4 w-4" />
                          </button>
                          {gestion && (
                            <>
                              <button type="button" className="btn-ghost btn-sm" title="Modifier" onClick={() => setFormulaire({ cible: l, saisie: versSaisie(l) })}>
                                <Pencil className="h-4 w-4" />
                              </button>
                              <button
                                type="button"
                                className={`btn-ghost btn-sm ${l.actif ? "text-red-600" : "text-emerald-600"}`}
                                title={l.actif ? "Désactiver" : "Réactiver"}
                                onClick={() => basculer.mutate(l)}
                              >
                                <Power className="h-4 w-4" />
                              </button>
                            </>
                          )}
                        </div>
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

      <Modal
        ouvert={formulaire !== null}
        titre={formulaire?.cible ? `Modifier ${formulaire.cible.nom}` : "Nouveau logiciel"}
        onFermer={() => setFormulaire(null)}
        largeur="lg"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={() => setFormulaire(null)} disabled={enregistrer.isPending}>
              Annuler
            </button>
            <button type="button" className="btn-primary" disabled={!valide || enregistrer.isPending} onClick={() => formulaire && enregistrer.mutate(formulaire)}>
              Enregistrer
            </button>
          </>
        }
      >
        {s && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <Champ label="Nom" requis className="md:col-span-2">
              <input autoFocus className="input" value={s.nom} onChange={(e) => maj({ nom: e.target.value })} maxLength={150} />
            </Champ>
            <Champ label="Version">
              <input className="input" value={s.version} onChange={(e) => maj({ version: e.target.value })} maxLength={50} />
            </Champ>
            <Champ label="Éditeur">
              <input className="input" value={s.editeur} onChange={(e) => maj({ editeur: e.target.value })} maxLength={150} />
            </Champ>
            <Champ label="Type de licence">
              <select className="input" value={s.type_licence} onChange={(e) => maj({ type_licence: e.target.value as TypeLicence })}>
                {(Object.keys(LIBELLES_TYPE_LICENCE) as TypeLicence[]).map((t) => (
                  <option key={t} value={t}>
                    {LIBELLES_TYPE_LICENCE[t]}
                  </option>
                ))}
              </select>
            </Champ>
            <Champ label="Nombre de licences" erreur={entier(s.nb_licences) ? undefined : "Nombre entier."} aide="Vide : illimité.">
              <input inputMode="numeric" className="input" value={s.nb_licences} onChange={(e) => maj({ nb_licences: e.target.value })} />
            </Champ>
            <Champ label="Référence / clé de licence" className="md:col-span-3" aide="Évitez d'y noter une clé complète si le poste est partagé.">
              <input className="input font-mono" value={s.reference_licence} onChange={(e) => maj({ reference_licence: e.target.value })} maxLength={150} />
            </Champ>
            <Champ label="Acquisition">
              <input type="date" className="input" value={s.date_acquisition} onChange={(e) => maj({ date_acquisition: e.target.value })} />
            </Champ>
            <Champ label="Expiration" erreur={s.date_acquisition && s.date_expiration && s.date_expiration < s.date_acquisition ? "Avant l'acquisition." : undefined}>
              <input type="date" className="input" value={s.date_expiration} onChange={(e) => maj({ date_expiration: e.target.value })} />
            </Champ>
            <Champ label="Coût (FCFA)" erreur={entier(s.cout) ? undefined : "Nombre entier."}>
              <input inputMode="numeric" className="input" value={s.cout} onChange={(e) => maj({ cout: e.target.value })} />
            </Champ>
            <Champ label="Fournisseur" className="md:col-span-3">
              <input className="input" value={s.fournisseur} onChange={(e) => maj({ fournisseur: e.target.value })} maxLength={150} />
            </Champ>
            <Champ label="Observations" className="md:col-span-3">
              <textarea rows={2} className="input" value={s.observations} onChange={(e) => maj({ observations: e.target.value })} maxLength={4000} />
            </Champ>
          </div>
        )}
      </Modal>

      <Modal ouvert={installations !== null} titre={`Installations : ${installations?.nom ?? ""}`} onFermer={() => setInstallations(null)} largeur="md">
        {installations && <Installations logiciel={installations} modifiable={gestion} />}
      </Modal>
    </div>
  );
}
