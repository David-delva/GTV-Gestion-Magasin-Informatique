import { useEffect, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Ban, CheckCircle2, Save } from "lucide-react";
import { interventionsApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgePriorite, BadgeStatutIntervention } from "@/components/Badges";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { PiecesJointes } from "@/components/informatique/PiecesJointes";
import { texteOuNull } from "@/components/informatique/communs";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { dureeLisible, formatDateHeure, formatFCFA, LIBELLES_PRIORITE, LIBELLES_TYPE_INTERVENTION } from "@/lib/format";
import type { Intervention, InterventionUpdate, PrioriteIntervention } from "@/types";

type StatutModifiable = "ouverte" | "en_cours" | "en_attente_pieces";
const STATUTS_MODIFIABLES: { code: StatutModifiable; libelle: string }[] = [
  { code: "ouverte", libelle: "Ouverte" },
  { code: "en_cours", libelle: "En cours" },
  { code: "en_attente_pieces", libelle: "En attente de pièces" },
];

interface Suivi {
  statut: StatutModifiable;
  priorite: PrioriteIntervention;
  diagnostic: string;
  actions: string;
  pieces: string;
  technicien_nom: string;
  prestataire: string;
  cout: string;
}

function versSuivi(i: Intervention): Suivi {
  return {
    statut: (STATUTS_MODIFIABLES.some((s) => s.code === i.statut) ? i.statut : "ouverte") as StatutModifiable,
    priorite: i.priorite,
    diagnostic: i.diagnostic ?? "",
    actions: i.actions ?? "",
    pieces: i.pieces ?? "",
    technicien_nom: i.technicien_nom ?? "",
    prestataire: i.prestataire ?? "",
    cout: i.cout != null ? String(i.cout) : "",
  };
}

function Ligne({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-1 gap-x-2 gap-y-0.5 py-1.5 text-sm sm:grid-cols-[150px_1fr]">
      <dt className="text-slate-500">{label}</dt>
      <dd className="whitespace-pre-line text-slate-800">{children ?? "—"}</dd>
    </div>
  );
}

const coutValide = (v: string) => /^\d*$/.test(v.trim());

