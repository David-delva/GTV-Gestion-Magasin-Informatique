import { useRef, useState, type ReactNode } from "react";
import { useMutation } from "@tanstack/react-query";
import { Camera, Loader2, Trash2 } from "lucide-react";
import { messageErreur } from "@/api/client";
import { Chargement, MessageErreur } from "@/components/Feedback";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";

export interface ProfilPersonne {
  /** La photo, ou les initiales, à la taille voulue par `className` */
  vignette: (className: string) => ReactNode;
  aUnePhoto: boolean;
  gestion: boolean;
  enregistrerPhoto: (fichier: File) => Promise<unknown>;
  retirerPhoto: () => Promise<unknown>;
  nom: string;
  sousTitre: string;
  etat?: ReactNode;
  /** [libellé, valeur, occupe toute la largeur] */
  lignes: [string, string | null | undefined, boolean][];
  actions?: ReactNode;
}

interface Props {
  titre: string;
  onFermer: () => void;
  erreur: unknown;
  /** Absent tant que la fiche n'est pas chargée */
  profil: ProfilPersonne | null;
  /** Relit les listes et la fiche après un changement de photo */
  actualiser: () => Promise<unknown>;
  /** Colonne de droite */
  children: ReactNode;
}

/** Fiche d'une personne en fenêtre : photo et informations à gauche, son dossier à droite. */
export function FichePersonne({ titre, onFermer, erreur, profil, actualiser, children }: Props) {
  const toast = useToast();
  const champ = useRef<HTMLInputElement>(null);
  const [retrait, setRetrait] = useState(false);
  const enregistrer = useMutation({
    mutationFn: async (fichier: File) => {
      await profil?.enregistrerPhoto(fichier);
    },
    onSuccess: async () => {
      toast.succes("Photo enregistrée.");
      await actualiser();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });
  const retirer = useMutation({
    mutationFn: async () => {
      await profil?.retirerPhoto();
    },
    onSuccess: () => toast.succes("Photo retirée."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: async () => {
      setRetrait(false);
      await actualiser();
    },
  });

  return (
    <>
      <Modal
        ouvert
        titre={titre}
        onFermer={onFermer}
        largeur="xl"
        corps="min-h-0 overflow-y-auto md:grid md:grid-cols-[17rem_minmax(0,1fr)] md:grid-rows-[minmax(0,1fr)] md:overflow-hidden"
      >
        {profil ? (
          <>
            <aside className="border-b border-slate-200 p-4 md:overflow-y-auto md:border-b-0 md:border-r">
              {profil.vignette("mx-auto aspect-[4/5] h-[clamp(11rem,32vh,18rem)] rounded-xl text-4xl")}
              {profil.gestion && (
                <div className="mt-2 flex justify-center gap-1">
                  <input
                    ref={champ}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="hidden"
                    aria-label="Fichier de la photo"
                    onChange={(e) => {
                      const fichier = e.target.files?.[0];
                      e.target.value = "";
                      if (fichier) enregistrer.mutate(fichier);
                    }}
                  />
                  <button type="button" className="btn-secondary btn-sm" disabled={enregistrer.isPending} onClick={() => champ.current?.click()}>
                    {enregistrer.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Camera className="h-4 w-4" />}
                    {profil.aUnePhoto ? "Changer la photo" : "Ajouter une photo"}
                  </button>
                  {profil.aUnePhoto && (
                    <button type="button" className="btn-ghost btn-sm text-red-600" title="Retirer la photo" aria-label="Retirer la photo" onClick={() => setRetrait(true)}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              )}

              <div className="mt-3 text-center">
                <h3 className="break-words text-lg font-bold leading-snug text-brand-900">{profil.nom}</h3>
                <p className="text-sm text-slate-600">{profil.sousTitre}</p>
                {profil.etat && <div className="mt-1">{profil.etat}</div>}
              </div>

              <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 border-y border-slate-100 py-2 text-sm">
                {profil.lignes.map(([libelle, valeur, large]) => (
                  <div key={libelle} className={`min-w-0 ${large ? "col-span-2" : ""}`}>
                    <dt className="text-xs text-slate-500">{libelle}</dt>
                    <dd className={`break-words ${valeur ? "font-medium text-slate-800" : "text-slate-400"}`}>{valeur || "—"}</dd>
                  </div>
                ))}
              </dl>

              {profil.actions && <div className="mt-3 flex flex-wrap justify-center gap-2">{profil.actions}</div>}
            </aside>
            {children}
          </>
        ) : (
          <div className="p-4 md:col-span-2">{erreur ? <MessageErreur message={messageErreur(erreur)} /> : <Chargement />}</div>
        )}
      </Modal>
      <ConfirmDialog
        ouvert={retrait}
        titre="Retirer la photo ?"
        danger
        libelleConfirmer="Retirer"
        enCours={retirer.isPending}
        message="La photo est effacée définitivement. Vous pourrez en ajouter une autre."
        onAnnuler={() => setRetrait(false)}
        onConfirmer={() => retirer.mutate()}
      />
    </>
  );
}
