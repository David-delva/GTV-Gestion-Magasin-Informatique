import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AlarmClock, Bell, BellOff, CalendarClock, ChevronRight, KeyRound, Wrench } from "lucide-react";
import { reservationsApi } from "@/api/endpoints";
import { statsInfoApi } from "@/api/informatique";
import { useAuth } from "@/auth/AuthContext";
import { INTERVALLE_RETARDS_MS, useRetards } from "@/components/AlerteRetards";
import { PRESENTATION, useHistoriqueNotifications, type EntreeHistorique } from "@/components/Toast";

interface Alerte {
  cle: string;
  critique: boolean;
  titre: string;
  detail: string;
  lien: string;
  icone: ReactNode;
}

const pluriel = (n: number, un: string, plusieurs: string) => (n > 1 ? plusieurs : un);

/** Situations à traiter, recalculées chaque minute à partir des données des secteurs accessibles. */
function useAlertes(): Alerte[] {
  const { peut } = useAuth();
  const { data: retards } = useRetards();
  const { data: info } = useQuery({
    queryKey: ["info-tableau-bord"],
    queryFn: statsInfoApi.tableauBord,
    enabled: peut("informatique.lecture"),
    refetchInterval: INTERVALLE_RETARDS_MS,
  });
  const { data: reservations } = useQuery({
    queryKey: ["reservations", "compteurs"],
    queryFn: reservationsApi.compteurs,
    enabled: peut("magasin.lecture"),
    refetchInterval: INTERVALLE_RETARDS_MS,
  });
  const alertes: Alerte[] = [];
  const nbRetards = retards?.length ?? 0;
  if (reservations && reservations.a_preparer > 0) {
    alertes.push({
      cle: "magasin-reservations-jour",
      critique: false,
      titre: `${reservations.a_preparer} ${pluriel(reservations.a_preparer, "réservation à préparer", "réservations à préparer")} aujourd'hui`,
      detail: "Matériel à sortir pour les équipes",
      lien: "/magasin/reservations",
      icone: <CalendarClock className="h-4 w-4" />,
    });
  }
  if (reservations && reservations.non_honorees > 0) {
    alertes.push({
      cle: "magasin-reservations-non-honorees",
      critique: false,
      titre: `${reservations.non_honorees} ${pluriel(reservations.non_honorees, "réservation non honorée", "réservations non honorées")}`,
      detail: "Matériel bloqué mais jamais sorti : annulez ou sortez-le",
      lien: "/magasin/reservations?statut=non_honoree",
      icone: <CalendarClock className="h-4 w-4" />,
    });
  }
  if (nbRetards > 0) {
    alertes.push({
      cle: "magasin-retards",
      critique: true,
      titre: `${nbRetards} ${pluriel(nbRetards, "prêt en retard", "prêts en retard")} au Magasin`,
      detail: "Matériel non rendu à la date prévue",
      lien: "/magasin/mouvements?statut=en_retard",
      icone: <AlarmClock className="h-4 w-4" />,
    });
  }
  if (info) {
    if (info.prets_en_retard > 0) {
      alertes.push({
        cle: "info-retards",
        critique: true,
        titre: `${info.prets_en_retard} ${pluriel(info.prets_en_retard, "prêt informatique en retard", "prêts informatiques en retard")}`,
        detail: "Équipements prêtés non restitués",
        lien: "/informatique/affectations",
        icone: <AlarmClock className="h-4 w-4" />,
      });
    }
    if (info.interventions_urgentes > 0) {
      alertes.push({
        cle: "info-urgences",
        critique: true,
        titre: `${info.interventions_urgentes} ${pluriel(info.interventions_urgentes, "intervention urgente", "interventions urgentes")}`,
        detail: "Demandes de maintenance à traiter en priorité",
        lien: "/informatique/interventions",
        icone: <Wrench className="h-4 w-4" />,
      });
    }
    if (info.licences_depassees > 0) {
      alertes.push({
        cle: "info-licences-depassees",
        critique: true,
        titre: `${info.licences_depassees} ${pluriel(info.licences_depassees, "licence dépassée", "licences dépassées")}`,
        detail: "Plus d'installations que de postes achetés",
        lien: "/informatique/logiciels",
        icone: <KeyRound className="h-4 w-4" />,
      });
    }
    if (info.licences_a_echeance > 0) {
      alertes.push({
        cle: "info-licences-echeance",
        critique: false,
        titre: `${info.licences_a_echeance} ${pluriel(info.licences_a_echeance, "licence arrive", "licences arrivent")} à échéance`,
        detail: "Renouvellement à prévoir",
        lien: "/informatique/logiciels",
        icone: <KeyRound className="h-4 w-4" />,
      });
    }
    const garanties = info.garanties_a_echeance.length;
    if (garanties > 0) {
      alertes.push({
        cle: "info-garanties",
        critique: false,
        titre: `${garanties} ${pluriel(garanties, "garantie expire", "garanties expirent")} sous 90 jours`,
        detail: "Voir le tableau de bord Informatique",
        lien: "/informatique",
        icone: <CalendarClock className="h-4 w-4" />,
      });
    }
  }
  return alertes;
}

