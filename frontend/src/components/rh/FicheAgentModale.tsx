import { useEffect, useRef, useState, type DragEvent as GlisserDeposer } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Download,
  Eye,
  File as FichierIcone,
  FileImage,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  Loader2,
  Pencil,
  Trash2,
  Upload,
} from "lucide-react";
import { documentsApi, personnelApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Statut } from "@/components/Badges";
import { Chargement, MessageErreur } from "@/components/Feedback";
import { useTelechargement } from "@/components/informatique/communs";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { formatDate, formatTaille } from "@/lib/format";
import type { DocumentOut } from "@/types";
import { AgentForm } from "./AgentForm";
import { BadgeDocument, LIBELLES_CATEGORIE, LIBELLES_STATUT_AGENT, options, useActualiserRh, type CategorieDocument } from "./communs";
import { ACCEPTE, TAILLE_MAX } from "./Documents";
import { FichePersonne, type ProfilPersonne } from "@/components/personne/FichePersonne";
import { useUrlObjet } from "@/components/personne/Portrait";
import { PhotoAgent } from "./PhotoAgent";

const urlFichier = (d: DocumentOut) => `/rh/documents/${d.id}/fichier`;

const apercuPossible = (d: DocumentOut) =>
  d.type_mime === "application/pdf" || d.type_mime.startsWith("image/") || d.type_mime.startsWith("text/");

/** Icône selon le type réel du fichier (contrôlé par le serveur). */
function IconeFichier({ type }: { type: string }) {
  const [Icone, teinte, libelle] =
    type === "application/pdf"
      ? [FileText, "bg-red-50 text-red-600", "PDF"]
      : type.includes("word")
        ? [FileText, "bg-brand-50 text-brand-700", "Word"]
        : type.startsWith("image/")
          ? [FileImage, "bg-emerald-50 text-emerald-700", "Image"]
          : type.includes("sheet")
            ? [FileSpreadsheet, "bg-slate-100 text-slate-600", "Excel"]
            : [FichierIcone, "bg-slate-100 text-slate-600", "Texte"];
  return (
    <span className={`flex h-10 w-10 shrink-0 flex-col items-center justify-center rounded-lg ${teinte}`}>
      <Icone className="h-4 w-4" aria-hidden />
      <span className="text-[0.6rem] font-bold uppercase leading-tight">{libelle}</span>
    </span>
  );
}

interface PiecesProps {
  agentId: number;
  gestion: boolean;
  onVoir: (d: DocumentOut) => void;
  onSupprimer: (d: DocumentOut) => void;
}

