import { useEffect, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { FileText, FolderOpen } from "lucide-react";
import { aProposApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { useToast } from "@/components/Toast";
import { bureau } from "@/lib/bureau";
import { formatDateHeure, formatTaille } from "@/lib/format";
import { telecharger } from "@/lib/telecharger";
import { CartoucheLogo, IMAGES_GTV } from "@/components/LogoGTV";

const NOMS_BASES: Record<string, string> = { auth: "Comptes et sécurité", magasin: "Magasin", informatique: "Informatique", rh: "Ressources humaines" };

function Ligne({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-6 border-b border-slate-100 py-2 text-sm last:border-0">
      <span className="text-slate-500">{label}</span>
      <span className="break-all text-right font-medium text-slate-800">{children}</span>
    </div>
  );
}

export function AProposPage() {
  const { peut } = useAuth();
  const estAdmin = peut("admin.sauvegardes");
  const toast = useToast();
  const { data, isLoading, error } = useQuery({ queryKey: ["a-propos"], queryFn: aProposApi.lire });
  const [webview2, setWebview2] = useState<string | null>(null);

  useEffect(() => {
    void bureau.versionWebView2().then(setWebview2);
  }, []);

  const ouvrirDossier = async () => {
    if (!(await bureau.ouvrirDossierDonnees())) toast.info("Disponible uniquement dans l'application installée.");
  };

  const journalTechnique = async () => {
    try {
      await telecharger("/a-propos/journal-technique", {}, "gtvgestion.log");
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  if (isLoading) return <Chargement />;
  if (error) return <MessageErreur message={messageErreur(error)} />;
  if (!data) return null;

  return (
    <div className="mx-auto max-w-3xl">
      <EnTetePage titre="À propos" />

      <div className="card mb-5 overflow-hidden">
        {/* Siège de Gabon Télévision */}
        <div className="relative h-44">
          <img src={IMAGES_GTV.siege} alt="Siège de Gabon Télévision" className="h-full w-full object-cover" draggable={false} />
          <div className="absolute inset-0 bg-gradient-to-t from-brand-950/70 to-transparent" />
          <div className="absolute bottom-4 left-0">
            <CartoucheLogo taille="lg" />
          </div>
        </div>
        <div className="filet-gtv h-1" />
        <div className="p-6">
          <h2 className="text-xl font-bold text-brand-900">
            {data.application} <span className="text-base font-medium text-slate-500">version {data.version}</span>
          </h2>
          <p className="text-sm text-slate-500">Magasin, parc informatique et ressources humaines de Gabon Télévision.</p>
          <p className="mt-1 text-xs text-slate-400">
            Fonctionne entièrement sur ce poste : aucune connexion Internet n'est nécessaire.
          </p>
        </div>
      </div>

      <div className="card mb-5 p-5">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="font-semibold text-brand-900">Données</h3>
          {bureau.disponible() && (
            <button type="button" className="btn-secondary btn-sm" onClick={ouvrirDossier}>
              <FolderOpen className="h-4 w-4" /> Ouvrir le dossier des données
            </button>
          )}
        </div>
        <Ligne label="Dossier des données">{data.dossier_donnees}</Ligne>
        {Object.entries(data.bases).map(([nom, taille]) => (
          <Ligne key={nom} label={`Base ${NOMS_BASES[nom] ?? nom}`}>
            {formatTaille(taille)} · schéma v{data.versions_schemas[nom] ?? "?"}
          </Ligne>
        ))}
        <Ligne label="Photos du Magasin">{data.nb_photos}</Ligne>
        <Ligne label="Pièces jointes Informatique">{data.nb_pieces_jointes}</Ligne>
        <Ligne label="Documents RH">{data.nb_documents_rh}</Ligne>
        <Ligne label="Taille des fichiers">{formatTaille(data.taille_fichiers)}</Ligne>
        <Ligne label="Dernière sauvegarde">
          {data.derniere_sauvegarde ? formatDateHeure(data.derniere_sauvegarde) : "Aucune"}
          {estAdmin && (
            <Link to="/admin/sauvegardes" className="ml-2 font-normal text-brand-700 hover:underline">
              Gérer
            </Link>
          )}
        </Ligne>
        <Ligne label="Sauvegardes conservées">{data.nb_sauvegardes}</Ligne>
      </div>

      <div className="card p-5">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="font-semibold text-brand-900">Informations techniques</h3>
          {estAdmin && (
            <button type="button" className="btn-secondary btn-sm" onClick={journalTechnique}>
              <FileText className="h-4 w-4" /> Journal technique
            </button>
          )}
        </div>
        <Ligne label="Interface">{__APP_VERSION__}</Ligne>
        <Ligne label="Mode">{data.mode === "exe" ? "Application installée" : "Développement"}</Ligne>
        <Ligne label="Python">{data.python}</Ligne>
        <Ligne label="SQLite">{data.sqlite}</Ligne>
        <Ligne label="Microsoft Edge WebView2">{webview2 ?? "—"}</Ligne>
        <Ligne label="Journal technique">{data.fichier_journal}</Ligne>
      </div>
    </div>
  );
}
