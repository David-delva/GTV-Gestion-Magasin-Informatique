import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { IdCard, Landmark, Pencil, Plus, Trash2 } from "lucide-react";
import { directionApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Statut } from "@/components/Badges";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { ConfirmDialog } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { useActualiserRh } from "@/components/rh/communs";
import { DirigeantForm, LIBELLES_EPOQUE, type Epoque } from "@/components/rh/DirigeantForm";
import { LienAgent } from "@/components/rh/LienAgent";
import { PortraitDirigeant } from "@/components/rh/PhotoAgent";
import type { DirigeantOut } from "@/types";

const EPOQUES = Object.keys(LIBELLES_EPOQUE) as Epoque[];

interface Actions {
  gestion: boolean;
  modifier: (d: DirigeantOut) => void;
  supprimer: (d: DirigeantOut) => void;
}

function Boutons({ d, gestion, modifier, supprimer }: Actions & { d: DirigeantOut }) {
  return (
    <div className="flex shrink-0 items-center gap-1">
      {d.agent_id !== null && d.agent_nom !== null && (
        <LienAgent id={d.agent_id} className="btn-secondary btn-sm">
          <IdCard className="h-4 w-4" /> Sa fiche
        </LienAgent>
      )}
      {gestion && (
        <>
          <button type="button" className="btn-ghost btn-sm" title="Modifier" aria-label={`Modifier ${d.nom}`} onClick={() => modifier(d)}>
            <Pencil className="h-4 w-4" />
          </button>
          <button type="button" className="btn-ghost btn-sm text-red-600" title="Mettre à la corbeille" aria-label={`Mettre ${d.nom} à la corbeille`} onClick={() => supprimer(d)}>
            <Trash2 className="h-4 w-4" />
          </button>
        </>
      )}
    </div>
  );
}

function AConfirmer({ d }: { d: DirigeantOut }) {
  if (!d.a_confirmer) return null;
  return (
    <Statut ton="ambre" signale>
      À confirmer
    </Statut>
  );
}

/** La personne en poste : grand portrait, en tête de page. */
function EnFonction({ d, ...actions }: Actions & { d: DirigeantOut }) {
  return (
    <article className="card flex flex-col gap-4 p-4 sm:flex-row sm:items-center sm:gap-6 sm:p-5">
      <PortraitDirigeant d={d} className="h-48 w-[9.6rem] shrink-0 self-center rounded-[10px] text-3xl" />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <Statut ton="vert">En fonction</Statut>
          <AConfirmer d={d} />
        </div>
        <h2 className="mt-1 break-words text-2xl font-bold text-brand-900">{d.nom}</h2>
        <p className="text-slate-700">{d.fonction}</p>
        <p className="chiffres mt-1 text-sm font-semibold text-brand-700">{d.periode}</p>
        {d.note && <p className="mt-2 max-w-prose text-sm text-slate-500">{d.note}</p>}
        <div className="mt-3 flex">
          <Boutons d={d} {...actions} />
        </div>
      </div>
    </article>
  );
}

/** Une étape de la frise : période à gauche sur grand écran, au-dessus du nom sinon. */
function Etape({ d, ...actions }: Actions & { d: DirigeantOut }) {
  return (
    <li className="group flex gap-3 sm:gap-4">
      <div className="chiffres hidden w-40 shrink-0 pt-5 text-right text-sm font-semibold text-brand-800 md:block">{d.periode}</div>
      <div aria-hidden className="relative w-3 shrink-0">
        <span className="absolute bottom-0 left-1/2 top-0 w-px -translate-x-1/2 bg-slate-200 group-first:top-7 group-last:bottom-auto group-last:h-7 group-only:hidden" />
        <span className="absolute left-0 top-[1.4rem] h-3 w-3 rounded-full border-2 border-brand-600 bg-white" />
      </div>
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-2 py-2">
        <PortraitDirigeant d={d} className="h-[4.5rem] w-[3.6rem] shrink-0 rounded-[6px] text-base" />
        <div className="min-w-[10rem] flex-1">
          <p className="chiffres text-xs font-semibold text-brand-700 md:hidden">{d.periode}</p>
          <div className="flex flex-wrap items-center gap-x-2">
            <h3 className="break-words font-semibold text-brand-950">{d.nom}</h3>
            <AConfirmer d={d} />
          </div>
          <p className="text-sm text-slate-600">{d.fonction}</p>
          {d.note && <p className="max-w-prose text-xs text-slate-500">{d.note}</p>}
        </div>
        <div className="ml-auto">
          <Boutons d={d} {...actions} />
        </div>
      </div>
    </li>
  );
}

export function HistoriquePage() {
  const { peut } = useAuth();
  const toast = useToast();
  const actualiser = useActualiserRh();
  const { data, isLoading, error } = useQuery({ queryKey: ["rh", "direction"], queryFn: directionApi.lister });
  const [formulaire, setFormulaire] = useState<{ cible?: DirigeantOut } | null>(null);
  const [aSupprimer, setASupprimer] = useState<DirigeantOut | null>(null);
  const supprimer = useMutation({
    mutationFn: (d: DirigeantOut) => directionApi.corbeille(d.id),
    onSuccess: () => toast.succes("Mis à la corbeille."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: async () => {
      setASupprimer(null);
      await actualiser();
    },
  });
  const actions: Actions = {
    gestion: peut("rh.gestion"),
    modifier: (d) => setFormulaire({ cible: d }),
    supprimer: setASupprimer,
  };
  const ajouter = (
    <button type="button" className="btn-primary" onClick={() => setFormulaire({})}>
      <Plus className="h-4 w-4" /> Ajouter
    </button>
  );

  return (
    <div className="mx-auto w-full max-w-5xl">
      <EnTetePage
        titre="Historique de la direction"
        sousTitre="Les responsables de la chaîne, de la RTG à Gabon Télévision"
        actions={actions.gestion ? ajouter : undefined}
      />
      {error && <MessageErreur message={messageErreur(error)} />}
      {isLoading && <Chargement />}
      {data && data.length === 0 && (
        <div className="card">
          <EtatVide icone={<Landmark className="h-10 w-10" />} titre="Aucun nom dans l'historique" />
        </div>
      )}
      <div className="space-y-4">
        {data?.filter((d) => d.en_fonction).map((d) => <EnFonction key={d.id} d={d} {...actions} />)}
        {EPOQUES.map((epoque) => {
          const etapes = data?.filter((d) => d.epoque === epoque && !d.en_fonction) ?? [];
          if (etapes.length === 0) return null;
          return (
            <section key={epoque} className="card p-4 sm:p-5">
              <h2 className="titre-section !text-brand-800">{LIBELLES_EPOQUE[epoque]}</h2>
              <ol className="mt-2">
                {etapes.map((d) => (
                  <Etape key={d.id} d={d} {...actions} />
                ))}
              </ol>
            </section>
          );
        })}
      </div>
      {formulaire && <DirigeantForm cible={formulaire.cible} onFermer={() => setFormulaire(null)} />}
      <ConfirmDialog
        ouvert={aSupprimer !== null}
        titre="Mettre à la corbeille ?"
        message={`« ${aSupprimer?.nom} » sera retiré de l'historique. Un administrateur RH pourra le restaurer.`}
        libelleConfirmer="Mettre à la corbeille"
        danger
        enCours={supprimer.isPending}
        onConfirmer={() => aSupprimer && supprimer.mutate(aSupprimer)}
        onAnnuler={() => setASupprimer(null)}
      />
    </div>
  );
}
