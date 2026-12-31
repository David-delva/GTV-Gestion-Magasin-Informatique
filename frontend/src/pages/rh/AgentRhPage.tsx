import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, FilePlus2, LogOut, Pencil, Trash2, Undo2 } from "lucide-react";
import { contratsApi, documentsApi, personnelApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { texteOuNull } from "@/components/informatique/communs";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { PanneauVide } from "@/components/Panneau";
import { AgentForm } from "@/components/rh/AgentForm";
import { LIBELLES_STATUT_AGENT, useActualiserRh } from "@/components/rh/communs";
import { ContratForm, TableContrats } from "@/components/rh/Contrats";
import { DocumentForm, TableDocuments } from "@/components/rh/Documents";
import { useOuvrirFiche } from "@/components/rh/LienAgent";
import { PhotoAgent } from "@/components/rh/PhotoAgent";
import { useToast } from "@/components/Toast";
import { aujourdhui, formatDate, formatDateHeure } from "@/lib/format";
import type { AgentRhOut, EvenementOut } from "@/types";

type Onglet = "identite" | "contrats" | "documents" | "historique";

const LIBELLES_EVENEMENT: Record<string, string> = {
  creation: "Dossier créé",
  statut: "Changement de statut",
  poste: "Changement de poste",
  service: "Changement de service",
  sortie: "Sortie des effectifs",
  reintegration: "Réintégration",
};

function Fiche({ titre, lignes }: { titre: string; lignes: [string, ReactNode][] }) {
  return (
    <section className="card overflow-hidden">
      <h2 className="border-b border-slate-200 px-4 py-2.5 text-sm font-semibold text-brand-900">{titre}</h2>
      <dl className="divide-y divide-slate-100 text-sm">
        {lignes.map(([libelle, valeur]) => (
          <div key={libelle} className="flex justify-between gap-4 px-4 py-2">
            <dt className="shrink-0 text-slate-500">{libelle}</dt>
            <dd className="min-w-0 break-words text-right font-medium text-slate-800">{valeur || "—"}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Identite({ a }: { a: AgentRhOut }) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Fiche
        titre="Situation"
        lignes={[
          ["Matricule", a.matricule],
          ["Statut", LIBELLES_STATUT_AGENT[a.statut]],
          ["Poste", a.poste_nom],
          ["Service", a.service_nom],
          ["Date d'embauche", a.date_embauche && formatDate(a.date_embauche)],
          ["Retraite prévue", a.date_retraite && formatDate(a.date_retraite)],
        ]}
      />
      <Fiche
        titre="Coordonnées et numéros"
        lignes={[
          ["Date de naissance", a.date_naissance && formatDate(a.date_naissance)],
          ["Téléphone", a.telephone],
          ["E-mail", a.email],
          ["Adresse", a.adresse],
          ["Numéro CNSS", a.numero_cnss],
          ["Numéro CNAMGS", a.numero_cnamgs],
        ]}
      />
    </div>
  );
}

function Historique({ lignes }: { lignes: EvenementOut[] }) {
  if (lignes.length === 0) return <PanneauVide texte="Aucun changement enregistré." />;
  return (
    <div className="overflow-x-auto">
      <table className="table-base">
        <thead>
          <tr>
            <th>Date</th>
            <th>Évènement</th>
            <th>Détail</th>
            <th>Par</th>
          </tr>
        </thead>
        <tbody>
          {lignes.map((e) => (
            <tr key={e.id}>
              <td>{formatDateHeure(e.date)}</td>
              <td>{LIBELLES_EVENEMENT[e.type] ?? e.type}</td>
              <td className="!whitespace-normal">
                {e.avant ? `${e.avant} → ${e.apres ?? "aucun"}` : (e.apres ?? "—")}
              </td>
              <td>{e.auteur ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SortieForm({ agent, onFermer }: { agent: AgentRhOut; onFermer: () => void }) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const [date, setDate] = useState(() => aujourdhui());
  const [motif, setMotif] = useState("");
  const sortir = useMutation({
    mutationFn: () => personnelApi.sortir(agent.id, { date_sortie: date, motif: texteOuNull(motif) ?? "" }),
    onSuccess: async () => {
      toast.succes("Sortie enregistrée.");
      await actualiser();
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });
  return (
    <Modal
      ouvert
      titre={`Sortie des effectifs · ${agent.nom_complet}`}
      onFermer={onFermer}
      largeur="sm"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={sortir.isPending}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={!date || !motif.trim() || sortir.isPending} onClick={() => sortir.mutate()}>
            Enregistrer la sortie
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-sm text-slate-600">
          Le dossier est conservé. Il ne compte plus dans les effectifs et ses contrats n'alertent plus.
        </p>
        <Champ label="Date de sortie" requis>
          <input type="date" className="input" value={date} onChange={(e) => setDate(e.target.value)} />
        </Champ>
        <Champ label="Motif" requis>
          <input autoFocus className="input" value={motif} onChange={(e) => setMotif(e.target.value)} maxLength={200} placeholder="Retraite, fin de contrat, démission…" />
        </Champ>
      </div>
    </Modal>
  );
}

/** Dossier numérique d'un agent. */
export function AgentRhPage() {
  const id = Number(useParams().id);
  const { peut } = useAuth();
  const gestion = peut("rh.gestion");
  const toast = useToast();
  const navigate = useNavigate();
  const actualiser = useActualiserRh();
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  const onglet = (params.get("onglet") ?? "identite") as Onglet;
  const [dialogue, setDialogue] = useState<"modifier" | "sortie" | "corbeille" | "reintegrer" | "contrat" | "document" | null>(null);

  const agent = useQuery({ queryKey: ["rh", "agent", id], queryFn: () => personnelApi.detail(id) });
  const ouvrirFiche = useOuvrirFiche();
  const contrats = useQuery({
    queryKey: ["rh", "agent", id, "contrats"],
    queryFn: () => contratsApi.lister({ agent_id: id, tri: "-date_debut", page_size: 200 }),
  });
  const documents = useQuery({
    queryKey: ["rh", "agent", id, "documents"],
    queryFn: () => documentsApi.lister({ agent_id: id, page_size: 200 }),
  });
  const historique = useQuery({
    queryKey: ["rh", "agent", id, "historique"],
    queryFn: () => personnelApi.historique(id),
    enabled: onglet === "historique",
  });

  const supprimer = useMutation({
    mutationFn: () => personnelApi.corbeille(id),
    onSuccess: async () => {
      toast.succes("Dossier mis à la corbeille.");
      navigate("/rh/personnel", { replace: true });
      // Tout est périmé sauf la fiche elle-même : le serveur ne la sert plus
      await queryClient.invalidateQueries({
        queryKey: ["rh"],
        predicate: (r) => !(r.queryKey[1] === "agent" && r.queryKey[2] === id),
      });
    },
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: () => setDialogue(null),
  });
  const reintegrer = useMutation({
    mutationFn: () => personnelApi.reintegrer(id),
    onSuccess: async () => {
      toast.succes("Agent réintégré.");
      await actualiser();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: () => setDialogue(null),
  });

  if (agent.isLoading) return <Chargement />;
  if (agent.error || !agent.data) return <MessageErreur message={messageErreur(agent.error)} />;
  const a = agent.data;
  const fermer = () => setDialogue(null);

  const onglets: { code: Onglet; libelle: string }[] = [
    { code: "identite", libelle: "Identité" },
    { code: "contrats", libelle: `Contrats (${a.nb_contrats})` },
    { code: "documents", libelle: `Documents (${a.nb_documents})` },
    { code: "historique", libelle: "Historique" },
  ];

  return (
    <div>
      <Link to="/rh/personnel" className="mb-2 inline-flex items-center gap-1 text-sm text-brand-700 hover:underline">
        <ArrowLeft className="h-4 w-4" /> Personnel
      </Link>
      <div className="flex items-start gap-4">
        <button type="button" className="shrink-0 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ciel-400" title="Ouvrir la fiche" aria-label={`Ouvrir la fiche de ${a.nom_complet}`} onClick={() => ouvrirFiche(a.id)}>
          <PhotoAgent agentId={a.id} photo={a.photo} nom={a.nom_complet} className="h-20 w-16 rounded-lg text-lg" />
        </button>
        <div className="min-w-0 flex-1">
      <EnTetePage
        titre={a.nom_complet}
        sousTitre={[LIBELLES_STATUT_AGENT[a.statut], a.poste_nom, a.service_nom, a.matricule && `Mle ${a.matricule}`].filter(Boolean).join(" · ")}
        actions={
          gestion && (
            <>
              <button type="button" className="btn-secondary" onClick={() => setDialogue("modifier")}>
                <Pencil className="h-4 w-4" /> Modifier
              </button>
              {a.actif ? (
                <button type="button" className="btn-secondary" onClick={() => setDialogue("sortie")}>
                  <LogOut className="h-4 w-4" /> Sortie des effectifs
                </button>
              ) : (
                <button type="button" className="btn-secondary" onClick={() => setDialogue("reintegrer")}>
                  <Undo2 className="h-4 w-4" /> Réintégrer
                </button>
              )}
              <button type="button" className="btn-ghost text-red-600" onClick={() => setDialogue("corbeille")}>
                <Trash2 className="h-4 w-4" /> Corbeille
              </button>
            </>
          )
        }
      />
        </div>
      </div>

      {!a.actif && (
        <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-800">
          Sorti des effectifs le {formatDate(a.date_sortie)}
          {a.motif_sortie ? ` : ${a.motif_sortie}` : ""}.
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-1 border-b border-slate-200" role="tablist">
        {onglets.map((o) => (
          <button
            key={o.code}
            type="button"
            role="tab"
            aria-selected={onglet === o.code}
            onClick={() => setParams({ onglet: o.code }, { replace: true })}
            className={`rounded-t-md px-3 py-2 text-sm ${onglet === o.code ? "border-b-2 border-brand-600 font-medium text-brand-800" : "text-slate-500 hover:text-slate-800"}`}
          >
            {o.libelle}
          </button>
        ))}
      </div>

      {onglet === "identite" && <Identite a={a} />}

      {onglet === "contrats" && (
        <>
          {gestion && (
            <div className="mb-3 flex justify-end">
              <button type="button" className="btn-primary" onClick={() => setDialogue("contrat")}>
                <FilePlus2 className="h-4 w-4" /> Nouveau contrat
              </button>
            </div>
          )}
          <div className="card overflow-hidden">
            {!contrats.data ? <Chargement /> : contrats.data.items.length === 0 ? <PanneauVide texte="Aucun contrat enregistré." /> : <TableContrats contrats={contrats.data.items} gestion={gestion} />}
          </div>
        </>
      )}

      {onglet === "documents" && (
        <>
          {gestion && (
            <div className="mb-3 flex justify-end">
              <button type="button" className="btn-primary" onClick={() => setDialogue("document")}>
                <FilePlus2 className="h-4 w-4" /> Ajouter un document
              </button>
            </div>
          )}
          <div className="card overflow-hidden">
            {!documents.data ? <Chargement /> : documents.data.items.length === 0 ? <PanneauVide texte="Aucun document dans ce dossier." /> : <TableDocuments documents={documents.data.items} gestion={gestion} />}
          </div>
        </>
      )}

      {onglet === "historique" && (
        <div className="card overflow-hidden">{!historique.data ? <Chargement /> : <Historique lignes={historique.data} />}</div>
      )}

      {dialogue === "modifier" && <AgentForm cible={a} onFermer={fermer} />}
      {dialogue === "sortie" && <SortieForm agent={a} onFermer={fermer} />}
      {dialogue === "contrat" && <ContratForm agentId={a.id} agentNom={a.nom_complet} onFermer={fermer} />}
      {dialogue === "document" && <DocumentForm agentId={a.id} onFermer={fermer} />}
      <ConfirmDialog
        ouvert={dialogue === "corbeille"}
        titre="Mettre ce dossier à la corbeille ?"
        danger
        libelleConfirmer="Mettre à la corbeille"
        enCours={supprimer.isPending}
        message={`Le dossier de ${a.nom_complet}, ses contrats et ses documents sont masqués. L'administrateur RH peut les restaurer. Pour un départ réel, préférez « Sortie des effectifs ».`}
        onAnnuler={fermer}
        onConfirmer={() => supprimer.mutate()}
      />
      <ConfirmDialog
        ouvert={dialogue === "reintegrer"}
        titre="Réintégrer cet agent ?"
        libelleConfirmer="Réintégrer"
        enCours={reintegrer.isPending}
        message={`${a.nom_complet} comptera de nouveau dans les effectifs.`}
        onAnnuler={fermer}
        onConfirmer={() => reintegrer.mutate()}
      />
    </div>
  );
}
