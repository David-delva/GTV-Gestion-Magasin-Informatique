import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { CalendarClock, Plus } from "lucide-react";
import { reservationsApi } from "@/api/endpoints";
import { useAuth } from "@/auth/AuthContext";
import { BadgeReservation } from "@/components/Badges";
import { DetailReservation } from "@/components/reservations/DetailReservation";
import { FormulaireReservation } from "@/components/reservations/FormulaireReservation";
import { formatDateHeure } from "@/lib/format";

/** Fiche matériel : réservations à venir et bouton « Réserver ». */
export function ReservationsMateriel({ materiel }: { materiel: { id: number; reference: string; designation: string } }) {
  const { peut } = useAuth();
  const [formulaire, setFormulaire] = useState(false);
  const [ouverte, setOuverte] = useState<number | null>(null);
  const { data } = useQuery({
    queryKey: ["reservations", "materiel", materiel.id],
    queryFn: () => reservationsApi.lister({ materiel_id: materiel.id, a_venir: true, page_size: 10 }),
  });
  const items = data?.items ?? [];

  return (
    <div className="card overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
        <h2 className="flex items-center gap-2 font-semibold text-brand-900">
          <CalendarClock className="h-4 w-4" /> Réservations à venir
          {items.length > 0 && <span className="chiffres text-sm font-normal text-slate-500">({data?.total})</span>}
        </h2>
        <div className="flex items-center gap-3">
          <Link to={`/magasin/planning`} className="text-sm text-brand-700 hover:underline">
            Planning
          </Link>
          {peut("magasin.reservations") && (
            <button type="button" className="btn-secondary btn-sm" onClick={() => setFormulaire(true)}>
              <Plus className="h-3.5 w-3.5" /> Réserver
            </button>
          )}
        </div>
      </div>
      {items.length === 0 ? (
        <p className="px-5 py-4 text-sm text-slate-500">Aucune réservation à venir pour ce matériel.</p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {items.map((r) => (
            <li key={r.id}>
              <button
                type="button"
                className="flex w-full flex-wrap items-center gap-x-4 gap-y-1 px-5 py-2.5 text-left text-sm hover:bg-brand-50/60"
                onClick={() => setOuverte(r.id)}
              >
                <span className="font-medium text-brand-800">{r.numero}</span>
                <span className="chiffres text-slate-600">
                  {formatDateHeure(r.date_debut)} → {formatDateHeure(r.date_fin)}
                </span>
                <span className="min-w-0 flex-1 truncate text-slate-700">
                  {r.emprunteur_nom} · {r.motif}
                </span>
                <BadgeReservation statut={r.statut_calcule} />
              </button>
            </li>
          ))}
        </ul>
      )}
      <FormulaireReservation
        ouvert={formulaire}
        initial={{ materiels: [{ id: materiel.id, reference: materiel.reference, designation: materiel.designation }] }}
        onFermer={() => setFormulaire(false)}
      />
      <DetailReservation id={ouverte} onFermer={() => setOuverte(null)} />
    </div>
  );
}
