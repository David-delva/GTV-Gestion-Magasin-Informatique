import type { ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  DatabaseBackup,
  Info,
  KeyRound,
  Laptop,
  Lock,
  Package,
  Users,
} from "lucide-react";
import { supervisionApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BoutonToutExporter } from "@/components/BoutonsExport";
import { Bandeau, Carte, EnteteRangee } from "@/components/Carte";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { Panneau, PanneauVide } from "@/components/Panneau";
import { useToast } from "@/components/Toast";
import { formatDateHeure } from "@/lib/format";
import type { AlerteOut } from "@/types";

const STYLES_ALERTE: Record<AlerteOut["niveau"], string> = {
  critique: "text-direct-600",
  attention: "text-amber-600",
  info: "text-brand-600",
};

const SECTEURS_ALERTE: Record<AlerteOut["secteur"], string> = {
  magasin: "Magasin",
  informatique: "Informatique",
  rh: "Ressources humaines",
  securite: "Sécurité",
  sauvegarde: "Sauvegarde",
};

/** Vue d'ensemble du Super Admin : Magasin, Informatique, sécurité et sauvegardes. */
export function TableauBordGeneralPage() {
  const { acces, peut } = useAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["tableau-bord-general"],
    queryFn: supervisionApi.tableauBord,
    refetchInterval: 60_000,
  });

  const acquitter = useMutation({
    mutationFn: supervisionApi.acquitterHorloge,
    onSuccess: async () => {
      toast.succes("Alerte d'horloge acquittée.");
      await queryClient.invalidateQueries({ queryKey: ["tableau-bord-general"] });
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  if (isLoading) return <Chargement />;
  if (error || !data) return <MessageErreur message={messageErreur(error)} />;

  const { magasin, informatique, securite, sauvegardes } = data;
  const lienMagasin = (chemin: string) => (acces.magasin ? chemin : undefined);
  const lienInfo = (chemin: string) => (acces.informatique ? chemin : undefined);

  const ordre: Record<AlerteOut["niveau"], number> = { critique: 0, attention: 1, info: 2 };
  const alertes = [...data.alertes].sort((a, b) => ordre[a.niveau] - ordre[b.niveau]);
  const critiques = alertes.filter((a) => a.niveau === "critique").length;

  return (
    <div className="flex flex-col gap-4 tb:h-full tb:min-h-0">
      <EnTetePage
        compact
        titre="Tableau de bord général"
        sousTitre="Magasin, parc informatique, sécurité et sauvegardes."
        actions={
          (peut("magasin.exports") || peut("informatique.exports")) && (
            <BoutonToutExporter url="/admin/exports/archive.zip" nom="export_gtv_gestion.zip" libelle="Tout exporter (ZIP)" />
          )
        }
      />

      <Bandeau className="grid-cols-2 sm:grid-cols-4 lg:grid-cols-[9rem_repeat(4,minmax(0,1fr))]">
        <EnteteRangee titre="Magasin" icone={<Package />} />
        <Carte titre="Matériels" valeur={magasin.total} sous="au catalogue" lien={lienMagasin("/magasin/materiels")} />
        <Carte titre="Disponibles" valeur={magasin.disponibles} sous="prêts à sortir" />
        <Carte titre="En prêt" valeur={magasin.en_pret} sous={`${magasin.sorties_jour} sortie(s) aujourd'hui`} lien={lienMagasin("/magasin/mouvements")} />
        <Carte titre="Retards" valeur={magasin.retards} sous={magasin.retards > 0 ? "à relancer" : "rien à relancer"} alerte={magasin.retards > 0} lien={lienMagasin("/magasin/mouvements?statut=en_retard")} />
        <EnteteRangee titre="Informatique" icone={<Laptop />} />
        <Carte titre="Parc" valeur={informatique.total} sous={`${informatique.en_service} en service, ${informatique.en_stock} en stock, ${informatique.en_pret} en prêt`} lien={lienInfo("/informatique/equipements")} />
        <Carte titre="En maintenance" valeur={informatique.en_maintenance} sous={`${informatique.interventions_ouvertes} intervention(s) ouverte(s)`} lien={lienInfo("/informatique/interventions")} />
        <Carte titre="Urgences" valeur={informatique.interventions_urgentes} sous="interventions" alerte={informatique.interventions_urgentes > 0} lien={lienInfo("/informatique/interventions")} />
        <Carte titre="Garanties et licences" valeur={informatique.garanties_a_echeance + informatique.licences_a_echeance} sous={`${informatique.a_renouveler} équipement(s) à renouveler`} lien={lienInfo("/informatique/rapports")} />
      </Bandeau>

      <div className="grid gap-4 lg:grid-cols-3 tb:min-h-[17rem] tb:flex-1 tb:grid-rows-[minmax(0,1fr)]">
        <Panneau
          titre="Alertes"
          icone={<AlertTriangle className={critiques ? "text-red-600" : "text-slate-500"} />}
          compteur={alertes.length}
          alerte={critiques > 0}
          className="max-h-[24rem] tb:max-h-none"
        >
          {alertes.length === 0 ? (
            <PanneauVide icone={<CheckCircle2 className="text-emerald-400" />} texte="Aucune alerte : tout est en ordre." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {alertes.map((a, i) => (
                <li key={i} className={`flex items-start gap-2.5 px-4 py-2.5 text-sm ${a.niveau === "critique" ? "bg-direct-50" : ""}`} role={a.niveau === "critique" ? "alert" : undefined}>
                  {a.niveau === "info" ? (
                    <Info className={`mt-0.5 h-4 w-4 shrink-0 ${STYLES_ALERTE[a.niveau]}`} />
                  ) : (
                    <AlertTriangle className={`mt-0.5 h-4 w-4 shrink-0 ${STYLES_ALERTE[a.niveau]}`} />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="text-xs font-medium text-slate-500">{SECTEURS_ALERTE[a.secteur]}</div>
                    <div className="leading-snug">{a.message}</div>
                    {a.secteur === "securite" && securite.horloge_alerte && a.message.startsWith("L'horloge") && (
                      <button type="button" className="btn-secondary btn-sm mt-2" onClick={() => acquitter.mutate()} disabled={acquitter.isPending}>
                        J'ai vérifié l'heure
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panneau>

        <Panneau
          titre="Sécurité"
          icone={<Lock className="text-slate-500" />}
          className="max-h-[24rem] tb:max-h-none"
          actions={
            <>
              <Link to="/admin/comptes" className="btn-secondary btn-sm !px-2 !py-1 text-xs">
                <Users className="h-3.5 w-3.5" /> Comptes
              </Link>
              <Link to="/admin/journaux" className="btn-secondary btn-sm !px-2 !py-1 text-xs">
                <KeyRound className="h-3.5 w-3.5" /> Journaux
              </Link>
            </>
          }
        >
          <div>
            <dl className="px-4 py-1.5 text-sm">
              <Ligne libelle="Comptes actifs" valeur={securite.comptes_actifs} />
              <Ligne libelle="Comptes désactivés" valeur={securite.comptes_inactifs} />
              <Ligne libelle="Mot de passe à changer" valeur={securite.comptes_mdp_a_changer} />
              <Ligne libelle="Sessions ouvertes" valeur={securite.sessions_ouvertes} />
              <Ligne libelle="Échecs de connexion (24 h)" valeur={securite.echecs_24h} ton={securite.echecs_24h > 0 ? "text-amber-700" : undefined} />
              <Ligne libelle="Blocages (24 h)" valeur={securite.blocages_24h} ton={securite.blocages_24h > 0 ? "text-red-700" : undefined} />
              <Ligne libelle="Identifiants bloqués" valeur={securite.identifiants_bloques} />
            </dl>
          </div>
        </Panneau>

        <Panneau
          titre="Sauvegardes"
          icone={<DatabaseBackup className="text-slate-500" />}
          className="max-h-[24rem] tb:max-h-none"
          actions={
            <Link to="/admin/sauvegardes" className="btn-secondary btn-sm !px-2 !py-1 text-xs">
              <DatabaseBackup className="h-3.5 w-3.5" /> Gérer
            </Link>
          }
        >
          <div>
            <dl className="px-4 py-1.5 text-sm">
              <Ligne libelle="Dernière sauvegarde" valeur={sauvegardes.derniere ? formatDateHeure(sauvegardes.derniere) : "Aucune"} />
              <Ligne
                libelle="Dernière automatique"
                valeur={`${sauvegardes.derniere_auto ? formatDateHeure(sauvegardes.derniere_auto) : "Aucune"}${sauvegardes.derniere_auto_ok === false ? " (échec)" : ""}`}
                ton={sauvegardes.derniere_auto_ok === false ? "text-red-700" : undefined}
              />
              <Ligne
                libelle="Copie externe"
                valeur={
                  !sauvegardes.copie_externe.destination
                    ? "Non configurée"
                    : sauvegardes.copie_externe.date
                      ? `${formatDateHeure(sauvegardes.copie_externe.date)}${sauvegardes.copie_externe.ok === false ? " (échec)" : ""}`
                      : "Jamais faite"
                }
                ton={sauvegardes.copie_externe.ok === false || !sauvegardes.copie_externe.destination ? "text-red-700" : undefined}
              />
              <Ligne libelle="Archives sur ce poste" valeur={sauvegardes.sauvegardes.length} />
            </dl>
          </div>
        </Panneau>
      </div>
    </div>
  );
}

function Ligne({ libelle, valeur, ton }: { libelle: string; valeur: ReactNode; ton?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-slate-100 py-1.5 last:border-b-0">
      <dt className="text-slate-500">{libelle}</dt>
      <dd className={`chiffres text-right font-medium text-slate-800 ${ton ?? ""}`}>{valeur}</dd>
    </div>
  );
}
