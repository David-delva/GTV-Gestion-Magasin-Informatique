import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Pencil, RefreshCw, Trash2 } from "lucide-react";
import { contratsApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { texteOuNull } from "@/components/informatique/communs";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { EnTeteTriable } from "@/components/TableauAvance";
import { useToast } from "@/components/Toast";
import { formatDate } from "@/lib/format";
import type { Tri } from "@/lib/tri";
import type { ContratIn, ContratOut } from "@/types";
import { BadgeContrat, LIBELLES_TYPE_CONTRAT, options, useActualiserRh, type TypeContrat } from "./communs";
import { LienAgent } from "./LienAgent";

function lendemain(date: string): string {
  const d = new Date(`${date}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + 1);
  return d.toISOString().slice(0, 10);
}

interface FormProps {
  agentId: number;
  agentNom: string;
  cible?: ContratOut;
  /** Le contrat saisi prend la suite de `cible` */
  renouvellement?: boolean;
  onFermer: () => void;
}

export function ContratForm({ agentId, agentNom, cible, renouvellement = false, onFermer }: FormProps) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const modification = cible !== undefined && !renouvellement;
  const [s, setS] = useState(() => ({
    type: (cible?.type ?? "") as TypeContrat | "",
    date_debut: modification ? cible.date_debut : cible?.date_fin ? lendemain(cible.date_fin) : "",
    date_fin: modification ? (cible.date_fin ?? "") : "",
    reference: modification ? (cible.reference ?? "") : "",
    note: modification ? (cible.note ?? "") : "",
  }));
  const maj = (cle: keyof typeof s, v: string) => setS((x) => ({ ...x, [cle]: v }));
  const periodeValide = !s.date_fin || !s.date_debut || s.date_fin >= s.date_debut;

  const enregistrer = useMutation({
    mutationFn: () => {
      const payload: ContratIn = {
        type: s.type as TypeContrat,
        date_debut: s.date_debut,
        date_fin: s.date_fin || null,
        reference: texteOuNull(s.reference),
        note: texteOuNull(s.note),
      };
      if (!cible) return contratsApi.creer(agentId, payload);
      return renouvellement ? contratsApi.renouveler(cible.id, payload) : contratsApi.modifier(cible.id, payload);
    },
    onSuccess: async () => {
      toast.succes(renouvellement ? "Contrat renouvelé." : "Contrat enregistré.");
      await actualiser();
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const titre = renouvellement ? "Renouveler le contrat" : cible ? "Modifier le contrat" : "Nouveau contrat";

  return (
    <Modal
      ouvert
      titre={`${titre} · ${agentNom}`}
      onFermer={onFermer}
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button
            type="button"
            className="btn-primary"
            disabled={!s.type || !s.date_debut || !periodeValide || enregistrer.isPending}
            onClick={() => enregistrer.mutate()}
          >
            Enregistrer
          </button>
        </>
      }
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Champ label="Type" requis>
          <select autoFocus className="input" value={s.type} onChange={(e) => maj("type", e.target.value)}>
            <option value="">Choisir…</option>
            {options(LIBELLES_TYPE_CONTRAT)}
          </select>
        </Champ>
        <Champ label="Référence">
          <input className="input" value={s.reference} onChange={(e) => maj("reference", e.target.value)} maxLength={80} />
        </Champ>
        <Champ label="Début" requis>
          <input type="date" className="input" value={s.date_debut} onChange={(e) => maj("date_debut", e.target.value)} />
        </Champ>
        <Champ label="Fin" aide="Vide : durée indéterminée." erreur={periodeValide ? undefined : "La fin doit suivre le début."}>
          <input type="date" className="input" min={s.date_debut || undefined} value={s.date_fin} onChange={(e) => maj("date_fin", e.target.value)} />
        </Champ>
        <Champ label="Note" className="md:col-span-2">
          <textarea className="input" rows={2} value={s.note} onChange={(e) => maj("note", e.target.value)} maxLength={1000} />
        </Champ>
      </div>
    </Modal>
  );
}

interface TableProps {
  contrats: ContratOut[];
  gestion: boolean;
  /** Colonne « Agent » (vue d'ensemble) ; absente sur la fiche */
  avecAgent?: boolean;
  tri?: Tri;
}

export function TableContrats({ contrats, gestion, avecAgent = false, tri }: TableProps) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const [formulaire, setFormulaire] = useState<{ cible: ContratOut; renouvellement: boolean } | null>(null);
  const [aSupprimer, setASupprimer] = useState<ContratOut | null>(null);

  const supprimer = useMutation({
    mutationFn: (c: ContratOut) => contratsApi.corbeille(c.id),
    onSuccess: () => toast.succes("Contrat mis à la corbeille."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: async () => {
      setASupprimer(null);
      await actualiser();
    },
  });

  const entete = (champ: string, libelle: string) =>
    tri ? (
      <EnTeteTriable champ={champ} tri={tri}>
        {libelle}
      </EnTeteTriable>
    ) : (
      <th>{libelle}</th>
    );

  return (
    <>
      <div className="overflow-x-auto">
        <table className="table-base">
          <thead>
            <tr>
              {avecAgent && entete("agent", "Agent")}
              {avecAgent && entete("service", "Service")}
              {entete("type", "Contrat")}
              {entete("date_debut", "Début")}
              {entete("date_fin", "Fin")}
              <th>Situation</th>
              {gestion && <th />}
            </tr>
          </thead>
          <tbody>
            {contrats.map((c) => (
              <tr key={c.id} className={c.etat === "renouvele" ? "opacity-60" : undefined}>
                {avecAgent && (
                  <td>
                    <LienAgent id={c.agent_id} className="font-medium text-brand-700 hover:underline">
                      {c.agent_nom}
                    </LienAgent>
                    {c.matricule && <div className="text-xs text-slate-500">Mle {c.matricule}</div>}
                  </td>
                )}
                {avecAgent && <td className="max-w-[12rem] truncate">{c.service_nom ?? "—"}</td>}
                <td className="max-w-[14rem]">
                  <div>{LIBELLES_TYPE_CONTRAT[c.type]}</div>
                  {(c.reference || c.note) && (
                    <div className="truncate text-xs text-slate-500" title={c.note ?? undefined}>
                      {c.reference ?? c.note}
                    </div>
                  )}
                </td>
                <td>{formatDate(c.date_debut)}</td>
                <td>{c.date_fin ? formatDate(c.date_fin) : "Indéterminée"}</td>
                <td>
                  <BadgeContrat etat={c.etat} jours={c.jours_restants} />
                </td>
                {gestion && (
                  <td className="text-right">
                    <div className="inline-flex gap-1">
                      {c.etat !== "renouvele" && c.date_fin && (
                        <button type="button" className="btn-ghost btn-sm" title="Renouveler" aria-label={`Renouveler le contrat de ${c.agent_nom}`} onClick={() => setFormulaire({ cible: c, renouvellement: true })}>
                          <RefreshCw className="h-4 w-4" />
                        </button>
                      )}
                      <button type="button" className="btn-ghost btn-sm" title="Modifier" aria-label={`Modifier le contrat de ${c.agent_nom}`} onClick={() => setFormulaire({ cible: c, renouvellement: false })}>
                        <Pencil className="h-4 w-4" />
                      </button>
                      <button type="button" className="btn-ghost btn-sm text-red-600" title="Mettre à la corbeille" aria-label={`Supprimer le contrat de ${c.agent_nom}`} onClick={() => setASupprimer(c)}>
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {formulaire && (
        <ContratForm
          agentId={formulaire.cible.agent_id}
          agentNom={formulaire.cible.agent_nom}
          cible={formulaire.cible}
          renouvellement={formulaire.renouvellement}
          onFermer={() => setFormulaire(null)}
        />
      )}
      <ConfirmDialog
        ouvert={aSupprimer !== null}
        titre="Mettre ce contrat à la corbeille ?"
        danger
        libelleConfirmer="Mettre à la corbeille"
        enCours={supprimer.isPending}
        message="L'administrateur RH pourra le restaurer."
        onAnnuler={() => setASupprimer(null)}
        onConfirmer={() => aSupprimer && supprimer.mutate(aSupprimer)}
      />
    </>
  );
}
