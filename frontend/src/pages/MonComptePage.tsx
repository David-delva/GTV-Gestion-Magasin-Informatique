import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate } from "react-router-dom";
import { useState } from "react";
import { KeyRound, LifeBuoy, ShieldAlert } from "lucide-react";
import { authApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { pageAccueil, useAuth } from "@/auth/AuthContext";
import { CodeRecuperation } from "@/components/CodeRecuperation";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { AIDE_MOT_DE_PASSE, nouveauMotDePasse } from "@/lib/motDePasse";
import { BadgeRole } from "@/components/Badges";
import { Champ } from "@/components/Champ";
import { EnTetePage } from "@/components/Feedback";
import { useToast } from "@/components/Toast";

const schema = z
  .object({
    ancien: z.string().min(1, "Saisissez votre mot de passe actuel."),
    nouveau: nouveauMotDePasse,
    confirmation: z.string(),
  })
  .refine((v) => v.nouveau === v.confirmation, {
    path: ["confirmation"],
    message: "Les deux mots de passe ne correspondent pas.",
  })
  .refine((v) => v.nouveau !== v.ancien, {
    path: ["nouveau"],
    message: "Le nouveau mot de passe doit être différent de l'actuel.",
  });
type Valeurs = z.infer<typeof schema>;

function Info({ label, valeur }: { label: string; valeur: string | null }) {
  return (
    <div className="flex justify-between gap-4 py-1.5 text-sm">
      <span className="text-slate-500">{label}</span>
      <span className="font-medium text-slate-800">{valeur ?? "—"}</span>
    </div>
  );
}

export function MonComptePage() {
  const { user, majUtilisateur } = useAuth();
  const [confirmCode, setConfirmCode] = useState(false);
  const [code, setCode] = useState<string | null>(null);
  const [generation, setGeneration] = useState(false);
  const toast = useToast();
  const navigate = useNavigate();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({ resolver: zodResolver(schema), defaultValues: { ancien: "", nouveau: "", confirmation: "" } });

  if (!user) return null;
  const oblige = user.doit_changer_mdp;

  const onSubmit = async (v: Valeurs) => {
    try {
      const maj = await authApi.changerMonMotDePasse(v.ancien, v.nouveau);
      majUtilisateur(maj);
      reset();
      toast.succes("Mot de passe modifié.");
      if (oblige) navigate(pageAccueil(maj), { replace: true });
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  return (
    <div className="mx-auto max-w-2xl">
      <EnTetePage titre="Mon compte" />

      {oblige && (
        <div className="mb-5 flex items-start gap-3 rounded-xl border border-orange-200 bg-orange-50 p-4 text-sm text-orange-900">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-orange-500" />
          <div>
            <p className="font-semibold">Changement de mot de passe obligatoire</p>
            <p>
              Votre mot de passe actuel est provisoire (ou celui fourni à l'installation). Choisissez un mot de passe
              personnel pour accéder à l'application.
            </p>
          </div>
        </div>
      )}

      <div className="card mb-5 p-5">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="font-semibold text-brand-900">{user.nom_complet}</h2>
          <div className="flex gap-1">
            {user.super_admin ? (
              <BadgeRole role="super_admin" />
            ) : (
              <>
                {user.roles.magasin && <BadgeRole role={user.roles.magasin} prefixe="Magasin" />}
                {user.roles.informatique && <BadgeRole role={user.roles.informatique} prefixe="Informatique" />}
                {user.roles.rh && <BadgeRole role={user.roles.rh} prefixe="RH" />}
              </>
            )}
          </div>
        </div>
        <Info label="Adresse e-mail" valeur={user.email} />
        <Info label="Service" valeur={user.service} />
        <Info label="Téléphone" valeur={user.telephone} />
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="card space-y-4 p-5" noValidate>
        <h2 className="flex items-center gap-2 font-semibold text-brand-900">
          <KeyRound className="h-5 w-5" /> Changer mon mot de passe
        </h2>
        <Champ label="Mot de passe actuel" requis erreur={errors.ancien?.message}>
          <input type="password" autoComplete="current-password" autoFocus className="input" {...register("ancien")} />
        </Champ>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Champ
            label="Nouveau mot de passe"
            requis
            erreur={errors.nouveau?.message}
            aide={AIDE_MOT_DE_PASSE}
          >
            <input type="password" autoComplete="new-password" className="input" {...register("nouveau")} />
          </Champ>
          <Champ label="Confirmation" requis erreur={errors.confirmation?.message}>
            <input type="password" autoComplete="new-password" className="input" {...register("confirmation")} />
          </Champ>
        </div>
        <div className="flex justify-end border-t border-slate-100 pt-4">
          <button type="submit" className="btn-primary" disabled={isSubmitting}>
            {isSubmitting ? "Enregistrement…" : "Enregistrer le nouveau mot de passe"}
          </button>
        </div>
      </form>

      {user.super_admin && !oblige && (
        <div className="card mt-5 space-y-3 p-5">
          <h2 className="flex items-center gap-2 font-semibold text-brand-900">
            <LifeBuoy className="h-5 w-5" /> Code de récupération
          </h2>
          <p className="text-sm text-slate-600">
            Le code imprimé à l'installation permet de reprendre la main si ce mot de passe est oublié. S'il est perdu
            ou a pu être vu, générez-en un nouveau : l'ancien cesse aussitôt de fonctionner.
          </p>
          <button type="button" className="btn-secondary" onClick={() => setConfirmCode(true)}>
            Générer un nouveau code
          </button>
        </div>
      )}

      <ConfirmDialog
        ouvert={confirmCode}
        titre="Générer un nouveau code de récupération ?"
        message="L'ancien code ne fonctionnera plus. Le nouveau code ne sera affiché qu'une fois."
        libelleConfirmer="Générer"
        enCours={generation}
        onAnnuler={() => setConfirmCode(false)}
        onConfirmer={() => {
          setGeneration(true);
          authApi
            .nouveauCodeRecuperation()
            .then((r) => {
              setCode(r.code_recuperation);
              setConfirmCode(false);
            })
            .catch((e: unknown) => toast.erreur(messageErreur(e)))
            .finally(() => setGeneration(false));
        }}
      />
      <Modal ouvert={code !== null} titre="Nouveau code de récupération" onFermer={() => undefined} largeur="md">
        {code && <CodeRecuperation code={code} email={user.email} libelleContinuer="Fermer" onContinuer={() => setCode(null)} />}
      </Modal>
    </div>
  );
}
