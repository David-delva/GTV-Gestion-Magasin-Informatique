import { useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Navigate, useNavigate } from "react-router-dom";
import { DatabaseZap, FileArchive, FolderSearch, Sparkles, UserCog } from "lucide-react";
import { authApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { CodeRecuperation } from "@/components/CodeRecuperation";
import { Chargement, MessageErreur } from "@/components/Feedback";
import { CartoucheLogo } from "@/components/LogoGTV";
import { RapportImportVue } from "@/components/RapportImportVue";
import { AIDE_MOT_DE_PASSE, nouveauMotDePasse } from "@/lib/motDePasse";
import type { RapportImport } from "@/types";

type Etape = "choix" | "import" | "admin" | "code";

const schema = z
  .object({
    nom_complet: z.string().trim().min(1, "Le nom est obligatoire.").max(150),
    email: z.string().trim().min(1, "L'adresse e-mail est obligatoire.").email("Adresse e-mail invalide."),
    password: nouveauMotDePasse,
    confirmation: z.string(),
  })
  .refine((v) => v.password === v.confirmation, { path: ["confirmation"], message: "Les deux mots de passe diffèrent." });
type Valeurs = z.infer<typeof schema>;

function Cadre({ titre, sousTitre, children }: { titre: string; sousTitre: string; children: ReactNode }) {
  return (
    <div className="min-h-full bg-brand-950 px-6 py-10">
      <div className="mx-auto max-w-3xl">
        <div className="mb-6 flex items-center gap-3">
          <CartoucheLogo />
          <div>
            <div className="font-display text-3xl font-bold uppercase tracking-wide text-white">GTV Gestion</div>
            <div className="text-sm text-ciel-300">Premier lancement</div>
          </div>
        </div>
        <div className="card overflow-hidden">
          <div className="filet-gtv h-1" />
          <div className="p-7">
            <h1 className="text-2xl font-bold">{titre}</h1>
            <p className="mb-5 mt-1 text-sm text-slate-500">{sousTitre}</p>
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}

/**
 * Assistant du premier lancement : aucun compte n'existe d'avance.
 * 1. nouvelle installation ou reprise des données de GTV Stock 1.1.0 ;
 * 2. création du Super Admin ;
 * 3. affichage unique du code de récupération.
 */
export function InstallationPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [etape, setEtape] = useState<Etape>("choix");
  const [rapport, setRapport] = useState<RapportImport | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [code, setCode] = useState<{ code: string; email: string } | null>(null);
  const fichier = useRef<HTMLInputElement>(null);

  const { data: etat, isLoading } = useQuery({ queryKey: ["etat-installation"], queryFn: authApi.etatInstallation });
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({
    resolver: zodResolver(schema),
    defaultValues: { nom_complet: "", email: "", password: "", confirmation: "" },
  });

  if (isLoading || !etat) return <Chargement plein />;
  if (etat.installe && etape !== "code") return <Navigate to="/login" replace />;

  const importer = async (source: "dossier" | File) => {
    setErreur(null);
    setEnCours(true);
    try {
      const r =
        source === "dossier"
          ? await authApi.importerGtvStockAssistant()
          : await authApi.importerGtvStockAssistantFichier(source);
      setRapport(r);
      setEtape("import");
    } catch (e) {
      setErreur(messageErreur(e, "L'import a échoué. Les données de GTV Gestion n'ont pas été modifiées."));
    } finally {
      setEnCours(false);
    }
  };

  const creerAdmin = async (v: Valeurs) => {
    setErreur(null);
    try {
      const r = await authApi.installer(v.nom_complet.trim(), v.email.trim(), v.password);
      setCode({ code: r.code_recuperation, email: v.email.trim() });
      setEtape("code");
    } catch (e) {
      setErreur(messageErreur(e));
    }
  };

  if (etape === "code" && code) {
    return (
      <Cadre titre="Installation terminée" sousTitre="Le compte Super Admin est créé. Notez son code de récupération.">
        <CodeRecuperation
          code={code.code}
          email={code.email}
          libelleContinuer="Aller à l'écran de connexion"
          onContinuer={() => {
            void queryClient.invalidateQueries({ queryKey: ["etat-installation"] });
            navigate("/login", { replace: true });
          }}
        />
      </Cadre>
    );
  }

  if (etape === "admin" || etape === "import") {
    return (
      <Cadre
        titre={etape === "import" ? "Données de GTV Stock reprises" : "Compte Super Admin"}
        sousTitre="Le Super Admin gère les comptes, les rôles, les paramètres et les sauvegardes. Il n'existe pas de compte par défaut."
      >
        {rapport && etape === "import" && (
          <div className="mb-6">
            <RapportImportVue rapport={rapport} />
          </div>
        )}
        <form onSubmit={handleSubmit(creerAdmin)} className="space-y-4" noValidate>
          <h2 className="flex items-center gap-2 font-semibold text-brand-900">
            <UserCog className="h-5 w-5" /> Créer le Super Admin
          </h2>
          {rapport && (
            <p className="text-sm text-slate-500">
              Si vous reprenez l'adresse de l'ancien administrateur de GTV Stock, ce compte devient le Super Admin avec le
              nouveau mot de passe.
            </p>
          )}
          {erreur && <MessageErreur message={erreur} />}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Champ label="Nom complet" requis erreur={errors.nom_complet?.message} className="md:col-span-2">
              <input autoFocus className="input" {...register("nom_complet")} />
            </Champ>
            <Champ label="Adresse e-mail (identifiant)" requis erreur={errors.email?.message} className="md:col-span-2">
              <input type="email" autoComplete="username" className="input" {...register("email")} />
            </Champ>
            <Champ label="Mot de passe" requis erreur={errors.password?.message} aide={AIDE_MOT_DE_PASSE}>
              <input type="password" autoComplete="new-password" className="input" {...register("password")} />
            </Champ>
            <Champ label="Confirmation" requis erreur={errors.confirmation?.message}>
              <input type="password" autoComplete="new-password" className="input" {...register("confirmation")} />
            </Champ>
          </div>
          <div className="flex justify-between border-t border-slate-100 pt-4">
            {etape === "admin" ? (
              <button type="button" className="btn-ghost" onClick={() => setEtape("choix")}>
                Retour
              </button>
            ) : (
              <span />
            )}
            <button type="submit" className="btn-primary" disabled={isSubmitting}>
              {isSubmitting ? "Création…" : "Créer le Super Admin"}
            </button>
          </div>
        </form>
      </Cadre>
    );
  }

  return (
    <Cadre
      titre="Bienvenue dans GTV Gestion"
      sousTitre="Application hors ligne de Gabon Télévision pour le Magasin, le parc informatique et les ressources humaines. Choisissez comment démarrer."
    >
      {erreur && (
        <div className="mb-4">
          <MessageErreur message={erreur} />
        </div>
      )}
      {enCours ? (
        <Chargement texte="Import et contrôle des données de GTV Stock… (cela peut prendre une minute)" />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          <button
            type="button"
            className="card flex flex-col items-start gap-2 p-5 text-left hover:border-brand-400"
            onClick={() => setEtape("admin")}
          >
            <Sparkles className="h-7 w-7 text-brand-600" />
            <span className="font-semibold text-brand-900">Nouvelle installation</span>
            <span className="text-sm text-slate-500">Bases vides. Vous créerez ensuite le Super Admin.</span>
          </button>
          <div className="card flex flex-col items-start gap-2 p-5">
            <DatabaseZap className="h-7 w-7 text-brand-600" />
            <span className="font-semibold text-brand-900">Reprendre les données de GTV Stock 1.1.0</span>
            <span className="text-sm text-slate-500">
              Matériel, mouvements, emprunteurs, inventaires, photos et comptes. La source est copiée puis contrôlée,
              elle n'est jamais modifiée.
            </span>
            {etat.gtvstock_detecte ? (
              <button type="button" className="btn-primary btn-sm mt-1" onClick={() => void importer("dossier")}>
                <FolderSearch className="h-4 w-4" /> Importer depuis {etat.gtvstock_detecte}
              </button>
            ) : (
              <span className="text-xs text-slate-400">Aucune installation de GTV Stock trouvée sur ce poste.</span>
            )}
            <button type="button" className="btn-secondary btn-sm" onClick={() => fichier.current?.click()}>
              <FileArchive className="h-4 w-4" /> Importer une sauvegarde GTV Stock (.zip)
            </button>
            <input
              ref={fichier}
              type="file"
              accept=".zip,application/zip"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                if (f) void importer(f);
              }}
            />
          </div>
        </div>
      )}
    </Cadre>
  );
}
