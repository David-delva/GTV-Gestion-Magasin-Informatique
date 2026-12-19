import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { imagesApi, materielsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { EnTetePage } from "@/components/Feedback";
import { MaterielForm } from "@/components/MaterielForm";
import { SelecteurImages } from "@/components/SelecteurImages";
import { useToast } from "@/components/Toast";

export function MaterielNouveauPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [photos, setPhotos] = useState<File[]>([]);

  return (
    <div className="mx-auto max-w-3xl">
      <EnTetePage titre="Nouveau matériel" sousTitre="Les champs marqués * sont obligatoires." />
      <div className="card p-6">
        <MaterielForm
          libelleValider={photos.length ? `Créer le matériel (${photos.length} photo${photos.length > 1 ? "s" : ""})` : "Créer le matériel"}
          onAnnuler={() => navigate("/magasin/materiels")}
          extra={
            <div>
              <span className="label">Photos</span>
              <SelecteurImages fichiers={photos} onChange={setPhotos} />
            </div>
          }
          onValider={async (payload) => {
            let m;
            try {
              m = await materielsApi.creer(payload);
            } catch (e) {
              toast.erreur(messageErreur(e));
              return;
            }
            // Envoi des photos une par une : un échec n'annule pas la création du matériel
            let echecs = 0;
            for (const f of photos) {
              try {
                await imagesApi.envoyer(m.id, f);
              } catch (e) {
                echecs += 1;
                toast.erreur(`Photo « ${f.name} » non enregistrée : ${messageErreur(e)}`);
              }
            }
            await Promise.all(
              [["materiels"], ["categories"], ["dashboard"], ["prochaine-reference"]].map((k) => queryClient.invalidateQueries({ queryKey: k })),
            );
            const nbPhotos = photos.length - echecs;
            toast.succes(
              nbPhotos > 0
                ? `Matériel « ${m.reference} » créé avec ${nbPhotos} photo(s). Code-barre ${m.code_barre ?? "—"}.`
                : `Matériel « ${m.reference} » créé. Code-barre ${m.code_barre ?? "—"}.`,
            );
            // Ouvre directement l'impression de l'étiquette code-barre
            navigate(`/magasin/materiels/${m.id}?etiquette=1`, { replace: true });
          }}
        />
      </div>
    </div>
  );
}
