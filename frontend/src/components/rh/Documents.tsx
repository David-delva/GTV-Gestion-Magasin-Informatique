import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Download, Loader2, Pencil, Trash2 } from "lucide-react";
import { documentsApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { texteOuNull, useTelechargement } from "@/components/informatique/communs";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { SelectRecherche, type OptionRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import { formatDate, formatTaille } from "@/lib/format";
import type { DocumentOut } from "@/types";
import { LienAgent } from "./LienAgent";
import { BadgeDocument, LIBELLES_CATEGORIE, options, useActualiserRh, type CategorieDocument } from "./communs";

export const ACCEPTE = ".pdf,.jpg,.jpeg,.png,.webp,.txt,.doc,.docx,.xlsx";
export const TAILLE_MAX = 10 * 1024 * 1024;

interface FormProps {
  /** Dossier visé ; absent : l'agent se choisit dans la liste `agents` */
  agentId?: number;
  agents?: OptionRecherche[];
  cible?: DocumentOut;
  onFermer: () => void;
}

export function DocumentForm({ agentId, agents, cible, onFermer }: FormProps) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const [agent, setAgent] = useState<number | null>(agentId ?? cible?.agent_id ?? null);
  const [fichier, setFichier] = useState<File | null>(null);
  const [categorie, setCategorie] = useState<CategorieDocument | "">(cible?.categorie ?? "");
  const [titre, setTitre] = useState(cible?.titre ?? "");
  const [expiration, setExpiration] = useState(cible?.date_expiration ?? "");
  const tropGros = fichier !== null && fichier.size > TAILLE_MAX;

  const enregistrer = useMutation({
    mutationFn: () => {
      const champs = {
        categorie: categorie as CategorieDocument,
        titre: texteOuNull(titre),
        date_expiration: expiration || null,
      };
      if (cible) return documentsApi.modifier(cible.id, champs);
      return documentsApi.ajouter(agent as number, { ...champs, fichier: fichier as File });
    },
    onSuccess: async () => {
      toast.succes(cible ? "Document modifié." : "Document ajouté au dossier.");
      await actualiser();
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const incomplet = !categorie || (!cible && (!fichier || tropGros || agent === null)) || (cible && !titre.trim());

  return (
    <Modal
      ouvert
      titre={cible ? "Modifier le document" : "Ajouter un document"}
      onFermer={onFermer}
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={Boolean(incomplet) || enregistrer.isPending} onClick={() => enregistrer.mutate()}>
            {enregistrer.isPending ? "Envoi…" : "Enregistrer"}
          </button>
        </>
      }
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {agents && !cible && (
          <Champ label="Agent" requis className="md:col-span-2">
            <SelectRecherche options={agents} valeur={agent} onChange={setAgent} placeholder="Nom ou matricule…" />
          </Champ>
        )}
        {!cible && (
          <Champ
            label="Fichier"
            requis
            className="md:col-span-2"
            aide="PDF, image, Word, Excel ou texte. 10 Mo au plus."
            erreur={tropGros ? "Ce fichier dépasse 10 Mo." : undefined}
          >
            <input type="file" accept={ACCEPTE} className="input py-1.5" onChange={(e) => setFichier(e.target.files?.[0] ?? null)} />
          </Champ>
        )}
        <Champ label="Catégorie" requis>
          <select className="input" value={categorie} onChange={(e) => setCategorie(e.target.value as CategorieDocument | "")}>
            <option value="">Choisir…</option>
            {options(LIBELLES_CATEGORIE)}
          </select>
        </Champ>
        <Champ label="Date d'expiration" aide="Vide : n'expire pas.">
          <input type="date" className="input" value={expiration} onChange={(e) => setExpiration(e.target.value)} />
        </Champ>
        <Champ label="Titre" requis={cible !== undefined} className="md:col-span-2" aide={cible ? undefined : "Vide : nom du fichier."}>
          <input className="input" value={titre} onChange={(e) => setTitre(e.target.value)} maxLength={150} />
        </Champ>
      </div>
    </Modal>
  );
}

interface TableProps {
  documents: DocumentOut[];
  gestion: boolean;
  avecAgent?: boolean;
}

export function TableDocuments({ documents, gestion, avecAgent = false }: TableProps) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const { enCours, lancer } = useTelechargement();
  const [aModifier, setAModifier] = useState<DocumentOut | null>(null);
  const [aSupprimer, setASupprimer] = useState<DocumentOut | null>(null);

  const supprimer = useMutation({
    mutationFn: (d: DocumentOut) => documentsApi.corbeille(d.id),
    onSuccess: () => toast.succes("Document mis à la corbeille."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: async () => {
      setASupprimer(null);
      await actualiser();
    },
  });

  return (
    <>
      <div className="overflow-x-auto">
        <table className="table-base">
          <thead>
            <tr>
              <th>Document</th>
              {avecAgent && <th>Agent</th>}
              <th>Catégorie</th>
              <th>Ajouté le</th>
              <th>Expiration</th>
              <th>Validité</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {documents.map((d) => {
              const url = `/rh/documents/${d.id}/fichier`;
              return (
                <tr key={d.id}>
                  <td className="max-w-[18rem]">
                    <div className="truncate" title={d.titre}>{d.titre}</div>
                    <div className="truncate text-xs text-slate-500" title={d.nom_original}>
                      {d.nom_original} · {formatTaille(d.taille)}
                    </div>
                  </td>
                  {avecAgent && (
                    <td>
                      <LienAgent id={d.agent_id} className="font-medium text-brand-700 hover:underline">
                        {d.agent_nom}
                      </LienAgent>
                    </td>
                  )}
                  <td>{LIBELLES_CATEGORIE[d.categorie]}</td>
                  <td>{formatDate(d.ajoute_le)}</td>
                  <td>{formatDate(d.date_expiration)}</td>
                  <td>
                    <BadgeDocument etat={d.etat} jours={d.jours_restants} />
                  </td>
                  <td className="text-right">
                    <div className="inline-flex gap-1">
                      <button type="button" className="btn-ghost btn-sm" title="Télécharger" aria-label={`Télécharger ${d.titre}`} disabled={enCours !== null} onClick={() => lancer(url, {}, d.nom_original)}>
                        {enCours === url ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                      </button>
                      {gestion && (
                        <>
                          <button type="button" className="btn-ghost btn-sm" title="Modifier" aria-label={`Modifier ${d.titre}`} onClick={() => setAModifier(d)}>
                            <Pencil className="h-4 w-4" />
                          </button>
                          <button type="button" className="btn-ghost btn-sm text-red-600" title="Mettre à la corbeille" aria-label={`Supprimer ${d.titre}`} onClick={() => setASupprimer(d)}>
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {aModifier && <DocumentForm cible={aModifier} onFermer={() => setAModifier(null)} />}
      <ConfirmDialog
        ouvert={aSupprimer !== null}
        titre="Mettre ce document à la corbeille ?"
        danger
        libelleConfirmer="Mettre à la corbeille"
        enCours={supprimer.isPending}
        message={aSupprimer ? `« ${aSupprimer.titre} » pourra être restauré par l'administrateur RH.` : ""}
        onAnnuler={() => setASupprimer(null)}
        onConfirmer={() => aSupprimer && supprimer.mutate(aSupprimer)}
      />
    </>
  );
}
