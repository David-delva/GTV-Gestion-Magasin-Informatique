import { Link, useNavigate } from "react-router-dom";
import { Carte } from "@/components/Carte";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlarmClock, ArrowLeftRight, CalendarCheck2, CalendarClock, CheckCircle2, Database, LogOut, Package, PackageCheck, Wrench } from "lucide-react";
import { devApi, mouvementsApi, reservationsApi, statsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { Panneau, PanneauVide } from "@/components/Panneau";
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
  const { data: aPreparer = [] } = useQuery({
    queryKey: ["reservations", "a-preparer"],
    queryFn: reservationsApi.aPreparer,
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
    <div className="flex flex-col gap-4 tb:h-full tb:min-h-0">
      <EnTetePage
        compact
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

      <div className="grid shrink-0 grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
        <Carte titre="Matériels" valeur={data.total} icone={<Package className="text-brand-600" />} accent="border-t-brand-600" lien="/magasin/materiels" />
        <Carte titre="Disponibles" valeur={data.par_etat.disponible} icone={<PackageCheck className="text-emerald-600" />} accent="border-t-emerald-500" />
        <Carte titre="En prêt" valeur={data.par_etat.en_pret} icone={<ArrowLeftRight className="text-orange-500" />} accent="border-t-orange-400" lien="/magasin/mouvements?statut=en_cours" />
        <Carte titre="En réparation" valeur={data.par_etat.en_reparation} icone={<Wrench className="text-slate-500" />} accent="border-t-slate-400" sous={data.par_etat.hors_service ? `+ ${data.par_etat.hors_service} hors service` : undefined} />
        <Carte
          titre="En retard"
          valeur={data.nb_retards}
          icone={<AlarmClock className="text-direct-600" />}
          accent="border-t-direct-500"
          alerte={data.nb_retards > 0}
          lien="/magasin/mouvements?statut=en_retard"
        />
        <Carte titre="Sorties du jour" valeur={data.sorties_jour} icone={<LogOut className="text-ciel-500" />} accent="border-t-ciel-400" sous={`${data.retours_jour} retour(s) aujourd'hui`} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2 tb:grid-cols-[minmax(0,1fr)_21rem] tb:min-h-[17rem] tb:flex-1 tb:grid-rows-[repeat(3,minmax(0,1fr))]">
        <Panneau titre="Derniers mouvements" lien="/magasin/mouvements" className="max-h-[28rem] lg:col-span-2 tb:col-span-1 tb:row-span-3 tb:max-h-none">
          {data.derniers_mouvements.length === 0 ? (
            <PanneauVide texte="Les sorties et retours apparaîtront ici." />
          ) : (
            <TableMouvements mouvements={data.derniers_mouvements} peutRetourner={peutGerer} compact />
          )}
        </Panneau>

        <Panneau
          titre="Retards"
          icone={<AlarmClock className="text-red-600" />}
          compteur={retards.length}
          alerte={retards.length > 0}
          lien={retards.length ? "/magasin/mouvements?statut=en_retard" : undefined}
          className="max-h-[20rem] tb:max-h-none"
        >
          {retards.length === 0 ? (
            <PanneauVide icone={<CheckCircle2 className="text-emerald-400" />} texte="Tout le matériel prêté est dans les délais." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {retards.map((r) => (
                <li key={r.id}>
                  <button
                    type="button"
                    className="w-full px-4 py-2 text-left text-sm hover:bg-red-50 focus-visible:bg-red-50 focus-visible:outline-none"
                    onClick={() => navigate(peutGerer ? `/magasin/mouvements/${r.id}/retour` : `/magasin/materiels/${r.materiel_id}`)}
                  >
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="font-medium text-brand-800">{r.materiel_reference}</span>
                      <span className="chiffres shrink-0 text-xs font-semibold text-red-600">prévu {formatDateHeure(r.date_retour_prevue)}</span>
                    </div>
                    <div className="truncate text-xs text-slate-500">
                      {r.materiel_designation}
                      <span className="text-slate-400"> · </span>
                      <span className="text-slate-700">{r.emprunteur_nom}</span>
                      {r.emprunteur_service && <span className="text-slate-400">, {r.emprunteur_service}</span>}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panneau>

        <Panneau
          titre="À préparer aujourd'hui"
          icone={<CalendarClock className="text-brand-600" />}
          compteur={aPreparer.length}
          lien="/magasin/reservations"
          className="max-h-[20rem] tb:max-h-none"
        >
          {aPreparer.length === 0 ? (
            <PanneauVide icone={<CalendarCheck2 className="text-emerald-400" />} texte="Aucune réservation à sortir aujourd'hui." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {aPreparer.map((r) => (
                <li key={r.id}>
                  <button
                    type="button"
                    className="w-full px-4 py-2 text-left text-sm hover:bg-brand-50 focus-visible:bg-brand-50 focus-visible:outline-none"
                    onClick={() => navigate(`/magasin/reservations?ouvrir=${r.id}`)}
                  >
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="font-medium text-brand-800">{r.numero}</span>
                      <span className="chiffres shrink-0 text-xs font-semibold text-slate-600">{formatDateHeure(r.date_debut)}</span>
                    </div>
                    <div className="truncate text-xs text-slate-500">
                      <span className="text-slate-700">{r.emprunteur_nom}</span> · {r.nb_lignes} matériel(s) · {r.motif}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panneau>

        <Panneau titre="Parc par catégorie" compteur={data.par_categorie.length} className="max-h-[20rem] tb:max-h-none">
          {data.par_categorie.length === 0 ? (
            <PanneauVide texte="Aucune catégorie utilisée." />
          ) : (
            <table className="table-base w-full table-fixed [&_tbody_td]:!py-1.5 [&_td]:!px-3 [&_th]:!px-3 [&_thead_th]:!py-2">
              <thead>
                <tr>
                  <th>Catégorie</th>
                  <th className="w-16 !text-right" title="Total">Total</th>
                  <th className="w-16 !text-right" title="Disponibles">Dispo.</th>
                  <th className="w-14 !text-right" title="En prêt">Prêt</th>
                </tr>
              </thead>
              <tbody>
                {data.par_categorie.map((c) => (
                  <tr key={c.categorie}>
                    <td className="truncate" title={c.categorie}>{c.categorie}</td>
                    <td className="chiffres text-right font-medium">{c.total}</td>
                    <td className="chiffres text-right text-emerald-700">{c.disponible}</td>
                    <td className="chiffres text-right text-orange-700">{c.en_pret}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panneau>
      </div>
    </div>
  );
}
