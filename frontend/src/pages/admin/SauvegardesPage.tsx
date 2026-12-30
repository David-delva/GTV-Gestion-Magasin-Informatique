import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  DatabaseBackup,
  Download,
  FileUp,
  FolderInput,
  HardDriveUpload,
  PackageOpen,
  RotateCcw,
  Save,
  Trash2,
} from "lucide-react";
import { authApi, sauvegardesApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { RapportImportVue } from "@/components/RapportImportVue";
import { useToast } from "@/components/Toast";
import { formatDateHeure, formatTaille } from "@/lib/format";
import { telecharger } from "@/lib/telecharger";
import type { RapportImport, Sauvegarde } from "@/types";

const MOT_CONFIRMATION = "RESTAURER";

type Cible = { type: "sauvegarde"; sauvegarde: Sauvegarde } | { type: "fichier"; fichier: File };

const LIBELLES_TYPE: Record<Sauvegarde["type"], string> = {
  auto: "Automatique",
  manuelle: "Manuelle",
  securite: "Avant restauration",
};

function resumeCompteurs(c: Record<string, number>): string {
  const morceaux: string[] = [];
  if (c.materiels !== undefined) morceaux.push(`${c.materiels} matériel(s)`);
  if (c.equipements !== undefined) morceaux.push(`${c.equipements} équipement(s)`);
  if (c.agents !== undefined) morceaux.push(`${c.agents} dossier(s) RH`);
  if (c.comptes !== undefined) morceaux.push(`${c.comptes} compte(s)`);
  return morceaux.join(" · ") || "—";
}

export function SauvegardesPage() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { logout, peut } = useAuth();
  // Sans ce droit (administrateurs de secteur) : créer et consulter seulement
  const gestion = peut("admin.sauvegardes");
  const parametres = peut("admin.parametres");
  const fichierRef = useRef<HTMLInputElement>(null);
  const importRef = useRef<HTMLInputElement>(null);
  const [cible, setCible] = useState<Cible | null>(null);
  const [saisie, setSaisie] = useState("");
  const [aSupprimer, setASupprimer] = useState<Sauvegarde | null>(null);
  const [importDetecte, setImportDetecte] = useState(false);
  const [rapport, setRapport] = useState<RapportImport | null>(null);

  const { data, isLoading, error } = useQuery({ queryKey: ["sauvegardes"], queryFn: sauvegardesApi.etat });
  const installation = useQuery({ queryKey: ["etat-installation"], queryFn: authApi.etatInstallation });

  const rafraichir = () => queryClient.invalidateQueries({ queryKey: ["sauvegardes"] });

  const creer = useMutation({
    mutationFn: sauvegardesApi.creer,
    onSuccess: async (s) => {
      await rafraichir();
      if (s.copie_externe === false) toast.erreur("Sauvegarde créée, mais la copie externe a échoué.");
      else toast.succes(`Sauvegarde créée et vérifiée (${formatTaille(s.taille)}).`);
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const supprimer = useMutation({
    mutationFn: (nom: string) => sauvegardesApi.supprimer(nom),
    onSuccess: async () => {
      await rafraichir();
      toast.succes("Sauvegarde supprimée.");
      setASupprimer(null);
    },
    onError: (e) => {
      toast.erreur(messageErreur(e));
      setASupprimer(null);
    },
  });

  const copier = useMutation({
    mutationFn: (nom: string) => sauvegardesApi.copierExterne(nom),
    onSuccess: async () => {
      await rafraichir();
      toast.succes("Copie externe faite et vérifiée.");
    },
    onError: async (e) => {
      await rafraichir();
      toast.erreur(messageErreur(e));
    },
  });

  const restaurer = useMutation({
    mutationFn: async (c: Cible) => {
      if (c.type === "sauvegarde") return sauvegardesApi.restaurer(c.sauvegarde.nom);
      return sauvegardesApi.restaurerFichier(c.fichier);
    },
    onSuccess: () => {
      // Toutes les sessions sont révoquées côté serveur : reconnexion obligatoire.
      logout("restauration");
      navigate("/login", { replace: true });
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const importer = useMutation({
    mutationFn: async (fichier: File | null) =>
      fichier ? sauvegardesApi.importerGtvStockFichier(fichier) : sauvegardesApi.importerGtvStock(),
    onSuccess: async (r) => {
      setImportDetecte(false);
      setRapport(r);
      await queryClient.invalidateQueries();
    },
    onError: (e) => {
      setImportDetecte(false);
      toast.erreur(messageErreur(e));
    },
  });

  const exporter = async (s: Sauvegarde) => {
    try {
      await telecharger(`/admin/sauvegardes/${encodeURIComponent(s.nom)}`, {}, s.nom);
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  const fermerRestauration = () => {
    if (restaurer.isPending) return;
    setCible(null);
    setSaisie("");
  };

  const copie = data?.copie_externe;
  const magasinVide = installation.data?.magasin_vide ?? false;

  return (
    <div>
      <EnTetePage
        titre="Sauvegardes"
        sousTitre="Les 4 bases (comptes, Magasin, Informatique, RH), les photos, les pièces jointes et les documents, dans une seule archive vérifiée."
        actions={
          <>
            <input
              ref={fichierRef}
              type="file"
              accept=".zip,application/zip"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) setCible({ type: "fichier", fichier: f });
                e.target.value = "";
              }}
            />
            {gestion && (
              <button type="button" className="btn-secondary" onClick={() => fichierRef.current?.click()}>
                <FileUp className="h-4 w-4" /> Restaurer depuis un fichier
              </button>
            )}
            <button type="button" className="btn-primary" onClick={() => creer.mutate()} disabled={creer.isPending}>
              <Save className="h-4 w-4" /> {creer.isPending ? "Sauvegarde…" : "Sauvegarder maintenant"}
            </button>
          </>
        }
      />

      {data?.alerte && (
        <div className="mb-4 flex gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800" role="alert">
          <AlertTriangle className="h-5 w-5 shrink-0" />
          <div>{data.alerte}</div>
        </div>
      )}

      {error && <MessageErreur message={messageErreur(error)} />}

      {data && (
        <div className="mb-4 grid gap-4 md:grid-cols-2">
          <div className="card p-4 text-sm">
            <h2 className="mb-2 font-semibold text-slate-800">Sauvegarde automatique</h2>
            <p>
              Dernière sauvegarde : <strong>{data.derniere ? formatDateHeure(data.derniere) : "aucune"}</strong>
            </p>
            <p>
              Dernière automatique :{" "}
              <strong>{data.derniere_auto ? formatDateHeure(data.derniere_auto) : "aucune"}</strong>
              {data.derniere_auto_ok === false && <span className="ml-1 text-red-600">(échec)</span>}
            </p>
            {data.derniere_auto_message && <p className="mt-1 text-xs text-slate-500">{data.derniere_auto_message}</p>}
            {parametres && (
              <p className="mt-2 text-xs text-slate-500">
                Fréquence et nombre d'archives conservées : <Link to="/admin/parametres" className="font-medium text-brand-700 hover:underline">Paramètres</Link>.
              </p>
            )}
          </div>
          <div className="card p-4 text-sm">
            <h2 className="mb-2 font-semibold text-slate-800">Copie sur un support externe</h2>
            {copie && copie.destination ? (
              <>
                <p className="break-all">
                  Destination : <strong>{copie.destination}</strong>
                </p>
                <p className="flex items-center gap-1.5">
                  {copie.ok === true && <CheckCircle2 className="h-4 w-4 text-emerald-600" />}
                  {copie.ok === false && <AlertTriangle className="h-4 w-4 text-red-600" />}
                  Dernière copie : {copie.date ? formatDateHeure(copie.date) : "aucune"}
                </p>
                {copie.message && (
                  <p className={`mt-1 text-xs ${copie.ok === false ? "text-red-600" : "text-slate-500"}`}>{copie.message}</p>
                )}
              </>
            ) : (
              <p className="text-amber-700">
                Aucune destination externe. Une sauvegarde restée sur ce poste ne protège pas contre une panne du
                disque.{" "}
                {parametres ? (
                  <>
                    Choisissez une clé USB ou un dossier réseau dans{" "}
                    <Link to="/admin/parametres" className="font-medium text-brand-700 hover:underline">Paramètres</Link>.
                  </>
                ) : (
                  "Demandez au Super Admin de configurer une clé USB ou un dossier réseau."
                )}
              </p>
            )}
          </div>
        </div>
      )}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.sauvegardes.length === 0 ? (
          <EtatVide
            icone={<DatabaseBackup className="h-10 w-10" />}
            titre="Aucune sauvegarde"
            description="La première sauvegarde automatique est faite peu après le démarrage de l'application."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Type</th>
                  <th>Contenu</th>
                  <th>Taille</th>
                  <th>Copie externe</th>
                  {gestion && <th />}
                </tr>
              </thead>
              <tbody>
                {data.sauvegardes.map((s) => (
                  <tr key={s.nom}>
                    <td>
                      <div className="font-medium">{formatDateHeure(s.date)}</div>
                      <div className="text-xs text-slate-400">{s.nom}</div>
                    </td>
                    <td>
                      {LIBELLES_TYPE[s.type]}
                      {s.version && <div className="text-xs text-slate-400">v{s.version}</div>}
                    </td>
                    <td className="text-xs">{resumeCompteurs(s.compteurs)}</td>
                    <td>{formatTaille(s.taille)}</td>
                    <td>
                      {s.copie_externe === true ? (
                        <span className="text-emerald-700">Oui</span>
                      ) : s.copie_externe === false ? (
                        <span className="text-red-600">Échec</span>
                      ) : (
                        <span className="text-slate-400">Non</span>
                      )}
                    </td>
                    {gestion && (
                      <td className="text-right">
                        <div className="flex justify-end gap-1.5">
                          <button type="button" className="btn-secondary btn-sm" onClick={() => exporter(s)} title="Télécharger l'archive">
                            <Download className="h-3.5 w-3.5" /> Télécharger
                          </button>
                          {copie?.destination && (
                            <button
                              type="button"
                              className="btn-secondary btn-sm"
                              onClick={() => copier.mutate(s.nom)}
                              disabled={copier.isPending}
                              title="Copier vers la destination externe"
                            >
                              <HardDriveUpload className="h-3.5 w-3.5" /> Copier
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn-secondary btn-sm"
                            onClick={() => setCible({ type: "sauvegarde", sauvegarde: s })}
                          >
                            <RotateCcw className="h-3.5 w-3.5" /> Restaurer
                          </button>
                          <button
                            type="button"
                            className="btn-ghost btn-sm text-red-600"
                            onClick={() => setASupprimer(s)}
                            aria-label={`Supprimer ${s.nom}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {gestion && magasinVide && (
        <div className="card mt-6 p-4 text-sm">
          <h2 className="mb-1 flex items-center gap-2 font-semibold text-slate-800">
            <PackageOpen className="h-4 w-4" /> Reprendre les données de GTV Stock 1.1.0
          </h2>
          <p className="mb-3 text-slate-600">
            La base Magasin est vide. Vous pouvez y importer le matériel, les emprunteurs, les mouvements et les comptes
            de GTV Stock. La source est seulement lue, jamais modifiée. Si un contrôle échoue, rien n'est installé.
          </p>
          <input
            ref={importRef}
            type="file"
            accept=".zip,application/zip"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) importer.mutate(f);
              e.target.value = "";
            }}
          />
          <div className="flex flex-wrap gap-2">
            {installation.data?.gtvstock_detecte && (
              <button type="button" className="btn-secondary" onClick={() => setImportDetecte(true)} disabled={importer.isPending}>
                <FolderInput className="h-4 w-4" /> Importer depuis {installation.data.gtvstock_detecte}
              </button>
            )}
            <button type="button" className="btn-secondary" onClick={() => importRef.current?.click()} disabled={importer.isPending}>
              <FileUp className="h-4 w-4" /> Importer une sauvegarde GTV Stock (.zip)
            </button>
          </div>
          {importer.isPending && <p className="mt-2 text-slate-500">Import et contrôles en cours…</p>}
        </div>
      )}

      <Modal
        ouvert={cible !== null}
        titre="Restaurer les données ?"
        onFermer={fermerRestauration}
        largeur="sm"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={fermerRestauration} disabled={restaurer.isPending}>
              Annuler
            </button>
            <button
              type="button"
              className="btn-danger"
              disabled={saisie.trim().toUpperCase() !== MOT_CONFIRMATION || restaurer.isPending || cible === null}
              onClick={() => cible && restaurer.mutate(cible)}
            >
              {restaurer.isPending ? "Restauration…" : "Restaurer"}
            </button>
          </>
        }
      >
        {cible && (
          <div className="space-y-3 text-sm text-slate-700">
            <div className="flex gap-3">
              <AlertTriangle className="h-6 w-6 shrink-0 text-red-500" />
              <p>
                Toutes les données actuelles (comptes, Magasin, Informatique, photos et pièces jointes) seront remplacées
                par celles de{" "}
                <strong>
                  {cible.type === "sauvegarde"
                    ? `la sauvegarde du ${formatDateHeure(cible.sauvegarde.date)}`
                    : `« ${cible.fichier.name} »`}
                </strong>
                .
              </p>
            </div>
            <p>
              L'état actuel est sauvegardé juste avant. L'archive est contrôlée avant d'être installée ; en cas de
              problème, rien n'est changé. Tous les utilisateurs devront se reconnecter.
            </p>
            <label className="label" htmlFor="confirmation-restauration">
              Tapez <strong>{MOT_CONFIRMATION}</strong> pour confirmer
            </label>
            <input
              id="confirmation-restauration"
              className="input"
              autoFocus
              value={saisie}
              onChange={(e) => setSaisie(e.target.value)}
              disabled={restaurer.isPending}
            />
          </div>
        )}
      </Modal>

      <ConfirmDialog
        ouvert={importDetecte}
        titre="Importer les données de GTV Stock ?"
        libelleConfirmer="Importer"
        enCours={importer.isPending}
        message={`Les données du dossier ${installation.data?.gtvstock_detecte ?? ""} seront copiées puis importées. Le dossier d'origine n'est pas modifié.`}
        onAnnuler={() => setImportDetecte(false)}
        onConfirmer={() => importer.mutate(null)}
      />

      <Modal
        ouvert={rapport !== null}
        titre={rapport?.ok ? "Import terminé" : "Import refusé"}
        onFermer={() => setRapport(null)}
        largeur="lg"
        pied={
          <button type="button" className="btn-primary" onClick={() => setRapport(null)}>
            Fermer
          </button>
        }
      >
        {rapport && <RapportImportVue rapport={rapport} />}
      </Modal>

      <ConfirmDialog
        ouvert={aSupprimer !== null}
        titre="Supprimer cette sauvegarde ?"
        danger
        libelleConfirmer="Supprimer"
        enCours={supprimer.isPending}
        message={
          aSupprimer
            ? `La sauvegarde du ${formatDateHeure(aSupprimer.date)} sera définitivement supprimée de ce poste. Une copie externe éventuelle n'est pas touchée.`
            : ""
        }
        onAnnuler={() => setASupprimer(null)}
        onConfirmer={() => aSupprimer && supprimer.mutate(aSupprimer.nom)}
      />
    </div>
  );
}