export function InterventionDetailPage() {
  const { id } = useParams();
  const interventionId = Number(id);
  const { peut } = useAuth();
  const maintenance = peut("informatique.maintenance");
  const toast = useToast();
  const queryClient = useQueryClient();
  const [suivi, setSuivi] = useState<Suivi | null>(null);
  const [cloture, setCloture] = useState(false);
  const [resultat, setResultat] = useState<"repare" | "irreparable">("repare");
  const [annulation, setAnnulation] = useState(false);
  const [motif, setMotif] = useState("");

  const cle = ["info-intervention", interventionId];
  const { data: i, isLoading, error } = useQuery({
    queryKey: cle,
    queryFn: () => interventionsApi.detail(interventionId),
    enabled: Number.isFinite(interventionId),
  });

  useEffect(() => {
    if (i) setSuivi(versSuivi(i));
  }, [i]);

  const apres = async (message: string) => {
    toast.succes(message);
    await queryClient.invalidateQueries({ queryKey: cle });
    await queryClient.invalidateQueries({ queryKey: ["info-interventions"] });
    await queryClient.invalidateQueries({ queryKey: ["info-equipement"] });
    await queryClient.invalidateQueries({ queryKey: ["info-equipements"] });
  };

  const champsSuivi = (s: Suivi) => ({
    diagnostic: texteOuNull(s.diagnostic),
    actions: texteOuNull(s.actions),
    pieces: texteOuNull(s.pieces),
    cout: s.cout.trim() ? Number(s.cout) : null,
  });

  const enregistrer = useMutation({
    mutationFn: (s: Suivi) => {
      const payload: InterventionUpdate = {
        ...champsSuivi(s),
        statut: s.statut,
        priorite: s.priorite,
        technicien_nom: texteOuNull(s.technicien_nom),
        prestataire: texteOuNull(s.prestataire),
      };
      return interventionsApi.modifier(interventionId, payload);
    },
    onSuccess: () => apres("Suivi enregistré."),
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const cloturer = useMutation({
    mutationFn: (s: Suivi) => interventionsApi.cloturer(interventionId, { resultat, ...champsSuivi(s) }),
    onSuccess: async () => {
      setCloture(false);
      await apres("Intervention clôturée.");
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const annuler = useMutation({
    mutationFn: () => interventionsApi.annuler(interventionId, motif.trim()),
    onSuccess: async () => {
      setAnnulation(false);
      setMotif("");
      await apres("Intervention annulée.");
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  if (isLoading) return <Chargement />;
  if (error || !i) return <MessageErreur message={messageErreur(error, "Intervention introuvable.")} />;

  const ouverte = i.statut !== "terminee" && i.statut !== "annulee";
  const editable = ouverte && maintenance && suivi !== null;
  const maj = (partiel: Partial<Suivi>) => setSuivi((s) => (s ? { ...s, ...partiel } : s));

  return (
    <div className="space-y-4">
      <Link to="/informatique/interventions" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-700">
        <ArrowLeft className="h-4 w-4" /> Interventions
      </Link>
      <EnTetePage
        titre={`Intervention ${i.numero}`}
        sousTitre={`${LIBELLES_TYPE_INTERVENTION[i.type]} · demandée le ${formatDateHeure(i.date_demande)}`}
        actions={
          editable && (
            <>
              <button type="button" className="btn-ghost text-red-600" onClick={() => setAnnulation(true)}>
                <Ban className="h-4 w-4" /> Annuler l'intervention
              </button>
              <button type="button" className="btn-primary" onClick={() => setCloture(true)}>
                <CheckCircle2 className="h-4 w-4" /> Clôturer
              </button>
            </>
          )
        }
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card p-5">
          <dl className="divide-y divide-slate-100">
            <Ligne label="Équipement">
              <Link to={`/informatique/equipements/${i.equipement_id}`} className="font-mono text-brand-700 hover:underline">
                {i.equipement_identifiant}
              </Link>{" "}
              {i.equipement_designation}
            </Ligne>
            <Ligne label="Statut">
              <BadgeStatutIntervention statut={i.statut} />
            </Ligne>
            <Ligne label="Priorité">
              <BadgePriorite priorite={i.priorite} />
            </Ligne>
            <Ligne label="Demandeur">{i.demandeur}</Ligne>
            <Ligne label="Description">{i.description}</Ligne>
            <Ligne label="Immobilisé">{i.immobilise ? "Oui" : "Non"}</Ligne>
            <Ligne label="Début / fin">
              {i.date_debut ? formatDateHeure(i.date_debut) : "—"} → {i.date_fin ? formatDateHeure(i.date_fin) : "—"}
            </Ligne>
            <Ligne label="Durée">{i.duree_heures != null ? dureeLisible(i.duree_heures) : null}</Ligne>
            {!ouverte && (
              <>
                <Ligne label="Résultat">{i.resultat === "repare" ? "Réparé" : i.resultat === "irreparable" ? "Irréparable (réformé)" : i.resultat}</Ligne>
                <Ligne label="Diagnostic">{i.diagnostic}</Ligne>
                <Ligne label="Actions">{i.actions}</Ligne>
                <Ligne label="Pièces">{i.pieces}</Ligne>
                <Ligne label="Technicien">{[i.technicien_nom, i.prestataire].filter(Boolean).join(" · ") || null}</Ligne>
                <Ligne label="Coût">{i.cout != null ? formatFCFA(i.cout) : null}</Ligne>
              </>
            )}
            <Ligne label="Enregistrée par">{i.cree_par}</Ligne>
          </dl>
        </div>

        {ouverte && suivi && (
          <div className="card p-5">
            <h2 className="mb-3 font-semibold text-slate-800">Suivi</h2>
            <fieldset disabled={!editable} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <Champ label="Statut">
                  <select className="input" value={suivi.statut} onChange={(e) => maj({ statut: e.target.value as StatutModifiable })}>
                    {STATUTS_MODIFIABLES.map((s) => (
                      <option key={s.code} value={s.code}>
                        {s.libelle}
                      </option>
                    ))}
                  </select>
                </Champ>
                <Champ label="Priorité">
                  <select className="input" value={suivi.priorite} onChange={(e) => maj({ priorite: e.target.value as PrioriteIntervention })}>
                    {(Object.keys(LIBELLES_PRIORITE) as PrioriteIntervention[]).map((p) => (
                      <option key={p} value={p}>
                        {LIBELLES_PRIORITE[p]}
                      </option>
                    ))}
                  </select>
                </Champ>
              </div>
              <Champ label="Diagnostic">
                <textarea rows={2} className="input" value={suivi.diagnostic} onChange={(e) => maj({ diagnostic: e.target.value })} maxLength={4000} />
              </Champ>
              <Champ label="Actions réalisées">
                <textarea rows={2} className="input" value={suivi.actions} onChange={(e) => maj({ actions: e.target.value })} maxLength={4000} />
              </Champ>
              <Champ label="Pièces remplacées">
                <textarea rows={2} className="input" value={suivi.pieces} onChange={(e) => maj({ pieces: e.target.value })} maxLength={4000} />
              </Champ>
              <div className="grid grid-cols-3 gap-3">
                <Champ label="Technicien">
                  <input className="input" value={suivi.technicien_nom} onChange={(e) => maj({ technicien_nom: e.target.value })} maxLength={150} />
                </Champ>
                <Champ label="Prestataire">
                  <input className="input" value={suivi.prestataire} onChange={(e) => maj({ prestataire: e.target.value })} maxLength={150} />
                </Champ>
                <Champ label="Coût (FCFA)" erreur={coutValide(suivi.cout) ? undefined : "Nombre entier."}>
                  <input inputMode="numeric" className="input" value={suivi.cout} onChange={(e) => maj({ cout: e.target.value })} />
                </Champ>
              </div>
              {editable && (
                <div className="flex justify-end">
                  <button
                    type="button"
                    className="btn-secondary"
                    disabled={enregistrer.isPending || !coutValide(suivi.cout)}
                    onClick={() => enregistrer.mutate(suivi)}
                  >
                    <Save className="h-4 w-4" /> Enregistrer le suivi
                  </button>
                </div>
              )}
            </fieldset>
          </div>
        )}
      </div>

      <div className="card p-5">
        <h2 className="mb-3 font-semibold text-slate-800">Pièces jointes</h2>
        <PiecesJointes entite="intervention" id={interventionId} modifiable={maintenance} />
      </div>

      <Modal
        ouvert={cloture}
        titre="Clôturer l'intervention"
        onFermer={() => setCloture(false)}
        largeur="sm"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCloture(false)} disabled={cloturer.isPending}>
              Annuler
            </button>
            <button
              type="button"
              className="btn-primary"
              disabled={cloturer.isPending || !suivi || !coutValide(suivi.cout)}
              onClick={() => suivi && cloturer.mutate(suivi)}
            >
              Clôturer
            </button>
          </>
        }
      >
        <div className="space-y-3 text-sm">
          <Champ label="Résultat">
            <select className="input" value={resultat} onChange={(e) => setResultat(e.target.value as "repare" | "irreparable")}>
              <option value="repare">Réparé : l'équipement reprend son état d'avant</option>
              <option value="irreparable">Irréparable : l'équipement est réformé (sort du parc)</option>
            </select>
          </Champ>
          <p className="text-slate-600">Le diagnostic, les actions, les pièces et le coût saisis dans le suivi sont enregistrés avec la clôture.</p>
        </div>
      </Modal>

      <Modal
        ouvert={annulation}
        titre="Annuler l'intervention"
        onFermer={() => setAnnulation(false)}
        largeur="sm"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={() => setAnnulation(false)} disabled={annuler.isPending}>
              Retour
            </button>
            <button type="button" className="btn-danger" disabled={motif.trim().length < 3 || annuler.isPending} onClick={() => annuler.mutate()}>
              Annuler l'intervention
            </button>
          </>
        }
      >
        <Champ label="Motif" requis aide="3 caractères minimum.">
          <textarea autoFocus rows={3} className="input" value={motif} onChange={(e) => setMotif(e.target.value)} maxLength={1000} />
        </Champ>
      </Modal>
    </div>
  );
}
