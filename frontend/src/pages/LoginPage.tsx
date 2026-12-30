import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Info, LogIn } from "lucide-react";
import { lireMotifDeconnexion, MESSAGES_DECONNEXION, pageAccueil, useAuth } from "@/auth/AuthContext";
import { authApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { Chargement, MessageErreur } from "@/components/Feedback";
import { CartoucheLogo, IMAGES_GTV } from "@/components/LogoGTV";

const schema = z.object({
  email: z.string().trim().min(1, "L'adresse e-mail est obligatoire.").email("Adresse e-mail invalide."),
  password: z.string().min(1, "Le mot de passe est obligatoire."),
});
type Valeurs = z.infer<typeof schema>;

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [erreur, setErreur] = useState<string | null>(null);
  const [motif] = useState(lireMotifDeconnexion);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({ resolver: zodResolver(schema), defaultValues: { email: "", password: "" } });

  const { data: etat, isLoading } = useQuery({ queryKey: ["etat-installation"], queryFn: authApi.etatInstallation });

  if (user) return <Navigate to={pageAccueil(user)} replace />;
  if (isLoading) return <Chargement plein />;
  // Premier lancement : aucun compte n'existe, l'assistant crée le Super Admin
  if (etat && !etat.installe) return <Navigate to="/installation" replace />;

  const onSubmit = async (v: Valeurs) => {
    setErreur(null);
    try {
      const u = await login(v.email, v.password);
      navigate(pageAccueil(u), { replace: true });
    } catch (e) {
      setErreur(messageErreur(e, "Connexion impossible."));
    }
  };

  return (
    <div className="relative flex min-h-full overflow-hidden bg-brand-950">
      {/* Plateau du journal télévisé, assombri pour garder le texte lisible */}
      <img src={IMAGES_GTV.plateau} alt="" className="absolute inset-0 h-full w-full object-cover" draggable={false} />
      <div
        className="absolute inset-0"
        style={{
          background:
            "linear-gradient(90deg, rgb(var(--p-bleu-950) / 0.94) 0%, rgb(var(--p-bleu-950) / 0.82) 45%, rgb(var(--p-bleu-900) / 0.45) 100%)",
        }}
      />
      <div className="filet-gtv absolute inset-x-0 top-0 h-1" />

      <div className="relative mx-auto flex w-full max-w-6xl items-center justify-between gap-12 px-10 py-10">
        <div className="hidden max-w-md lg:block">
          <CartoucheLogo taille="lg" />
          <h1 className="mt-8 font-display text-6xl font-bold uppercase leading-none tracking-wide text-white">GTV Gestion</h1>
          <p className="mt-4 text-lg text-brand-100">
            Magasin, parc informatique et ressources humaines de Gabon Télévision, sur ce poste, sans connexion Internet.
          </p>
          <div className="mt-10 flex items-center gap-3 text-sm text-ciel-300">
            <span className="h-px w-10 bg-ciel-400" aria-hidden />
            Gabon Télévision
          </div>
        </div>

        <div className="mx-auto w-full max-w-sm lg:mx-0">
          <div className="mb-6 flex items-center gap-3 lg:hidden">
            <CartoucheLogo />
            <span className="font-display text-3xl font-bold uppercase tracking-wide text-white">GTV Gestion</span>
          </div>
          <form onSubmit={handleSubmit(onSubmit)} className="card overflow-hidden" noValidate>
            <div className="filet-gtv h-1" />
            <div className="space-y-4 p-7">
              <div>
                <h2 className="text-2xl font-bold uppercase tracking-wide">Connexion</h2>
                <p className="text-sm text-slate-500">Identifiez-vous avec votre compte GTV Gestion.</p>
              </div>
              {motif && !erreur && (
                <div className="flex items-start gap-2 rounded border-l-4 border-brand-500 bg-brand-50 p-3 text-sm text-brand-800">
                  <Info className="mt-0.5 h-4 w-4 shrink-0" /> {MESSAGES_DECONNEXION[motif]}
                </div>
              )}
              {erreur && <MessageErreur message={erreur} />}
              <Champ label="Adresse e-mail" erreur={errors.email?.message}>
                <input
                  type="email"
                  autoFocus
                  autoComplete="username"
                  className={`input ${errors.email ? "input-error" : ""}`}
                  placeholder="prenom.nom@gtv.ga"
                  {...register("email")}
                />
              </Champ>
              <Champ label="Mot de passe" erreur={errors.password?.message}>
                <input
                  type="password"
                  autoComplete="current-password"
                  className={`input ${errors.password ? "input-error" : ""}`}
                  {...register("password")}
                />
              </Champ>
              <button type="submit" className="btn-primary w-full" disabled={isSubmitting}>
                <LogIn className="h-4 w-4" />
                {isSubmitting ? "Connexion…" : "Se connecter"}
              </button>
              <div className="text-center text-xs">
                <Link to="/recuperation" className="text-slate-500 hover:text-brand-700 hover:underline">
                  Mot de passe Super Admin oublié ?
                </Link>
              </div>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
