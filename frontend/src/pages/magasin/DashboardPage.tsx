import { Link, useNavigate } from "react-router-dom";
import { Bandeau, Carte } from "@/components/Carte";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlarmClock, CalendarCheck2, CalendarClock, CheckCircle2, Database, LogOut } from "lucide-react";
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

      <Bandeau className="grid-cols-2 sm:grid-cols-3 xl:grid-cols-6">
        <Carte titre="Matériels" valeur={data.total} sous="au catalogue" lien="/magasin/materiels" />
        <Carte titre="Disponibles" valeur={data.par_etat.disponible} sous="prêts à sortir" />
        <Carte titre="En prêt" valeur={data.par_etat.en_pret} sous="hors du magasin" lien="/magasin/mouvements?statut=en_cours" />
        <Carte titre="En réparation" valeur={data.par_etat.en_reparation} sous={`${data.par_etat.hors_service} hors service`} />
        <Carte
          titre="En retard"
          valeur={data.nb_retards}
          sous={data.nb_retards > 0 ? "à relancer" : "rien à relancer"}
          alerte={data.nb_retards > 0}
          lien="/magasin/mouvements?statut=en_retard"
        />
        <Carte titre="Sorties du jour" valeur={data.sorties_jour} sous={`${data.retours_jour} retour(s) aujourd'hui`} />
      </Bandeau>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_21rem] tb:min-h-[17rem] tb:flex-1 tb:grid-rows-[minmax(0,1fr)]">
        <div className="flex min-h-0 min-w-0 flex-col gap-4">
          <Panneau titre="Derniers mouvements" lien="/magasin/mouvements" className="max-h-[28rem] tb:max-h-none tb:flex-[0_1_auto]">
            {data.derniers_mouvements.length === 0 ? (
              <PanneauVide texte="Les sorties et retours apparaîtront ici." />
            ) : (
              <TableMouvements mouvements={data.derniers_mouvements} peutRetourner={peutGerer} compact />
            )}
          </Panneau>

          <Panneau
            titre="Parc par catégorie"
            compteur={data.par_categorie.length}
            className="max-h-[20rem] tb:max-h-none tb:flex-[1_0_11rem]"
            actions={
              <span className="flex items-center gap-3 text-xs text-slate-500">
                <span className="flex items-center gap-1.5">
                  <span aria-hidden className="h-1.5 w-3 rounded-full bg-emerald-500" /> Disponibles
                </span>
                <span className="flex items-center gap-1.5">
                  <span aria-hidden className="h-1.5 w-3 rounded-full bg-orange-400" /> En prêt
                </span>
              </span>
            }
          >
            {data.par_categorie.length === 0 ? (
              <PanneauVide texte="Aucune catégorie utilisée." />
            ) : (
              <ul className="grid gap-x-6 gap-y-2.5 px-4 py-3 sm:grid-cols-2 large:grid-cols-3">
                {data.par_categorie.map((c) => (
                  <li key={c.categorie} className="min-w-0 text-sm" title={`${c.categorie} : ${c.disponible} disponible(s), ${c.en_pret} en prêt, ${c.total} au total`}>
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="truncate text-slate-700">{c.categorie}</span>
                      <span className="chiffres shrink-0 text-slate-400">
                        <span className="font-semibold text-slate-900">{c.disponible}</span> / {c.total}
                      </span>
                    </div>
                    <div className="mt-1 flex h-1 overflow-hidden rounded-full bg-slate-100">
                      <div className="bg-emerald-500" style={{ width: `${(c.disponible / Math.max(1, c.total)) * 100}%` }} />
                      <div className="bg-orange-400" style={{ width: `${(c.en_pret / Math.max(1, c.total)) * 100}%` }} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Panneau>
        </div>

        <div className="flex min-h-0 min-w-0 flex-col gap-4">
          <Panneau
            titre="Retards"
            icone={<AlarmClock className="text-red-600" />}
            compteur={retards.length}
            alerte={retards.length > 0}
            lien={retards.length ? "/magasin/mouvements?statut=en_retard" : undefined}
            className="max-h-[22rem] tb:max-h-none tb:flex-1"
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
            className="max-h-[22rem] tb:max-h-none tb:flex-1"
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
        </div>
      </div>
    </div>
  );
}