/** Colonne de droite : ajout (bouton ou glisser-déposer) et liste des documents de l'agent. */
function Pieces({ agentId, gestion, onVoir, onSupprimer }: PiecesProps) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const champ = useRef<HTMLInputElement>(null);
  const [categorie, setCategorie] = useState<CategorieDocument>("autre");
  const [survol, setSurvol] = useState(false);
  const [envoi, setEnvoi] = useState<string | null>(null);
  const { enCours, lancer } = useTelechargement();
  const documents = useQuery({
    queryKey: ["rh", "agent", agentId, "documents"],
    queryFn: () => documentsApi.lister({ agent_id: agentId, page_size: 200 }),
  });

  // Un envoi à la fois ; les fichiers déposés pendant ce temps attendent leur tour
  const attente = useRef<{ fichier: File; categorie: CategorieDocument }[]>([]);
  const occupe = useRef(false);
  const ajouter = async (fichiers: File[]) => {
    attente.current.push(...fichiers.map((fichier) => ({ fichier, categorie })));
    if (occupe.current) return;
    occupe.current = true;
    let ajoutes = 0;
    for (let suivant = attente.current.shift(); suivant; suivant = attente.current.shift()) {
      const { fichier } = suivant;
      const reste = attente.current.length;
      setEnvoi(`Envoi de ${fichier.name}${reste > 0 ? ` (encore ${reste})` : ""}…`);
      if (fichier.size > TAILLE_MAX) {
        toast.erreur(`${fichier.name} : fichier trop volumineux (10 Mo maximum).`);
        continue;
      }
      try {
        await documentsApi.ajouter(agentId, { fichier, categorie: suivant.categorie, titre: null, date_expiration: null });
        ajoutes += 1;
        await actualiser();
      } catch (e) {
        toast.erreur(`${fichier.name} : ${messageErreur(e)}`);
      }
    }
    occupe.current = false;
    setEnvoi(null);
    if (ajoutes > 0) toast.succes(ajoutes === 1 ? "Document ajouté au dossier." : `${ajoutes} documents ajoutés au dossier.`);
  };

  const depot = gestion
    ? {
        onDragOver: (e: GlisserDeposer) => {
          e.preventDefault();
          setSurvol(true);
        },
        onDragLeave: (e: GlisserDeposer<HTMLElement>) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setSurvol(false);
        },
        onDrop: (e: GlisserDeposer) => {
          e.preventDefault();
          setSurvol(false);
          void ajouter([...e.dataTransfer.files]);
        },
      }
    : {};
  const liste = documents.data?.items ?? [];

  return (
    <section className="min-w-0 p-4 md:overflow-y-auto" {...depot}>
      <h3 className="text-base font-semibold text-brand-900">
        Documents{documents.data ? ` (${documents.data.total})` : ""}
      </h3>

      {gestion && (
        <div className={`mt-3 rounded-xl border-2 border-dashed p-4 text-center ${survol ? "border-brand-500 bg-brand-50" : "border-slate-300"}`}>
          <Upload className="mx-auto h-6 w-6 text-slate-400" aria-hidden />
          <p className="mt-1 text-sm text-slate-600">{envoi ?? "Glissez vos fichiers ici"}</p>
          <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
            <select className="input w-44" aria-label="Catégorie des fichiers ajoutés" value={categorie} onChange={(e) => setCategorie(e.target.value as CategorieDocument)}>
              {options(LIBELLES_CATEGORIE)}
            </select>
            <button type="button" className="btn-primary" onClick={() => champ.current?.click()}>
              {envoi !== null ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
              Ajouter un document
            </button>
          </div>
          <input
            ref={champ}
            type="file"
            multiple
            accept={ACCEPTE}
            className="hidden"
            aria-label="Fichiers à ajouter"
            onChange={(e) => {
              const fichiers = [...(e.target.files ?? [])];
              e.target.value = "";
              void ajouter(fichiers);
            }}
          />
          <p className="mt-2 text-xs text-slate-500">PDF, Word, Excel, image ou texte. 10 Mo par fichier.</p>
        </div>
      )}

      {documents.error ? (
        <MessageErreur message={messageErreur(documents.error)} />
      ) : !documents.data ? (
        <Chargement />
      ) : liste.length === 0 ? (
        <p className="py-8 text-center text-sm text-slate-500">Aucun document dans ce dossier.</p>
      ) : (
        <ul className="mt-2 divide-y divide-slate-100">
          {liste.map((d) => (
            <li key={d.id} className="flex items-center gap-3 py-2.5">
              <IconeFichier type={d.type_mime} />
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium text-slate-800" title={d.nom_original}>{d.nom_original}</div>
                <div className="truncate text-xs text-slate-500">
                  {LIBELLES_CATEGORIE[d.categorie]} · {formatTaille(d.taille)} · ajouté le {formatDate(d.ajoute_le)}
                  {d.titre !== d.nom_original && ` · ${d.titre}`}
                </div>
                {(d.etat === "expire" || d.etat === "echeance") && <BadgeDocument etat={d.etat} jours={d.jours_restants} />}
              </div>
              <div className="flex shrink-0 gap-1">
                {apercuPossible(d) && (
                  <button type="button" className="btn-secondary btn-sm" title="Voir" aria-label={`Voir ${d.nom_original}`} onClick={() => onVoir(d)}>
                    <Eye className="h-4 w-4" /> <span className="hidden lg:inline">Voir</span>
                  </button>
                )}
                <button type="button" className="btn-secondary btn-sm" title="Télécharger" aria-label={`Télécharger ${d.nom_original}`} disabled={enCours !== null} onClick={() => lancer(urlFichier(d), {}, d.nom_original)}>
                  {enCours === urlFichier(d) ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                </button>
                {gestion && (
                  <button type="button" className="btn-ghost btn-sm text-red-600" title="Supprimer" aria-label={`Supprimer ${d.nom_original}`} onClick={() => onSupprimer(d)}>
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Apercu({ doc, onFermer }: { doc: DocumentOut; onFermer: () => void }) {
  const { enCours, lancer } = useTelechargement();
  const contenu = useQuery({
    queryKey: ["apercu-document", doc.id],
    queryFn: () => documentsApi.contenu(doc.id),
    staleTime: Infinity,
    gcTime: 0,
  });
  const url = useUrlObjet(contenu.data);
  return (
    <Modal
      ouvert
      titre={doc.nom_original}
      onFermer={onFermer}
      largeur="lg"
      pied={
        <button type="button" className="btn-secondary" disabled={enCours !== null} onClick={() => lancer(urlFichier(doc), {}, doc.nom_original)}>
          <Download className="h-4 w-4" /> Télécharger
        </button>
      }
    >
      {contenu.error ? (
        <MessageErreur message="Aperçu impossible : le fichier n'a pas pu être lu." />
      ) : !url ? (
        <Chargement />
      ) : doc.type_mime.startsWith("image/") ? (
        <img src={url} alt={doc.titre} className="mx-auto max-h-[65vh] rounded-lg object-contain" />
      ) : (
        <iframe src={url} title={doc.titre} className="h-[65vh] w-full rounded-lg border border-slate-200" />
      )}
    </Modal>
  );
}

/** Fiche d'un agent en fenêtre : profil à gauche, documents à droite. */
export function FicheAgentModale({ agentId, onFermer }: { agentId: number; onFermer: () => void }) {
  const { peut } = useAuth();
  const gestion = peut("rh.gestion");
  const toast = useToast();
  const actualiser = useActualiserRh();
  const [modification, setModification] = useState(false);
  const [apercu, setApercu] = useState<DocumentOut | null>(null);
  const [aSupprimer, setASupprimer] = useState<DocumentOut | null>(null);
  const agent = useQuery({ queryKey: ["rh", "agent", agentId], queryFn: () => personnelApi.detail(agentId) });

  // Un fichier lâché à côté de la zone de dépôt ne doit pas remplacer l'application par ce fichier
  useEffect(() => {
    const bloquer = (e: DragEvent) => e.preventDefault();
    window.addEventListener("dragover", bloquer);
    window.addEventListener("drop", bloquer);
    return () => {
      window.removeEventListener("dragover", bloquer);
      window.removeEventListener("drop", bloquer);
    };
  }, []);

  const supprimer = useMutation({
    mutationFn: (d: DocumentOut) => documentsApi.corbeille(d.id),
    onSuccess: () => toast.succes("Document mis à la corbeille."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: async () => {
      setASupprimer(null);
      await actualiser();
    },
  });

  const a = agent.data;
  const profil: ProfilPersonne | null = a
    ? {
        vignette: (className) => <PhotoAgent agentId={a.id} photo={a.photo} nom={a.nom_complet} className={className} />,
        aUnePhoto: a.photo !== null,
        gestion,
        enregistrerPhoto: (fichier) => personnelApi.enregistrerPhoto(a.id, fichier),
        retirerPhoto: () => personnelApi.retirerPhoto(a.id),
        nom: a.nom_complet,
        sousTitre: a.poste_nom ?? "Fonction non renseignée",
        etat: a.actif ? undefined : <Statut ton="gris">Sorti des effectifs le {formatDate(a.date_sortie)}</Statut>,
        lignes: [
          ["Matricule", a.matricule, false],
          ["Statut", LIBELLES_STATUT_AGENT[a.statut], false],
          ["Service / direction", a.service_nom, true],
          ["Téléphone", a.telephone, false],
          ["Date d'entrée", a.date_embauche && formatDate(a.date_embauche), false],
          ["E-mail", a.email, true],
        ],
        actions: (
          <>
            {gestion && (
              <button type="button" className="btn-secondary btn-sm" onClick={() => setModification(true)}>
                <Pencil className="h-4 w-4" /> Modifier
              </button>
            )}
            <Link to={`/rh/personnel/${a.id}`} className="btn-ghost btn-sm">
              <FolderOpen className="h-4 w-4" /> Dossier complet
            </Link>
          </>
        ),
      }
    : null;

  return (
    <>
      <FichePersonne titre="Fiche agent" onFermer={onFermer} erreur={agent.error} profil={profil} actualiser={actualiser}>
        <Pieces agentId={agentId} gestion={gestion} onVoir={setApercu} onSupprimer={setASupprimer} />
      </FichePersonne>

      {modification && a && <AgentForm cible={a} onFermer={() => setModification(false)} />}
      {apercu && <Apercu doc={apercu} onFermer={() => setApercu(null)} />}
      <ConfirmDialog
        ouvert={aSupprimer !== null}
        titre="Supprimer ce document ?"
        danger
        libelleConfirmer="Supprimer"
        enCours={supprimer.isPending}
        message={aSupprimer ? `« ${aSupprimer.nom_original} » va à la corbeille. L'administrateur RH peut le restaurer.` : ""}
        onAnnuler={() => setASupprimer(null)}
        onConfirmer={() => aSupprimer && supprimer.mutate(aSupprimer)}
      />
    </>
  );
}
