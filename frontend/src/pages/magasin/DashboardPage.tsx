import { Link, useNavigate } from "react-router-dom";
import { Carte } from "@/components/Carte";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlarmClock, ArrowLeftRight, CheckCircle2, Database, LogOut, Package, PackageCheck, Wrench } from "lucide-react";
import { devApi, mouvementsApi, statsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { TableMouvements } from "@/components/TableMouvements";
import { useToast } from "@/components/Toast";
import { formatDateHeure } from "@/lib/format";

export function DashboardPage() {
  const { peut, user } = useAuth();
  const peutGerer = peut("magasin.mouvements");
  const estAdmin = peut("admin.parametres");
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();

  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: statsApi.dashboard,
    refetchInterval: 60_000,
  });
  const { data: retards = [] } = useQuery({
    queryKey: ["retards"],
    queryFn: mouvementsApi.retards,
    refetchInterval: 60_000,
  });

  const demo = useMutation({
    mutationFn: devApi.seedDemo,
    onSuccess: async (r) => {
      toast.succes(r.detail);
      await queryClient.invalidateQueries();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  if (isLoading) return <Chargement />;
  if (error) return <MessageErreur message={messageErreur(error)} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <EnTetePage
        titre="Tableau de bord"
        sousTitre={`Bonjour ${user?.nom_complet ?? ""}. Voici l'état du magasin.`}
        actions={
          <>
            {import.meta.env.DEV && estAdmin && (
              <button type="button" className="btn-secondary" disabled={demo.isPending} onClick={() => demo.mutate()}>
                <Database className="h-4 w-4" /> Charger les données de démo
              </button>
            )}
            {peutGerer && (
              <Link to="/magasin/mouvements/sortie" className="btn-warning">
                <LogOut className="h-4 w-4" /> Nouvelle sortie
              </Link>
            )}
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
        <Carte titre="Matériels" valeur={data.total} icone={<Package className="h-5 w-5 text-brand-600" />} accent="border-t-brand-600" lien="/magasin/materiels" />
        <Carte titre="Disponibles" valeur={data.par_etat.disponible} icone={<PackageCheck className="h-5 w-5 text-emerald-600" />} accent="border-t-emerald-500" />
        <Carte titre="En prêt" valeur={data.par_etat.en_pret} icone={<ArrowLeftRight className="h-5 w-5 text-orange-500" />} accent="border-t-orange-400" lien="/magasin/mouvements?statut=en_cours" />
        <Carte titre="En réparation" valeur={data.par_etat.en_reparation} icone={<Wrench className="h-5 w-5 text-slate-500" />} accent="border-t-slate-400" sous={data.par_etat.hors_service ? `+ ${data.par_etat.hors_service} hors service` : undefined} />
        <Carte
          titre="En retard"
          valeur={data.nb_retards}
          icone={<AlarmClock className="h-5 w-5 text-direct-600" />}
          accent="border-t-direct-500"
          alerte={data.nb_retards > 0}
          lien="/magasin/mouvements?statut=en_retard"
        />
        <Carte titre="Sorties du jour" valeur={data.sorties_jour} icone={<LogOut className="h-5 w-5 text-ciel-500" />} accent="border-t-ciel-400" sous={`${data.retours_jour} retour(s) aujourd'hui`} />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="card overflow-hidden xl:col-span-2">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
            <h2 className="font-semibold text-brand-900">Derniers mouvements</h2>
            <Link to="/magasin/mouvements" className="text-sm text-brand-700 hover:underline">
              Tout voir
            </Link>
          </div>
          {data.derniers_mouvements.length === 0 ? (
            <EtatVide titre="Aucun mouvement" description="Les sorties et retours apparaîtront ici." />
          ) : (
            <TableMouvements mouvements={data.derniers_mouvements} peutRetourner={peutGerer} />
          )}
        </div>

        <div className={`card overflow-hidden ${retards.length ? "border-red-200" : ""}`}>
          <div className="flex items-center gap-2 border-b border-slate-200 px-5 py-3">
            <AlarmClock className="h-4 w-4 text-red-600" />
            <h2 className="font-semibold text-brand-900">Retards ({retards.length})</h2>
          </div>
          {retards.length === 0 ? (
            <EtatVide icone={<CheckCircle2 className="h-10 w-10 text-emerald-400" />} titre="Aucun retard" description="Tout le matériel prêté est dans les délais." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {retards.map((r) => (
                <li key={r.id}>
                  <button
                    type="button"
                    className="w-full px-5 py-3 text-left hover:bg-red-50"
                    onClick={() => navigate(peutGerer ? `/magasin/mouvements/${r.id}/retour` : `/magasin/materiels/${r.materiel_id}`)}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-brand-800">{r.materiel_reference}</span>
                      <span className="text-xs font-semibold text-red-600">prévu {formatDateHeure(r.date_retour_prevue)}</span>
                    </div>
                    <div className="truncate text-sm text-slate-500">{r.materiel_designation}</div>
                    <div className="text-sm text-slate-700">
                      {r.emprunteur_nom}
                      {r.emprunteur_service && <span className="text-slate-400">, {r.emprunteur_service}</span>}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {data.par_categorie.length > 0 && (
        <div className="card overflow-hidden">
          <div className="border-b border-slate-200 px-5 py-3">
            <h2 className="font-semibold text-brand-900">Parc par catégorie</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Catégorie</th>
                  <th className="!text-right">Total</th>
                  <th className="!text-right">Disponibles</th>
                  <th className="!text-right">En prêt</th>
                </tr>
              </thead>
              <tbody>
                {data.par_categorie.map((c) => (
                  <tr key={c.categorie}>
                    <td>{c.categorie}</td>
                    <td className="text-right font-medium">{c.total}</td>
                    <td className="text-right text-emerald-700">{c.disponible}</td>
                    <td className="text-right text-orange-700">{c.en_pret}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
