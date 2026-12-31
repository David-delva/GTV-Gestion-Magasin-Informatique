import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Pencil, Printer } from "lucide-react";
import { affectationsApi, agentsApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { photosAgentsInfo } from "@/api/photos";
import { useAuth } from "@/auth/AuthContext";
import { Statut } from "@/components/Badges";
import { Chargement, MessageErreur } from "@/components/Feedback";
import { useTelechargement } from "@/components/informatique/communs";
import { FichePersonne, type ProfilPersonne } from "@/components/personne/FichePersonne";
import { RubriqueMateriel, type LigneMateriel } from "@/components/personne/Materiel";
import { Portrait } from "@/components/personne/Portrait";
import { formatDate } from "@/lib/format";
import type { Affectation, Agent } from "@/types";

export function PortraitAgentInfo({ a, className }: { a: Agent; className?: string }) {
  return (
    <Portrait
      cle={["photo-agent-info", a.id, a.photo]}
      charger={() => photosAgentsInfo.lire(a.id)}
      presente={a.photo !== null}
      nom={a.nom_complet}
      className={className}
    />
  );
}

/** Fichier PDF « fiche d'affectation » d'un agent, à imprimer et faire signer. */
export function fichierFicheAffectation(a: Agent): [string, string] {
  return [`/informatique/agents/${a.id}/fiche.pdf`, `fiche_affectation_${a.nom_complet.replace(/[^\p{L}\p{N}-]+/gu, "_")}.pdf`];
}

function ligne(x: Affectation): LigneMateriel {
  const nature = x.type === "pret" ? "Prêt" : "Affectation";
  const retour = x.date_retour_prevue ? ` · retour prévu le ${formatDate(x.date_retour_prevue)}` : "";
  return {
    id: x.id,
    lien: `/informatique/equipements/${x.equipement_id}`,
    nom: `${x.equipement_identifiant} · ${x.equipement_designation}`,
    detail: x.en_cours
      ? `${nature} depuis le ${formatDate(x.date_debut)}${retour}`
      : `${nature} du ${formatDate(x.date_debut)} au ${formatDate(x.date_fin)}`,
    marque: x.en_retard ? (
      <Statut ton="rouge" signale>
        En retard
      </Statut>
    ) : undefined,
  };
}

interface Props {
  agentId: number;
  onFermer: () => void;
  onModifier: (a: Agent) => void;
}

/** Fiche d'un agent en fenêtre : profil à gauche, matériel informatique à droite. */
export function FicheAgentInfo({ agentId, onFermer, onModifier }: Props) {
  const { peut } = useAuth();
  const gestion = peut("informatique.gestion");
  const queryClient = useQueryClient();
  const { enCours, lancer } = useTelechargement();
  const agent = useQuery({ queryKey: ["info-agents", "detail", agentId], queryFn: () => agentsApi.detail(agentId) });
  const materiel = useQuery({
    queryKey: ["info-agents", "materiel", agentId],
    queryFn: () => affectationsApi.lister({ agent_id: agentId, page_size: 500 }),
    refetchOnMount: "always",
  });

  const a = agent.data;
  const profil: ProfilPersonne | null = a
    ? {
        vignette: (className) => <PortraitAgentInfo a={a} className={className} />,
        aUnePhoto: a.photo !== null,
        gestion,
        enregistrerPhoto: (fichier) => photosAgentsInfo.enregistrer(a.id, fichier),
        retirerPhoto: () => photosAgentsInfo.retirer(a.id),
        nom: a.nom_complet,
        sousTitre: a.fonction ?? "Fonction non renseignée",
        etat: a.actif ? undefined : <Statut ton="gris">Désactivé</Statut>,
        lignes: [
          ["Matricule", a.matricule, false],
          ["Bureau", a.bureau, false],
          ["Service", a.service, true],
          ["Téléphone", a.telephone, true],
          ["E-mail", a.email, true],
        ],
        actions: (
          <>
            {gestion && (
              <button type="button" className="btn-secondary btn-sm" onClick={() => onModifier(a)}>
                <Pencil className="h-4 w-4" /> Modifier
              </button>
            )}
            {peut("informatique.exports") && (
              <button type="button" className="btn-ghost btn-sm" disabled={enCours !== null} onClick={() => lancer(fichierFicheAffectation(a)[0], {}, fichierFicheAffectation(a)[1])}>
                {enCours ? <Loader2 className="h-4 w-4 animate-spin" /> : <Printer className="h-4 w-4" />} Fiche d'affectation
              </button>
            )}
          </>
        ),
      }
    : null;

  const lignes = materiel.data?.items ?? [];
  return (
    <FichePersonne
      titre="Fiche agent"
      onFermer={onFermer}
      erreur={agent.error}
      profil={profil}
      actualiser={() => queryClient.invalidateQueries({ queryKey: ["info-agents"] })}
    >
      <section className="min-w-0 p-4 md:overflow-y-auto">
        {materiel.error ? (
          <MessageErreur message={messageErreur(materiel.error)} />
        ) : !materiel.data ? (
          <Chargement />
        ) : (
          <>
            <RubriqueMateriel titre="Matériel détenu" vide="Aucun équipement en ce moment." lignes={lignes.filter((x) => x.en_cours).map(ligne)} />
            <RubriqueMateriel titre="Déjà rendu" vide="Aucun équipement rendu." lignes={lignes.filter((x) => !x.en_cours).map(ligne)} />
          </>
        )}
      </section>
    </FichePersonne>
  );
}