function quand(date: Date, maintenant: number): string {
  const minutes = Math.floor((maintenant - date.getTime()) / 60000);
  if (minutes < 1) return "à l'instant";
  if (minutes < 60) return `il y a ${minutes} min`;
  return date.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

/** Cloche de l'en-tête : ce qui demande une action, puis les notifications récentes de la session. */
export function CentreNotifications() {
  const alertes = useAlertes();
  const { historique, nonLus, marquerLus, vider } = useHistoriqueNotifications();
  const [ouvert, setOuvert] = useState(false);
  const racine = useRef<HTMLDivElement>(null);
  const [maintenant, setMaintenant] = useState(Date.now());

  const fermer = () => {
    setOuvert(false);
    marquerLus();
  };

  useEffect(() => {
    if (!ouvert) return;
    setMaintenant(Date.now());
    const surClic = (e: MouseEvent) => {
      if (racine.current && !racine.current.contains(e.target as Node)) fermer();
    };
    const surTouche = (e: KeyboardEvent) => {
      if (e.key === "Escape") fermer();
    };
    document.addEventListener("mousedown", surClic);
    document.addEventListener("keydown", surTouche);
    return () => {
      document.removeEventListener("mousedown", surClic);
      document.removeEventListener("keydown", surTouche);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ouvert]);

  const critiques = alertes.filter((a) => a.critique).length;
  const pastille = alertes.length + nonLus;
  const libelle =
    pastille === 0
      ? "Notifications : rien de nouveau"
      : `Notifications : ${alertes.length} à traiter, ${nonLus} non lue(s)`;

  return (
    <div ref={racine} className="relative">
      <button
        type="button"
        className={`relative flex h-9 w-9 items-center justify-center rounded text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ciel-400 ${ouvert ? "bg-slate-100 text-slate-800" : ""}`}
        aria-label={libelle}
        title={libelle}
        aria-expanded={ouvert}
        aria-haspopup="dialog"
        onClick={() => (ouvert ? fermer() : setOuvert(true))}
      >
        <Bell className="h-5 w-5" />
        {pastille > 0 && (
          <span
            className={`absolute -right-0.5 -top-0.5 flex h-[1.125rem] min-w-[1.125rem] items-center justify-center rounded-full px-1 text-[0.68rem] font-bold tabular-nums text-white ring-2 ring-white ${critiques > 0 ? "bg-direct-600" : "bg-brand-600"}`}
          >
            {pastille > 99 ? "99+" : pastille}
          </span>
        )}
      </button>

      {ouvert && (
        <div role="dialog" aria-label="Notifications" className="panneau-notif">
          <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
            <h2 className="font-display text-base font-bold uppercase tracking-wide">Notifications</h2>
            {historique.length > 0 && (
              <button type="button" className="text-xs font-semibold text-brand-700 hover:underline" onClick={vider}>
                Effacer l'historique
              </button>
            )}
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto">
            <EnTeteSection titre="À traiter" nombre={alertes.length} />
            {alertes.length === 0 ? (
              <p className="px-4 pb-3 text-sm text-slate-500">Aucune situation en attente.</p>
            ) : (
              <ul>
                {alertes.map((a) => (
                  <li key={a.cle}>
                    <Link
                      to={a.lien}
                      onClick={fermer}
                      className="group flex items-center gap-3 px-4 py-2.5 hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none"
                    >
                      <span className={`toast-icone ${a.critique ? "statut-erreur" : "statut-avertissement"}`} aria-hidden>
                        {a.icone}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-semibold text-slate-800">{a.titre}</span>
                        <span className="block truncate text-xs text-slate-500">{a.detail}</span>
                      </span>
                      <ChevronRight className="h-4 w-4 shrink-0 text-slate-300 group-hover:text-slate-500" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}

            <EnTeteSection titre="Activité récente" nombre={historique.length} />
            {historique.length === 0 ? (
              <div className="flex flex-col items-center gap-1.5 px-4 pb-6 pt-2 text-center text-sm text-slate-500">
                <BellOff className="h-5 w-5 text-slate-300" />
                Les confirmations et erreurs de cette session s'afficheront ici.
              </div>
            ) : (
              <ul className="pb-1">
                {historique.map((e) => (
                  <LigneHistorique key={e.id} entree={e} maintenant={maintenant} />
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function EnTeteSection({ titre, nombre }: { titre: string; nombre: number }) {
  return (
    <div className="flex items-center justify-between bg-slate-50 px-4 py-1.5 first:mt-0">
      <span className="titre-section text-slate-500">{titre}</span>
      {nombre > 0 && <span className="text-xs font-semibold tabular-nums text-slate-500">{nombre}</span>}
    </div>
  );
}

function LigneHistorique({ entree: e, maintenant }: { entree: EntreeHistorique; maintenant: number }) {
  const p = PRESENTATION[e.type];
  return (
    <li className={`flex items-start gap-3 px-4 py-2 ${e.lu ? "" : "bg-brand-50/60"}`}>
      <span className={`toast-icone mt-0.5 h-6 w-6 ${p.classe}`} aria-hidden>
        {p.icone}
      </span>
      <div className="min-w-0 flex-1">
        <p className="break-words text-sm leading-snug text-slate-700">
          {e.message}
          {e.repetitions > 1 && <span className="ml-1.5 text-xs font-semibold tabular-nums text-slate-500">×{e.repetitions}</span>}
        </p>
        {e.detail && (
          <p className="truncate text-xs text-slate-500" title={e.detail}>
            {e.detail}
          </p>
        )}
        <p className="mt-0.5 text-xs text-slate-400">
          {p.surtitre} · {quand(e.date, maintenant)}
        </p>
      </div>
      {!e.lu && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand-600" aria-label="Non lue" />}
    </li>
  );
}
