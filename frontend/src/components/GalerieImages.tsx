import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Camera, ChevronLeft, ChevronRight, ImagePlus, Trash2 } from "lucide-react";
import { imagesApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { EtatVide, Spinner } from "@/components/Feedback";
import { ImageMateriel } from "@/components/ImageMateriel";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { formatDateHeure } from "@/lib/format";
import { ACCEPT_IMAGES, erreurFichierImage, NB_MAX_IMAGES, tailleLisible } from "@/lib/images";

interface Props {
  materielId: number;
  reference: string;
  modifiable: boolean;
}

/** Photos d'un matériel : vignettes, agrandissement, ajout et suppression. */
export function GalerieImages({ materielId, reference, modifiable }: Props) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const champ = useRef<HTMLInputElement>(null);
  const [index, setIndex] = useState<number | null>(null);
  const [aSupprimer, setASupprimer] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);

  const cle = ["images", materielId];
  const { data: images = [], isLoading } = useQuery({
    queryKey: cle,
    queryFn: () => imagesApi.lister(materielId),
  });

  const suppression = useMutation({
    mutationFn: (nom: string) => imagesApi.supprimer(materielId, nom),
    onSuccess: async () => {
      toast.succes("Photo supprimée.");
      setASupprimer(null);
      setIndex(null);
      await queryClient.invalidateQueries({ queryKey: cle });
    },
    onError: (e) => {
      toast.erreur(messageErreur(e));
      setASupprimer(null);
    },
  });

  const ajouter = async (liste: FileList | null) => {
    if (!liste || liste.length === 0) return;
    const fichiers = Array.from(liste);
    if (champ.current) champ.current.value = "";
    const places = NB_MAX_IMAGES - images.length;
    if (fichiers.length > places) toast.erreur(`${NB_MAX_IMAGES} images maximum par matériel.`);
    setEnvoi(true);
    let ok = 0;
    for (const f of fichiers.slice(0, Math.max(0, places))) {
      const erreur = erreurFichierImage(f);
      if (erreur) {
        toast.erreur(erreur);
        continue;
      }
      try {
        await imagesApi.envoyer(materielId, f);
        ok += 1;
      } catch (e) {
        toast.erreur(`« ${f.name} » : ${messageErreur(e)}`);
      }
    }
    setEnvoi(false);
    if (ok) toast.succes(`${ok} photo(s) ajoutée(s).`);
    await queryClient.invalidateQueries({ queryKey: cle });
  };

  const courante = index !== null ? images[index] : undefined;
  const plein = images.length >= NB_MAX_IMAGES;

  return (
    <div className="card overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
        <h2 className="flex items-center gap-2 font-semibold text-brand-900">
          <Camera className="h-4 w-4" /> Photos ({images.length})
        </h2>
        {modifiable && (
          <>
            <button
              type="button"
              className="btn-secondary btn-sm"
              disabled={envoi || plein}
              title={plein ? `${NB_MAX_IMAGES} images maximum` : undefined}
              onClick={() => champ.current?.click()}
            >
              {envoi ? <Spinner className="h-4 w-4" /> : <ImagePlus className="h-4 w-4" />}
              {envoi ? "Envoi…" : "Ajouter des photos"}
            </button>
            <input
              ref={champ}
              type="file"
              accept={ACCEPT_IMAGES}
              multiple
              className="hidden"
              onChange={(e) => void ajouter(e.target.files)}
            />
          </>
        )}
      </div>

      {isLoading ? (
        <div className="flex justify-center py-8">
          <Spinner />
        </div>
      ) : images.length === 0 ? (
        <EtatVide
          icone={<Camera className="h-10 w-10" />}
          titre="Aucune photo"
          description={modifiable ? "Ajoutez des photos pour identifier facilement ce matériel." : undefined}
        />
      ) : (
        <ul className="grid grid-cols-3 gap-3 p-4 sm:grid-cols-4 lg:grid-cols-6">
          {images.map((img, i) => (
            <li key={img.nom}>
              <button
                type="button"
                onClick={() => setIndex(i)}
                className="block w-full overflow-hidden rounded-lg border border-slate-200 hover:ring-2 hover:ring-brand-300"
              >
                <ImageMateriel materielId={materielId} nom={img.nom} alt={`${reference}, photo ${i + 1}`} className="aspect-square w-full object-cover" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <Modal
        ouvert={courante !== undefined}
        titre={`${reference}, photo ${(index ?? 0) + 1} / ${images.length}`}
        onFermer={() => setIndex(null)}
        largeur="lg"
        pied={
          courante && (
            <div className="flex w-full items-center justify-between">
              <span className="text-xs text-slate-400">
                {tailleLisible(courante.taille)}, ajoutée le {formatDateHeure(courante.ajoute_le)}
              </span>
              <div className="flex gap-2">
                {modifiable && (
                  <button type="button" className="btn-secondary text-red-600" onClick={() => setASupprimer(courante.nom)}>
                    <Trash2 className="h-4 w-4" /> Supprimer
                  </button>
                )}
                <button type="button" className="btn-secondary" disabled={index === 0} onClick={() => setIndex((i) => (i ?? 1) - 1)}>
                  <ChevronLeft className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={index === images.length - 1}
                  onClick={() => setIndex((i) => (i ?? 0) + 1)}
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )
        }
      >
        {courante && (
          <ImageMateriel materielId={materielId} nom={courante.nom} alt={reference} className="mx-auto max-h-[65vh] w-auto rounded-lg object-contain" />
        )}
      </Modal>

      <ConfirmDialog
        ouvert={aSupprimer !== null}
        titre="Supprimer cette photo ?"
        danger
        libelleConfirmer="Supprimer"
        enCours={suppression.isPending}
        message="La photo sera supprimée définitivement."
        onAnnuler={() => setASupprimer(null)}
        onConfirmer={() => aSupprimer && suppression.mutate(aSupprimer)}
      />
    </div>
  );
}
