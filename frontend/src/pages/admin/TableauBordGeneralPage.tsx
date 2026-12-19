import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  AlarmClock,
  AlertTriangle,
  CalendarClock,
  Clock,
  DatabaseBackup,
  Info,
  KeyRound,
  Laptop,
  Lock,
  Package,
  PackageCheck,
  ShieldAlert,
  Users,
  Wrench,
} from "lucide-react";
import { supervisionApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Carte } from "@/components/Carte";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { useToast } from "@/components/Toast";
import { formatDateHeure } from "@/lib/format";
import type { AlerteOut } from "@/types";

const STYLES_ALERTE: Record<AlerteOut["niveau"], string> = {
  critique: "border-red-200 bg-red-50 text-red-800",
  attention: "border-amber-200 bg-amber-50 text-amber-900",
  info: "border-brand-100 bg-brand-50 text-brand-900",
};

const SECTEURS_ALERTE: Record<AlerteOut["secteur"], string> = {
  magasin: "Magasin",
  informatique: "Informatique",
  securite: "Sécurité",
  sauvegarde: "Sauvegarde",
};

/** Vue d'ensemble du Super Admin : Magasin, Informatique, sécurité et sauvegardes. */
export function TableauBordGeneralPage() {
  const { acces } = useAuth();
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

  return (
    <div className="space-y-6">
      <EnTetePage titre="Tableau de bord général" sousTitre="Magasin, parc informatique, sécurité et sauvegardes." />

      {data.alertes.length > 0 && (
        <div className="space-y-2">
          {data.alertes.map((a, i) => (
            <div key={i} className={`flex items-start gap-3 rounded-xl border p-3 text-sm ${STYLES_ALERTE[a.niveau]}`} role={a.niveau === "critique" ? "alert" : undefined}>
              {a.niveau === "info" ? <Info className="h-5 w-5 shrink-0" /> : <AlertTriangle className="h-5 w-5 shrink-0" />}
              <div className="flex-1">
                <span className="font-semibold">{SECTEURS_ALERTE[a.secteur]} : </span>
                {a.message}
              </div>
              {a.secteur === "securite" && securite.horloge_alerte && a.message.startsWith("L'horloge") && (
                <button type="button" className="btn-secondary btn-sm shrink-0" onClick={() => acquitter.mutate()} disabled={acquitter.isPending}>
                  J'ai vérifié l'heure
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      <section>
        <h2 className="titre-section mb-3 text-slate-500">Magasin</h2>
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Carte titre="Matériels" valeur={magasin.total} icone={<Package className="h-6 w-6 text-brand-600" />} accent="border-t-brand-600" lien={lienMagasin("/magasin/materiels")} />
          <Carte titre="Disponibles" valeur={magasin.disponibles} icone={<PackageCheck className="h-6 w-6 text-emerald-600" />} accent="border-t-emerald-500" />
          <Carte titre="En prêt" valeur={magasin.en_pret} icone={<Clock className="h-6 w-6 text-orange-500" />} accent="border-t-orange-400" sous={`${magasin.sorties_jour} sortie(s) aujourd'hui`} lien={lienMagasin("/magasin/mouvements")} />
          <Carte titre="Retards" valeur={magasin.retards} icone={<AlarmClock className="h-6 w-6 text-direct-600" />} accent="border-t-direct-600" alerte={magasin.retards > 0} lien={lienMagasin("/magasin/mouvements")} />
        </div>
      </section>

      <section>
        <h2 className="titre-section mb-3 text-slate-500">Informatique</h2>
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Carte titre="Parc" valeur={informatique.total} icone={<Laptop className="h-6 w-6 text-brand-600" />} accent="border-t-brand-600" sous={`${informatique.en_service} en service, ${informatique.en_stock} en stock`} lien={lienInfo("/informatique/equipements")} />
          <Carte titre="En maintenance" valeur={informatique.en_maintenance} icone={<Wrench className="h-6 w-6 text-amber-600" />} accent="border-t-amber-500" sous={`${informatique.interventions_ouvertes} intervention(s) ouverte(s)`} lien={lienInfo("/informatique/interventions")} />
          <Carte titre="Urgences" valeur={informatique.interventions_urgentes} icone={<ShieldAlert className="h-6 w-6 text-direct-600" />} accent="border-t-direct-600" alerte={informatique.interventions_urgentes > 0} lien={lienInfo("/informatique/interventions")} />
          <Carte titre="Garanties et licences" valeur={informatique.garanties_a_echeance + informatique.licences_a_echeance} icone={<CalendarClock className="h-6 w-6 text-orange-500" />} accent="border-t-orange-400" sous={`${informatique.a_renouveler} équipement(s) à renouveler`} lien={lienInfo("/informatique/rapports")} />
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <div className="card p-5 text-sm">
          <h2 className="mb-3 flex items-center gap-2 font-semibold text-slate-800">
            <Lock className="h-4 w-4" /> Sécurité
          </h2>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-2">
            <dt className="text-slate-500">Comptes actifs</dt>
            <dd className="font-medium">{securite.comptes_actifs}</dd>
            <dt className="text-slate-500">Comptes désactivés</dt>
            <dd className="font-medium">{securite.comptes_inactifs}</dd>
            <dt className="text-slate-500">Mot de passe à changer</dt>
            <dd className="font-medium">{securite.comptes_mdp_a_changer}</dd>
            <dt className="text-slate-500">Sessions ouvertes</dt>
            <dd className="font-medium">{securite.sessions_ouvertes}</dd>
            <dt className="text-slate-500">Échecs de connexion (24 h)</dt>
            <dd className={`font-medium ${securite.echecs_24h > 0 ? "text-amber-700" : ""}`}>{securite.echecs_24h}</dd>
            <dt className="text-slate-500">Blocages (24 h)</dt>
            <dd className={`font-medium ${securite.blocages_24h > 0 ? "text-red-700" : ""}`}>{securite.blocages_24h}</dd>
            <dt className="text-slate-500">Identifiants bloqués</dt>
            <dd className="font-medium">{securite.identifiants_bloques}</dd>
          </dl>
          <div className="mt-4 flex flex-wrap gap-2">
            <Link to="/admin/comptes" className="btn-secondary btn-sm">
              <Users className="h-3.5 w-3.5" /> Comptes
            </Link>
            <Link to="/admin/journaux" className="btn-secondary btn-sm">
              <KeyRound className="h-3.5 w-3.5" /> Journaux
            </Link>
          </div>
        </div>
        <div className="card p-5 text-sm">
          <h2 className="mb-3 flex items-center gap-2 font-semibold text-slate-800">
            <DatabaseBackup className="h-4 w-4" /> Sauvegardes
          </h2>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-2">
            <dt className="text-slate-500">Dernière sauvegarde</dt>
            <dd className="font-medium">{sauvegardes.derniere ? formatDateHeure(sauvegardes.derniere) : "Aucune"}</dd>
            <dt className="text-slate-500">Dernière automatique</dt>
            <dd className={`font-medium ${sauvegardes.derniere_auto_ok === false ? "text-red-700" : ""}`}>
              {sauvegardes.derniere_auto ? formatDateHeure(sauvegardes.derniere_auto) : "Aucune"}
              {sauvegardes.derniere_auto_ok === false && " (échec)"}
            </dd>
            <dt className="text-slate-500">Copie externe</dt>
            <dd className={`font-medium ${sauvegardes.copie_externe.ok === false ? "text-red-700" : ""}`}>
              {!sauvegardes.copie_externe.destination
                ? "Non configurée"
                : sauvegardes.copie_externe.date
                  ? `${formatDateHeure(sauvegardes.copie_externe.date)}${sauvegardes.copie_externe.ok === false ? " (échec)" : ""}`
                  : "Jamais faite"}
            </dd>
            <dt className="text-slate-500">Archives sur ce poste</dt>
            <dd className="font-medium">{sauvegardes.sauvegardes.length}</dd>
          </dl>
          <div className="mt-4">
            <Link to="/admin/sauvegardes" className="btn-secondary btn-sm">
              <DatabaseBackup className="h-3.5 w-3.5" /> Gérer les sauvegardes
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
