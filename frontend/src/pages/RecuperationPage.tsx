import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useNavigate } from "react-router-dom";
import { LifeBuoy } from "lucide-react";
import { authApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { CodeRecuperation } from "@/components/CodeRecuperation";
import { MessageErreur } from "@/components/Feedback";
import { CartoucheLogo } from "@/components/LogoGTV";
import { AIDE_MOT_DE_PASSE, nouveauMotDePasse } from "@/lib/motDePasse";

const schema = z
  .object({
    email: z.string().trim().min(1, "L'adresse e-mail est obligatoire.").email("Adresse e-mail invalide."),
    code: z
      .string()
      .trim()
      .refine((v) => v.replace(/[^A-Za-z0-9]/g, "").length === 16, "Le code compte 16 caractères (XXXX-XXXX-XXXX-XXXX)."),
    nouveau: nouveauMotDePasse,
    confirmation: z.string(),
  })
  .refine((v) => v.nouveau === v.confirmation, { path: ["confirmation"], message: "Les deux mots de passe diffèrent." });
type Valeurs = z.infer<typeof schema>;

/** Récupération du Super Admin avec le code remis à l'installation (aucun service en ligne). */
export function RecuperationPage() {
  const navigate = useNavigate();
  const [erreur, setErreur] = useState<string | null>(null);
  const [nouveauCode, setNouveauCode] = useState<{ code: string; email: string } | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", code: "", nouveau: "", confirmation: "" },
  });

  const soumettre = async (v: Valeurs) => {
    setErreur(null);
    try {
      const r = await authApi.recuperation(v.email.trim(), v.code.trim(), v.nouveau);
      setNouveauCode({ code: r.code_recuperation, email: v.email.trim() });
    } catch (e) {
      setErreur(messageErreur(e, "Récupération impossible."));
    }
  };

  return (
    <div className="min-h-full bg-brand-950 px-6 py-10">
      <div className="mx-auto max-w-xl">
        <div className="mb-6 flex items-center gap-3">
          <CartoucheLogo />
          <div className="font-display text-3xl font-bold uppercase tracking-wide text-white">GTV Gestion</div>
        </div>
        <div className="card overflow-hidden">
          <div className="filet-gtv h-1" />
          <div className="p-7">
            <h1 className="flex items-center gap-2 text-2xl font-bold">
              <LifeBuoy className="h-6 w-6 text-brand-600" /> Récupération du Super Admin
            </h1>
            {nouveauCode ? (
              <div className="mt-4">
                <p className="mb-4 text-sm text-slate-600">
                  Le mot de passe est changé et toutes les sessions ouvertes ont été fermées. L'ancien code ne fonctionne
                  plus : voici le nouveau.
                </p>
                <CodeRecuperation
                  code={nouveauCode.code}
                  email={nouveauCode.email}
                  libelleContinuer="Se connecter"
                  onContinuer={() => navigate("/login", { replace: true })}
                />
              </div>
            ) : (
              <form onSubmit={handleSubmit(soumettre)} className="mt-4 space-y-4" noValidate>
                <p className="text-sm text-slate-500">
                  Saisissez le code de récupération imprimé lors de l'installation. Après plusieurs essais erronés, la
                  récupération est bloquée quelques minutes.
                </p>
                {erreur && <MessageErreur message={erreur} />}
                <Champ label="Adresse e-mail du Super Admin" requis erreur={errors.email?.message}>
                  <input type="email" autoFocus autoComplete="username" className="input" {...register("email")} />
                </Champ>
                <Champ label="Code de récupération" requis erreur={errors.code?.message}>
                  <input className="input font-mono uppercase tracking-widest" placeholder="XXXX-XXXX-XXXX-XXXX" {...register("code")} />
                </Champ>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <Champ label="Nouveau mot de passe" requis erreur={errors.nouveau?.message} aide={AIDE_MOT_DE_PASSE}>
                    <input type="password" autoComplete="new-password" className="input" {...register("nouveau")} />
                  </Champ>
                  <Champ label="Confirmation" requis erreur={errors.confirmation?.message}>
                    <input type="password" autoComplete="new-password" className="input" {...register("confirmation")} />
                  </Champ>
                </div>
                <div className="flex items-center justify-between border-t border-slate-100 pt-4">
                  <Link to="/login" className="text-sm text-brand-700 hover:underline">
                    Retour à la connexion
                  </Link>
                  <button type="submit" className="btn-primary" disabled={isSubmitting}>
                    {isSubmitting ? "Vérification…" : "Changer le mot de passe"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
