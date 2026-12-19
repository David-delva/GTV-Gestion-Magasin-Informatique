import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { AlarmClock, Phone } from "lucide-react";
import { mouvementsApi } from "@/api/endpoints";
import { Modal } from "@/components/Modal";
import { bureau } from "@/lib/bureau";
import { formatDateHeure } from "@/lib/format";
import { useAuth } from "@/auth/AuthContext";
import { CLE_ALERTE_RETARDS as CLE_VUE } from "@/lib/session";
export const INTERVALLE_RETARDS_MS = 60_000;

/** Prêts en retard, rafraîchis chaque minute (partagé avec le tableau de bord et la barre latérale). */
export function useRetards() {
  const { user, peut } = useAuth();
  return useQuery({
    queryKey: ["retards"],
    queryFn: mouvementsApi.retards,
    enabled: user !== null && peut("magasin.lecture"),
    refetchInterval: INTERVALLE_RETARDS_MS,
  });
}

/** Fenêtre d'alerte affichée une fois par session quand des prêts sont en retard. */
export function AlerteRetards() {
  const { data: retards } = useRetards();
  const [ouvert, setOuvert] = useState(false);
  const nb = retards?.length ?? 0;

  useEffect(() => {
    if (nb > 0 && !sessionStorage.getItem(CLE_VUE)) {
      sessionStorage.setItem(CLE_VUE, "1");
      setOuvert(true);
    }
  }, [nb]);

  // Barre des tâches qui clignote quand le nombre de retards augmente (application de bureau)
  const [dernierSignal, setDernierSignal] = useState(0);
  useEffect(() => {
    if (nb > dernierSignal) bureau.signalerRetards(nb);
    setDernierSignal(nb);
  }, [nb, dernierSignal]);

  return (
    <Modal
      ouvert={ouvert}
      titre={nb > 1 ? `${nb} prêts en retard` : "1 prêt en retard"}
      onFermer={() => setOuvert(false)}
      largeur="md"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={() => setOuvert(false)}>
            Fermer
          </button>
          <Link to="/magasin/mouvements?statut=en_retard" className="btn-primary" onClick={() => setOuvert(false)}>
            Voir les retards
          </Link>
        </>
      }
    >
      <div className="mb-3 flex items-center gap-2 text-sm text-red-700">
        <AlarmClock className="h-5 w-5" /> Ces emprunteurs n'ont pas rendu le matériel à la date prévue.
      </div>
      <ul className="divide-y divide-slate-100">
        {(retards ?? []).slice(0, 8).map((m) => (
          <li key={m.id} className="flex items-start justify-between gap-3 py-2 text-sm">
            <div>
              <div className="font-medium text-slate-800">
                {m.materiel_reference} <span className="font-normal text-slate-500">· {m.materiel_designation}</span>
              </div>
              <div className="text-slate-600">
                {m.emprunteur_nom}
                {m.emprunteur_service ? ` (${m.emprunteur_service})` : ""}
              </div>
              <div className="text-xs text-red-600">Retour prévu le {formatDateHeure(m.date_retour_prevue)}</div>
            </div>
            {m.emprunteur_telephone && (
              <span className="flex shrink-0 items-center gap-1 text-slate-600">
                <Phone className="h-3.5 w-3.5" /> {m.emprunteur_telephone}
              </span>
            )}
          </li>
        ))}
      </ul>
      {nb > 8 && <p className="mt-2 text-xs text-slate-500">… et {nb - 8} autre(s).</p>}
    </Modal>
  );
}
