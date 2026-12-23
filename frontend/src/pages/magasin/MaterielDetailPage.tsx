import { useEffect, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Barcode, FileText, History, LogIn, LogOut, Pencil, Printer, Trash2 } from "lucide-react";
import { materielsApi, mouvementsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtat, BadgeMouvement } from "@/components/Badges";
import { ImpressionBon } from "@/components/BonMouvement";
import { Chargement, EtatVide, MessageErreur } from "@/components/Feedback";
import { CodeBarre } from "@/components/CodeBarre";
import { GalerieImages } from "@/components/GalerieImages";
import { ImpressionEtiquettes } from "@/components/ImpressionEtiquettes";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { MaterielForm } from "@/components/MaterielForm";
import { TableMouvements } from "@/components/TableMouvements";
import { ReservationsMateriel } from "@/components/reservations/ReservationsMateriel";
import { useToast } from "@/components/Toast";
import { formatDate, formatDateHeure, formatFCFA, libelleEtatSortie } from "@/lib/format";
import type { Mouvement } from "@/types";

function Info({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-800">{children}</dd>
    </div>
  );
}

export function MaterielDetailPage() {
  const { id } = useParams();
  const materielId = Number(id);
  const { peut } = useAuth();
  const peutGerer = peut("magasin.gestion");
  const peutMouvements = peut("magasin.mouvements");
  const estAdmin = peut("magasin.administration");
  const peutExporter = peut("magasin.exports");
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [edition, setEdition] = useState(false);
  const [confirmSuppr, setConfirmSuppr] = useState(false);
  const [params, setParams] = useSearchParams();
  const [etiquette, setEtiquette] = useState(false);
  const [bon, setBon] = useState<Mouvement | null>(null);

  const { data: m, isLoading, error } = useQuery({
    queryKey: ["materiel", materielId],
    queryFn: () => materielsApi.detail(materielId),
    enabled: Number.isInteger(materielId),
  });

  const invalider = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["materiel", materielId] }),
      queryClient.invalidateQueries({ queryKey: ["materiels"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);
  };

  const suppression = useMutation({
    mutationFn: () => materielsApi.supprimer(materielId),
    onSuccess: async () => {
      toast.succes("Matériel supprimé.");
      await queryClient.invalidateQueries({ queryKey: ["materiels"] });
      queryClient.removeQueries({ queryKey: ["materiel", materielId] });
      navigate("/magasin/materiels", { replace: true });
    },
    onError: (e) => {
      toast.erreur(messageErreur(e));
      setConfirmSuppr(false);
    },
  });

  // Après création : ouverture automatique de l'impression de l'étiquette
  useEffect(() => {
    if (params.get("etiquette") === "1" && m) {
      setEtiquette(true);
      setParams({}, { replace: true });
    }
  }, [params, setParams, m]);

  // Après une sortie : « Imprimer le bon » (lien ?bon=<n° de mouvement>)
  // Le paramètre reste dans l'URL tant que le bon est ouvert : un re-rendu de la page ne le perd pas.
  const bonDemande = params.get("bon");
  useEffect(() => {
    if (!bonDemande) return;
    let actif = true;
    mouvementsApi
      .detail(Number(bonDemande))
      .then((mv) => {
        if (actif) setBon(mv);
      })
      .catch((e: unknown) => {
        if (!actif) return;
        toast.erreur(messageErreur(e));
        setParams({}, { replace: true });
      });
    return () => {
      actif = false;
    };
  }, [bonDemande, setParams, toast]);

  const fermerBon = () => {
    setBon(null);
    if (bonDemande) setParams({}, { replace: true });
  };

  const genererCode = useMutation({
    mutationFn: () => materielsApi.genererCodeBarre(materielId),
    onSuccess: async (res) => {
      toast.succes(`Code-barre ${res.code_barre ?? ""} attribué.`);
      await invalider();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  if (isLoading) return <Chargement />;
  if (error) return <MessageErreur message={messageErreur(error)} />;
  if (!m) return null;

  const pret = m.mouvement_en_cours;

  return (
    <div className="space-y-6">
      <div>
        <Link to="/magasin/materiels" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-700">
          <ArrowLeft className="h-4 w-4" /> Retour au catalogue
        </Link>
      </div>

      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-brand-900">{m.reference}</h1>
            <BadgeEtat etat={m.etat} />
          </div>
          <p className="mt-1 text-slate-600">{m.designation}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {peutMouvements && m.etat === "disponible" && (
            <Link to={`/magasin/mouvements/sortie?materiel_id=${m.id}`} className="btn-warning">
              <LogOut className="h-4 w-4" /> Enregistrer une sortie
            </Link>
          )}
          {peutMouvements && m.etat === "en_pret" && pret && (
            <Link to={`/magasin/mouvements/${pret.id}/retour`} className="btn-success">
              <LogIn className="h-4 w-4" /> Enregistrer le retour
            </Link>
          )}
          {m.code_barre ? (
            <button type="button" className="btn-secondary" onClick={() => setEtiquette(true)}>
              <Printer className="h-4 w-4" /> Étiquette
            </button>
          ) : (
            peutGerer && (
              <button type="button" className="btn-secondary" disabled={genererCode.isPending} onClick={() => genererCode.mutate()}>
                <Barcode className="h-4 w-4" /> Générer un code-barre
              </button>
            )
          )}
          {peutGerer && (
            <button type="button" className="btn-secondary" onClick={() => setEdition(true)}>
              <Pencil className="h-4 w-4" /> Modifier
            </button>
          )}
          {estAdmin && (
            <button type="button" className="btn-secondary text-red-600" onClick={() => setConfirmSuppr(true)}>
              <Trash2 className="h-4 w-4" /> Supprimer
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-2">
          <h2 className="mb-4 font-semibold text-brand-900">Informations</h2>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-4 md:grid-cols-3">
            <Info label="Catégorie">{m.categorie_nom ?? "—"}</Info>
            <Info label="Code-barre">
              <span className="font-mono">{m.code_barre ?? "—"}</span>
            </Info>
            <Info label="Valeur d'achat">{formatFCFA(m.valeur_achat)}</Info>
            <Info label="Date d'achat">{formatDate(m.date_achat)}</Info>
            <Info label="Ajouté le">{formatDateHeure(m.created_at)}</Info>
          </dl>
          {m.code_barre && (
            <button
              type="button"
              onClick={() => setEtiquette(true)}
              className="mt-4 flex w-full max-w-xs flex-col items-center rounded-lg border border-slate-200 bg-white p-3 hover:border-brand-300"
              title="Imprimer l'étiquette"
            >
              <CodeBarre valeur={m.code_barre} className="h-16 w-full" />
            </button>
          )}
          {m.notes && (
            <div className="mt-4 rounded-lg bg-slate-50 p-3 text-sm text-slate-600">
              <span className="font-medium text-slate-700">Notes : </span>
              {m.notes}
            </div>
          )}
        </div>

        <div className={`card p-5 ${pret?.en_retard ? "border-red-300 bg-red-50/50" : ""}`}>
          <h2 className="mb-4 font-semibold text-brand-900">Prêt en cours</h2>
          {pret ? (
            <dl className="space-y-3">
              <Info label="Emprunteur">
                {pret.emprunteur_nom}
                {pret.emprunteur_service && <span className="text-slate-400">, {pret.emprunteur_service}</span>}
              </Info>
              <Info label="Depuis le">{formatDateHeure(pret.date_mouvement)}</Info>
              <Info label="Retour prévu">
                <span className={pret.en_retard ? "font-semibold text-red-600" : undefined}>
                  {formatDateHeure(pret.date_retour_prevue)}
                </span>{" "}
                <BadgeMouvement mouvement={pret} />
              </Info>
              <Info label="Motif">{pret.motif ?? "—"}</Info>
              <Info label="État à la sortie">{libelleEtatSortie(pret.etat_sortie)}</Info>
              <Info label="Validé par">{pret.valide_par ?? "—"}</Info>
              {pret.emprunteur_telephone && <Info label="Téléphone">{pret.emprunteur_telephone}</Info>}
              {peutExporter && (
                <button type="button" className="btn-secondary btn-sm" onClick={() => setBon(pret)}>
                  <FileText className="h-3.5 w-3.5" /> Bon de sortie
                </button>
              )}
            </dl>
          ) : (
            <p className="text-sm text-slate-500">Aucun prêt en cours pour ce matériel.</p>
          )}
        </div>
      </div>

      <GalerieImages materielId={m.id} reference={m.reference} modifiable={peutGerer} />

      <ReservationsMateriel materiel={m} />

      <div className="card overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
          <h2 className="flex items-center gap-2 font-semibold text-brand-900">
            <History className="h-4 w-4" /> Historique (10 derniers mouvements)
          </h2>
          <Link to={`/magasin/mouvements?materiel_id=${m.id}`} className="text-sm text-brand-700 hover:underline">
            Voir tout l'historique
          </Link>
        </div>
        {m.derniers_mouvements.length === 0 ? (
          <EtatVide titre="Aucun mouvement" description="Ce matériel n'a encore jamais été prêté." />
        ) : (
          <TableMouvements
            mouvements={m.derniers_mouvements}
            afficherMateriel={false}
            peutRetourner={peutMouvements}
            onBon={peutExporter ? setBon : undefined}
          />
        )}
      </div>

      <Modal ouvert={edition} titre={`Modifier ${m.reference}`} onFermer={() => setEdition(false)} largeur="lg">
        <MaterielForm
          initial={m}
          libelleValider="Enregistrer les modifications"
          onAnnuler={() => setEdition(false)}
          onValider={async (payload) => {
            try {
              await materielsApi.modifier(m.id, payload);
              await invalider();
              toast.succes("Matériel mis à jour.");
              setEdition(false);
            } catch (e) {
              toast.erreur(messageErreur(e));
            }
          }}
        />
      </Modal>

      <ImpressionEtiquettes ouvert={etiquette} materiels={[m]} onFermer={() => setEtiquette(false)} />
      <ImpressionBon mouvement={bon} onFermer={fermerBon} />

      <ConfirmDialog
        ouvert={confirmSuppr}
        titre="Supprimer ce matériel ?"
        danger
        libelleConfirmer="Supprimer définitivement"
        enCours={suppression.isPending}
        message={
          <>
            Le matériel <strong>{m.reference}</strong> sera supprimé définitivement. Un matériel ayant un historique de
            prêts ne peut pas être supprimé : passez-le plutôt « hors service ».
          </>
        }
        onAnnuler={() => setConfirmSuppr(false)}
        onConfirmer={() => suppression.mutate()}
      />
    </div>
  );
}
