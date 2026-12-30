import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil } from "lucide-react";
import { emprunteursApi, mouvementsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { photosEmprunteurs } from "@/api/photos";
import { useAuth } from "@/auth/AuthContext";
import { Statut } from "@/components/Badges";
import { Chargement, MessageErreur } from "@/components/Feedback";
import { FichePersonne, type ProfilPersonne } from "@/components/personne/FichePersonne";
import { RubriqueMateriel, type LigneMateriel } from "@/components/personne/Materiel";
import { Portrait } from "@/components/personne/Portrait";
import { formatDate } from "@/lib/format";
import type { Emprunteur, Mouvement } from "@/types";

export function PortraitEmprunteur({ e, className }: { e: Emprunteur; className?: string }) {
  return (
    <Portrait
      cle={["photo-emprunteur", e.id, e.photo]}
      charger={() => photosEmprunteurs.lire(e.id)}
      presente={e.photo !== null}
      nom={e.nom_complet}
      className={className}
    />
  );
}

function ligne(m: Mouvement): LigneMateriel {
  const retour = m.date_retour_prevue ? ` · retour prévu le ${formatDate(m.date_retour_prevue)}` : "";
  return {
    id: m.id,
    lien: `/magasin/materiels/${m.materiel_id}`,
    nom: `${m.materiel_reference} · ${m.materiel_designation}`,
    detail: m.en_cours
      ? `Sorti le ${formatDate(m.date_mouvement)}${retour}`
      : `Du ${formatDate(m.date_mouvement)} au ${formatDate(m.date_retour_effective)}`,
    marque: m.en_retard ? (
      <Statut ton="rouge" signale>
        En retard
      </Statut>
    ) : undefined,
  };
}

interface Props {
  emprunteurId: number;
  onFermer: () => void;
  onModifier: (e: Emprunteur) => void;
}

/** Fiche d'un emprunteur en fenêtre : profil à gauche, prêts de matériel à droite. */
export function FicheEmprunteur({ emprunteurId, onFermer, onModifier }: Props) {
  const { peut } = useAuth();
  const gestion = peut("magasin.emprunteurs");
  const queryClient = useQueryClient();
  const emprunteur = useQuery({
    queryKey: ["emprunteurs", "detail", emprunteurId],
    queryFn: () => emprunteursApi.detail(emprunteurId),
  });
  const prets = useQuery({
    queryKey: ["emprunteurs", "prets", emprunteurId],
    queryFn: () => mouvementsApi.lister({ emprunteur_id: emprunteurId, page_size: 500 }),
    refetchOnMount: "always",
  });

  const e = emprunteur.data;
  const profil: ProfilPersonne | null = e
    ? {
        vignette: (className) => <PortraitEmprunteur e={e} className={className} />,
        aUnePhoto: e.photo !== null,
        gestion,
        enregistrerPhoto: (fichier) => photosEmprunteurs.enregistrer(e.id, fichier),
        retirerPhoto: () => photosEmprunteurs.retirer(e.id),
        nom: e.nom_complet,
        sousTitre: e.service ?? "Service non renseigné",
        etat: e.actif ? undefined : <Statut ton="gris">Désactivé</Statut>,
        lignes: [
          ["Téléphone", e.telephone, true],
          ["E-mail", e.email, true],
        ],
        actions: gestion ? (
          <button type="button" className="btn-secondary btn-sm" onClick={() => onModifier(e)}>
            <Pencil className="h-4 w-4" /> Modifier
          </button>
        ) : undefined,
      }
    : null;

  const sorties = (prets.data?.items ?? []).filter((m) => m.type_mouvement === "SORTIE");
  return (
    <FichePersonne
      titre="Fiche emprunteur"
      onFermer={onFermer}
      erreur={emprunteur.error}
      profil={profil}
      actualiser={() => queryClient.invalidateQueries({ queryKey: ["emprunteurs"] })}
    >
      <section className="min-w-0 p-4 md:overflow-y-auto">
        {prets.error ? (
          <MessageErreur message={messageErreur(prets.error)} />
        ) : !prets.data ? (
          <Chargement />
        ) : (
          <>
            <RubriqueMateriel titre="Prêts en cours" vide="Aucun matériel emprunté en ce moment." lignes={sorties.filter((m) => m.en_cours).map(ligne)} />
            <RubriqueMateriel titre="Déjà rendu" vide="Aucun prêt terminé." lignes={sorties.filter((m) => !m.en_cours).map(ligne)} />
          </>
        )}
      </section>
    </FichePersonne>
  );
}
