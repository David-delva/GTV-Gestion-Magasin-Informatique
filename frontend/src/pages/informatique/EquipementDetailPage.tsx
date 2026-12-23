import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRightLeft,
  Archive,
  Clock,
  HandHelping,
  Pencil,
  Printer,
  Trash2,
  Undo2,
  UserPlus,
  Wrench,
  X,
} from "lucide-react";
import { equipementsApi, logicielsApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtatEquipement, BadgePriorite, BadgeStatutIntervention } from "@/components/Badges";
import { Champ } from "@/components/Champ";
import { CodeBarre } from "@/components/CodeBarre";
import { sujetEquipement } from "@/components/Etiquette";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { ImpressionEtiquettes } from "@/components/ImpressionEtiquettes";
import { EquipementForm } from "@/components/informatique/EquipementForm";
import { NouvelleIntervention } from "@/components/informatique/NouvelleIntervention";
import { PiecesJointes } from "@/components/informatique/PiecesJointes";
import { SERVICES_GTV, texteOuNull, useOptionsAgents } from "@/components/informatique/communs";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { SelectRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import { formatDate, formatDateHeure, formatFCFA, localVersIso, retourParDefaut } from "@/lib/format";
import type { Equipement, EquipementCreate } from "@/types";

type Action = "affecter" | "transferer" | "preter" | "retour" | "reformer" | null;
type Onglet = "historique" | "affectations" | "interventions" | "logiciels" | "pieces";

function Ligne({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-1 gap-x-2 gap-y-0.5 py-1.5 text-sm sm:grid-cols-[150px_1fr]">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-slate-800">{children ?? "—"}</dd>
    </div>
  );
}

/** Affectation, transfert, prêt, retour, réforme : une fenêtre par action, motif toujours possible. */
function FenetreAction({ action, equipement, onFermer }: { action: Action; equipement: Equipement; onFermer: () => void }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const agents = useOptionsAgents();
  const [agent, setAgent] = useState<number | null>(null);
  const [service, setService] = useState("");
  const [emplacement, setEmplacement] = useState("");
  const [motif, setMotif] = useState("");
  const [retourPrevu, setRetourPrevu] = useState(retourParDefaut());
  const [typeRetour, setTypeRetour] = useState<"retour" | "mise_en_reserve">("retour");

  const fermer = () => {
    setAgent(null);
    setService("");
    setEmplacement("");
    setMotif("");
    setRetourPrevu(retourParDefaut());
    setTypeRetour("retour");
    onFermer();
  };

  const executer = useMutation({
    mutationFn: async () => {
      const id = equipement.id;
      const base = { emplacement: texteOuNull(emplacement), motif: texteOuNull(motif) };
      switch (action) {
        case "affecter":
          return equipementsApi.affecter(id, { ...base, agent_id: agent, service: texteOuNull(service) });
        case "transferer":
          return equipementsApi.transferer(id, { ...base, agent_id: agent, service: texteOuNull(service) });
        case "preter":
          if (agent === null) throw new Error("agent");
          return equipementsApi.preter(id, { ...base, agent_id: agent, date_retour_prevue: localVersIso(retourPrevu) });
        case "retour":
          return equipementsApi.retour(id, { ...base, type: typeRetour });
        case "reformer":
          return equipementsApi.reformer(id, motif.trim());
        default:
          return null;
      }
    },
    onSuccess: async () => {
      toast.succes("Opération enregistrée.");
      await queryClient.invalidateQueries({ queryKey: ["info-equipement", equipement.id] });
      await queryClient.invalidateQueries({ queryKey: ["info-equipements"] });
      await queryClient.invalidateQueries({ queryKey: ["info-affectations"] });
      fermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const titres: Record<Exclude<Action, null>, string> = {
    affecter: "Affecter l'équipement",
    transferer: "Transférer à un autre agent ou service",
    preter: "Prêt temporaire",
    retour: equipement.etat === "en_pret" ? "Retour de prêt" : "Retour en stock",
    reformer: "Réformer l'équipement",
  };

  const avecDestinataire = action === "affecter" || action === "transferer";
  const valide =
    (avecDestinataire && (agent !== null || service.trim() !== "")) ||
    (action === "preter" && agent !== null && retourPrevu !== "") ||
    action === "retour" ||
    (action === "reformer" && motif.trim().length >= 3);

  return (
    <Modal
      ouvert={action !== null}
      titre={action ? titres[action] : ""}
      onFermer={fermer}
      largeur="md"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={fermer} disabled={executer.isPending}>
            Annuler
          </button>
          <button
            type="button"
            className={action === "reformer" ? "btn-danger" : "btn-primary"}
            disabled={!valide || executer.isPending}
            onClick={() => executer.mutate()}
          >
            {executer.isPending ? "Enregistrement…" : "Valider"}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          <span className="font-mono font-medium">{equipement.identifiant}</span> · {equipement.designation}
        </p>
        {(avecDestinataire || action === "preter") && (
          <Champ label="Agent" requis={action === "preter"} aide={avecDestinataire ? "Un agent, un service, ou les deux." : undefined}>
            <SelectRecherche options={agents} valeur={agent} onChange={setAgent} placeholder="Rechercher un agent…" />
          </Champ>
        )}
        {avecDestinataire && (
          <Champ label="Service" aide="Vide avec un agent : service de l'agent.">
            <input className="input" list="services-action" value={service} onChange={(e) => setService(e.target.value)} maxLength={100} />
            <datalist id="services-action">
              {SERVICES_GTV.map((s) => (
                <option key={s} value={s} />
              ))}
            </datalist>
          </Champ>
        )}
        {action === "preter" && (
          <Champ label="Retour prévu" requis>
            <input type="datetime-local" className="input" value={retourPrevu} onChange={(e) => setRetourPrevu(e.target.value)} />
          </Champ>
        )}
        {action === "retour" && equipement.etat === "en_service" && (
          <Champ label="Nature du retour">
            <select className="input" value={typeRetour} onChange={(e) => setTypeRetour(e.target.value as "retour" | "mise_en_reserve")}>
              <option value="retour">Retour en stock</option>
              <option value="mise_en_reserve">Mise en réserve</option>
            </select>
          </Champ>
        )}
        {action !== "reformer" && (
          <Champ label="Emplacement" aide={action === "retour" ? "Où l'équipement est rangé." : "Bureau, salle…"}>
            <input className="input" value={emplacement} onChange={(e) => setEmplacement(e.target.value)} maxLength={150} />
          </Champ>
        )}
        <Champ label="Motif" requis={action === "reformer"} aide={action === "reformer" ? "Obsolète, irréparable, perdu… (3 caractères minimum)." : undefined}>
          <textarea rows={2} className="input" value={motif} onChange={(e) => setMotif(e.target.value)} maxLength={1000} />
        </Champ>
        {action === "reformer" && (
          <p className="rounded-lg bg-amber-50 p-3 text-xs text-amber-800">
            La réforme sort l'équipement du parc actif. Son historique reste consultable.
          </p>
        )}
      </div>
    </Modal>
  );
}

function OngletLogiciels({ equipementId, modifiable }: { equipementId: number; modifiable: boolean }) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [choix, setChoix] = useState("");
  const cle = ["info-equipement", equipementId, "logiciels"];
  const { data = [], isLoading } = useQuery({ queryKey: cle, queryFn: () => equipementsApi.logiciels(equipementId) });
  const catalogue = useQuery({
    queryKey: ["info-logiciels", "options"],
    queryFn: () => logicielsApi.lister({ actif: true, page_size: 500 }),
    enabled: modifiable,
  });

  const installer = useMutation({
    mutationFn: (logicielId: number) => logicielsApi.installer(logicielId, equipementId),
    onSuccess: () => {
      setChoix("");
      toast.succes("Installation enregistrée.");
    },
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: cle }),
  });
  const desinstaller = useMutation({
    mutationFn: (logicielId: number) => logicielsApi.desinstaller(logicielId, equipementId),
    onSuccess: () => toast.succes("Logiciel retiré."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: cle }),
  });

  const deja = new Set(data.map((i) => i.logiciel_id));
  const proposes = (catalogue.data?.items ?? []).filter((l) => !deja.has(l.id));

  return (
    <div>
      {modifiable && (
        <div className="mb-3 flex gap-2">
          <select className="input" value={choix} onChange={(e) => setChoix(e.target.value)}>
            <option value="">Ajouter un logiciel installé…</option>
            {proposes.map((l) => (
              <option key={l.id} value={l.id}>
                {l.nom}
                {l.version ? ` ${l.version}` : ""}
              </option>
            ))}
          </select>
          <button type="button" className="btn-secondary shrink-0" disabled={!choix || installer.isPending} onClick={() => installer.mutate(Number(choix))}>
            Ajouter
          </button>
        </div>
      )}
      {isLoading ? (
        <Chargement />
      ) : data.length === 0 ? (
        <p className="py-3 text-sm text-slate-400">Aucun logiciel enregistré sur cet équipement.</p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {data.map((i) => (
            <li key={i.id} className="flex items-center gap-3 py-2 text-sm">
              <div className="flex-1">
                <span className="font-medium">{i.logiciel_nom}</span> {i.logiciel_version && <span className="text-slate-500">{i.logiciel_version}</span>}
                <div className="text-xs text-slate-500">
                  Installé le {formatDate(i.date_installation)}
                  {i.installe_par ? ` par ${i.installe_par}` : ""}
                </div>
              </div>
              {modifiable && (
                <button type="button" className="btn-ghost btn-sm text-red-600" title="Retirer" onClick={() => desinstaller.mutate(i.logiciel_id)}>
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

export function EquipementDetailPage() {
  const { id } = useParams();
  const equipementId = Number(id);
  const { peut } = useAuth();
  const gestion = peut("informatique.gestion");
  const affectations = peut("informatique.affectations");
  const maintenance = peut("informatique.maintenance");
  const administration = peut("informatique.administration");
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [action, setAction] = useState<Action>(null);
  const [onglet, setOnglet] = useState<Onglet>("historique");
  const [edition, setEdition] = useState(false);
  const [etiquette, setEtiquette] = useState(false);
  const [intervention, setIntervention] = useState(false);
  const [suppression, setSuppression] = useState(false);

  const { data: e, isLoading, error } = useQuery({
    queryKey: ["info-equipement", equipementId],
    queryFn: () => equipementsApi.detail(equipementId),
    enabled: Number.isFinite(equipementId),
  });
  const mouvements = useQuery({
    queryKey: ["info-equipement", equipementId, "mouvements"],
    queryFn: () => equipementsApi.mouvements(equipementId),
    enabled: onglet === "historique",
  });
  const historiqueAff = useQuery({
    queryKey: ["info-equipement", equipementId, "affectations"],
    queryFn: () => equipementsApi.affectations(equipementId),
    enabled: onglet === "affectations",
  });
  const interventions = useQuery({
    queryKey: ["info-equipement", equipementId, "interventions"],
    queryFn: () => equipementsApi.interventions(equipementId),
    enabled: onglet === "interventions",
  });

  const supprimer = useMutation({
    mutationFn: () => equipementsApi.supprimer(equipementId),
    onSuccess: async () => {
      toast.succes("Équipement supprimé.");
      await queryClient.invalidateQueries({ queryKey: ["info-equipements"] });
      navigate("/informatique/equipements", { replace: true });
    },
    onError: (err) => {
      toast.erreur(messageErreur(err));
      setSuppression(false);
    },
  });

  const modifier = async (payload: EquipementCreate) => {
    try {
      const { code_barre: _ignore, ...modif } = payload;
      void _ignore;
      await equipementsApi.modifier(equipementId, modif);
      await queryClient.invalidateQueries({ queryKey: ["info-equipement", equipementId] });
      await queryClient.invalidateQueries({ queryKey: ["info-equipements"] });
      toast.succes("Modifications enregistrées.");
      setEdition(false);
    } catch (err) {
      toast.erreur(messageErreur(err));
    }
  };

  if (isLoading) return <Chargement />;
  if (error || !e) return <MessageErreur message={messageErreur(error, "Équipement introuvable.")} />;

  const onglets: { code: Onglet; libelle: string }[] = [
    { code: "historique", libelle: "Historique" },
    { code: "affectations", libelle: "Affectations et prêts" },
    { code: "interventions", libelle: "Interventions" },
    { code: "logiciels", libelle: "Logiciels" },
    { code: "pieces", libelle: "Pièces jointes" },
  ];

  return (
    <div className="space-y-4">
      <Link to="/informatique/equipements" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-700">
        <ArrowLeft className="h-4 w-4" /> Équipements
      </Link>
      <EnTetePage
        titre={e.designation}
        sousTitre={`${e.identifiant} · ${e.type_nom}`}
        actions={
          <>
            <button type="button" className="btn-secondary" onClick={() => setEtiquette(true)} disabled={!e.code_barre}>
              <Printer className="h-4 w-4" /> Étiquette
            </button>
            {gestion && (
              <button type="button" className="btn-secondary" onClick={() => setEdition(true)}>
                <Pencil className="h-4 w-4" /> Modifier
              </button>
            )}
            {administration && (
              <button type="button" className="btn-ghost text-red-600" onClick={() => setSuppression(true)} title="Supprimer (sans historique seulement)">
                <Trash2 className="h-4 w-4" />
              </button>
            )}
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <div className="card p-5">
          <dl className="divide-y divide-slate-100">
            <Ligne label="État">
              <BadgeEtatEquipement etat={e.etat} />
            </Ligne>
            <Ligne label="Affecté à">
              {e.agent_nom || e.service ? [e.agent_nom, e.service].filter(Boolean).join(" · ") : null}
            </Ligne>
            <Ligne label="Emplacement">{e.emplacement}</Ligne>
            <Ligne label="Marque / modèle">{[e.marque, e.modele].filter(Boolean).join(" ") || null}</Ligne>
            <Ligne label="N° de série">{e.numero_serie && <span className="font-mono">{e.numero_serie}</span>}</Ligne>
            <Ligne label="Configuration">{e.configuration && <span className="whitespace-pre-line">{e.configuration}</span>}</Ligne>
            <Ligne label="Acquisition">
              {e.date_acquisition ? `${formatDate(e.date_acquisition)}${e.age_annees != null ? ` (${e.age_annees} an(s))` : ""}` : null}
            </Ligne>
            <Ligne label="Fournisseur">{e.fournisseur}</Ligne>
            <Ligne label="Valeur d'achat">{e.valeur_achat != null ? formatFCFA(e.valeur_achat) : null}</Ligne>
            <Ligne label="Fin de garantie">
              {e.fin_garantie ? (
                <span className={e.garantie_active === false ? "text-slate-400" : ""}>
                  {formatDate(e.fin_garantie)} {e.garantie_active === false ? "(expirée)" : ""}
                </span>
              ) : null}
            </Ligne>
            <Ligne label="Observations">{e.observations && <span className="whitespace-pre-line">{e.observations}</span>}</Ligne>
          </dl>
        </div>

        <div className="space-y-4">
          {e.code_barre && (
            <div className="card p-4">
              <CodeBarre valeur={e.code_barre} className="h-20 w-full" />
            </div>
          )}
          {e.etat !== "reforme" && (affectations || maintenance) && (
            <div className="card space-y-2 p-4">
              <h2 className="mb-1 font-semibold text-slate-800">Actions</h2>
              {affectations && e.etat === "en_stock" && (
                <>
                  <button type="button" className="btn-primary w-full" onClick={() => setAction("affecter")}>
                    <UserPlus className="h-4 w-4" /> Affecter
                  </button>
                  <button type="button" className="btn-secondary w-full" onClick={() => setAction("preter")}>
                    <HandHelping className="h-4 w-4" /> Prêter
                  </button>
                </>
              )}
              {affectations && e.etat === "en_service" && (
                <button type="button" className="btn-primary w-full" onClick={() => setAction("transferer")}>
                  <ArrowRightLeft className="h-4 w-4" /> Transférer
                </button>
              )}
              {affectations && (e.etat === "en_service" || e.etat === "en_pret") && (
                <button type="button" className="btn-secondary w-full" onClick={() => setAction("retour")}>
                  <Undo2 className="h-4 w-4" /> {e.etat === "en_pret" ? "Retour de prêt" : "Retour en stock"}
                </button>
              )}
              {maintenance && (
                <button type="button" className="btn-secondary w-full" onClick={() => setIntervention(true)}>
                  <Wrench className="h-4 w-4" /> Signaler une intervention
                </button>
              )}
              {affectations && e.etat === "en_stock" && (
                <button type="button" className="btn-ghost w-full text-red-600" onClick={() => setAction("reformer")}>
                  <Archive className="h-4 w-4" /> Réformer
                </button>
              )}
              {e.etat === "en_maintenance" && (
                <p className="text-xs text-slate-500">En maintenance : clôturez l'intervention pour rétablir son état.</p>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <div className="flex flex-wrap gap-1 border-b border-slate-100 px-3 pt-2">
          {onglets.map((o) => (
            <button
              key={o.code}
              type="button"
              onClick={() => setOnglet(o.code)}
              className={`rounded-t-md px-3 py-2 text-sm ${onglet === o.code ? "border-b-2 border-brand-600 font-medium text-brand-800" : "text-slate-500 hover:text-slate-800"}`}
            >
              {o.libelle}
            </button>
          ))}
        </div>
        <div className="p-4">
          {onglet === "historique" &&
            (mouvements.isLoading ? (
              <Chargement />
            ) : (mouvements.data ?? []).length === 0 ? (
              <p className="text-sm text-slate-400">Aucun mouvement.</p>
            ) : (
              <ul className="space-y-3">
                {(mouvements.data ?? []).map((m) => (
                  <li key={m.id} className="flex gap-3 text-sm">
                    <Clock className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                    <div>
                      <div>
                        <span className="font-medium text-slate-800">{m.libelle}</span>{" "}
                        <span className="text-slate-500">{formatDateHeure(m.date)}</span>
                      </div>
                      <div className="text-xs text-slate-500">
                        {[m.agent_nom, m.service, m.emplacement].filter(Boolean).join(" · ")}
                        {m.motif ? ` · ${m.motif}` : ""}
                        {m.operateur_nom ? ` · par ${m.operateur_nom}` : ""}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            ))}

          {onglet === "affectations" &&
            (historiqueAff.isLoading ? (
              <Chargement />
            ) : (historiqueAff.data ?? []).length === 0 ? (
              <p className="text-sm text-slate-400">Jamais affecté ni prêté.</p>
            ) : (
              <table className="table-base">
                <thead>
                  <tr>
                    <th>Type</th>
                    <th>Agent / service</th>
                    <th>Début</th>
                    <th>Fin</th>
                    <th>Motif</th>
                  </tr>
                </thead>
                <tbody>
                  {(historiqueAff.data ?? []).map((a) => (
                    <tr key={a.id}>
                      <td>{a.type === "pret" ? "Prêt" : "Affectation"}</td>
                      <td>{[a.agent_nom, a.service].filter(Boolean).join(" · ") || "—"}</td>
                      <td className="text-sm">{formatDateHeure(a.date_debut)}</td>
                      <td className="text-sm">
                        {a.date_fin ? formatDateHeure(a.date_fin) : a.en_retard ? <span className="font-medium text-red-600">En retard</span> : "En cours"}
                      </td>
                      <td className="text-sm text-slate-600">{a.motif ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ))}

          {onglet === "interventions" &&
            (interventions.isLoading ? (
              <Chargement />
            ) : (interventions.data ?? []).length === 0 ? (
              <p className="text-sm text-slate-400">Aucune intervention.</p>
            ) : (
              <table className="table-base">
                <thead>
                  <tr>
                    <th>N°</th>
                    <th>Demande</th>
                    <th>Description</th>
                    <th>Priorité</th>
                    <th>Statut</th>
                  </tr>
                </thead>
                <tbody>
                  {(interventions.data ?? []).map((i) => (
                    <tr key={i.id} className="cursor-pointer hover:bg-slate-50" onClick={() => navigate(`/informatique/interventions/${i.id}`)}>
                      <td className="font-mono text-sm">{i.numero}</td>
                      <td className="text-sm">{formatDate(i.date_demande)}</td>
                      <td className="max-w-md truncate text-sm">{i.description}</td>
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
            ))}

          {onglet === "logiciels" && <OngletLogiciels equipementId={equipementId} modifiable={gestion} />}
          {onglet === "pieces" && <PiecesJointes entite="equipement" id={equipementId} modifiable={gestion} />}
        </div>
      </div>

      <FenetreAction action={action} equipement={e} onFermer={() => setAction(null)} />
      <NouvelleIntervention ouvert={intervention} onFermer={() => setIntervention(false)} equipementId={equipementId} />
      <ImpressionEtiquettes ouvert={etiquette} materiels={[sujetEquipement(e)]} onFermer={() => setEtiquette(false)} />
      <Modal ouvert={edition} titre={`Modifier ${e.identifiant}`} onFermer={() => setEdition(false)} largeur="lg">
        {edition && <EquipementForm initial={e} onValider={modifier} onAnnuler={() => setEdition(false)} />}
      </Modal>
      <ConfirmDialog
        ouvert={suppression}
        titre="Supprimer cet équipement ?"
        danger
        libelleConfirmer="Supprimer"
        enCours={supprimer.isPending}
        message={`${e.identifiant} sera supprimé. Un équipement qui a un historique ne peut pas être supprimé : réformez-le.`}
        onAnnuler={() => setSuppression(false)}
        onConfirmer={() => supprimer.mutate()}
      />
    </div>
  );
}
