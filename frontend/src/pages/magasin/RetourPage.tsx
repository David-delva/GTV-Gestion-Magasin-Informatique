import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileText, LogIn, Wrench, XOctagon } from "lucide-react";
import type { ReactNode } from "react";
import { mouvementsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { BadgeMouvement } from "@/components/Badges";
import { ImpressionBon } from "@/components/BonMouvement";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { ConfirmDialog } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { formatDateHeure, libelleEtatRetour, libelleEtatSortie } from "@/lib/format";
import type { EtatRetour } from "@/types";

const CHOIX: { valeur: EtatRetour; libelle: string; aide: string; icone: ReactNode; style: string }[] = [
  {
    valeur: "bon",
    libelle: "Bon état",
    aide: "Le matériel redevient disponible.",
    icone: <CheckCircle2 className="h-6 w-6 text-emerald-600" />,
    style: "border-emerald-500 bg-emerald-50",
  },
  {
    valeur: "endommage",
    libelle: "Endommagé",
    aide: "Le matériel part en réparation.",
    icone: <Wrench className="h-6 w-6 text-orange-500" />,
    style: "border-orange-500 bg-orange-50",
  },
  {
    valeur: "panne",
    libelle: "En panne",
    aide: "Le matériel part en réparation.",
    icone: <XOctagon className="h-6 w-6 text-red-600" />,
    style: "border-red-500 bg-red-50",
  },
];

function Ligne({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-1.5 text-sm">
      <span className="text-slate-500">{label}</span>
      <span className="text-right font-medium text-slate-800">{children}</span>
    </div>
  );
}

export function RetourPage() {
  const { id } = useParams();
  const mouvementId = Number(id);
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [etat, setEtat] = useState<EtatRetour>("bon");
  const [remarque, setRemarque] = useState("");
  const [confirmer, setConfirmer] = useState(false);
  const [bonOuvert, setBonOuvert] = useState(false);

  const { data: mv, isLoading, error } = useQuery({
    queryKey: ["mouvement", mouvementId],
    queryFn: () => mouvementsApi.detail(mouvementId),
    enabled: Number.isInteger(mouvementId),
  });

  const retour = useMutation({
    mutationFn: () => mouvementsApi.retour(mouvementId, { etat_retour: etat, remarque: remarque.trim() || null }),
    onSuccess: async (res) => {
      await Promise.all(
        [["materiels"], ["materiel", res.materiel_id], ["mouvements"], ["mouvement", mouvementId], ["dashboard"], ["retards"]].map(
          (k) => queryClient.invalidateQueries({ queryKey: k }),
        ),
      );
      toast.succes(`Retour de « ${res.materiel_reference} » enregistré (${libelleEtatRetour(res.etat_retour)}).`, {
        libelle: "Imprimer le bon de retour",
        onClick: () => {
          window.location.hash = `#/materiels/${res.materiel_id}?bon=${res.id}`;
        },
      });
      navigate(`/magasin/materiels/${res.materiel_id}`, { replace: true });
    },
    onError: (e) => {
      toast.erreur(messageErreur(e));
      setConfirmer(false);
    },
  });

  if (isLoading) return <Chargement />;
  if (error) return <MessageErreur message={messageErreur(error)} />;
  if (!mv) return null;

  return (
    <div className="mx-auto max-w-3xl">
      <EnTetePage titre="Enregistrer un retour" sousTitre={`Prêt n° ${mv.id}`} />

      <div className="card mb-5 p-5">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold text-brand-900">Résumé du prêt</h2>
          <div className="flex items-center gap-2">
            <button type="button" className="btn-secondary btn-sm" onClick={() => setBonOuvert(true)}>
              <FileText className="h-3.5 w-3.5" /> Bon
            </button>
            <BadgeMouvement mouvement={mv} />
          </div>
        </div>
        <Ligne label="Matériel">
          <Link to={`/magasin/materiels/${mv.materiel_id}`} className="text-brand-700 hover:underline">
            {mv.materiel_reference}
          </Link>{" "}
          · {mv.materiel_designation}
        </Ligne>
        <Ligne label="Emprunteur">
          {mv.emprunteur_nom}
          {mv.emprunteur_service ? ` (${mv.emprunteur_service})` : ""}
        </Ligne>
        {mv.emprunteur_telephone && <Ligne label="Téléphone">{mv.emprunteur_telephone}</Ligne>}
        <Ligne label="Sorti le">{formatDateHeure(mv.date_mouvement)}</Ligne>
        <Ligne label="Retour prévu">
          <span className={mv.en_retard ? "text-red-600" : undefined}>{formatDateHeure(mv.date_retour_prevue)}</span>
        </Ligne>
        <Ligne label="Motif">{mv.motif ?? "—"}</Ligne>
        <Ligne label="État à la sortie">{libelleEtatSortie(mv.etat_sortie)}</Ligne>
        <Ligne label="Validé par">{mv.valide_par ?? "—"}</Ligne>
      </div>

      {!mv.en_cours ? (
        <MessageErreur
          message={`Ce prêt est déjà clôturé (retour le ${formatDateHeure(mv.date_retour_effective)}, ${libelleEtatRetour(mv.etat_retour)}).`}
        />
      ) : (
        <div className="card space-y-5 p-6">
          <div>
            <span className="label">État au retour *</span>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {CHOIX.map((c) => (
                <button
                  key={c.valeur}
                  type="button"
                  onClick={() => setEtat(c.valeur)}
                  className={`flex flex-col items-start gap-1 rounded-xl border-2 p-4 text-left transition ${
                    etat === c.valeur ? c.style : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  {c.icone}
                  <span className="font-semibold text-slate-800">{c.libelle}</span>
                  <span className="text-xs text-slate-500">{c.aide}</span>
                </button>
              ))}
            </div>
          </div>
          <Champ label="Remarque" aide={etat !== "bon" ? "Décrivez le problème constaté." : undefined}>
            <textarea rows={3} className="input" value={remarque} onChange={(e) => setRemarque(e.target.value)} />
          </Champ>
          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button type="button" className="btn-secondary" onClick={() => navigate(-1)}>
              Annuler
            </button>
            <button type="button" className="btn-success" onClick={() => setConfirmer(true)}>
              <LogIn className="h-4 w-4" /> Valider le retour
            </button>
          </div>
        </div>
      )}

      <ConfirmDialog
        ouvert={confirmer}
        titre="Confirmer le retour ?"
        libelleConfirmer="Confirmer le retour"
        enCours={retour.isPending}
        danger={etat !== "bon"}
        message={
          <>
            Retour de <strong>{mv.materiel_reference}</strong> rendu par <strong>{mv.emprunteur_nom}</strong>,
            état : <strong>{libelleEtatRetour(etat)}</strong>.
            {etat !== "bon" && " Le matériel passera « en réparation »."}
          </>
        }
        onAnnuler={() => setConfirmer(false)}
        onConfirmer={() => retour.mutate()}
      />
      <ImpressionBon mouvement={bonOuvert ? mv : null} onFermer={() => setBonOuvert(false)} />
    </div>
  );
}
