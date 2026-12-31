import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, CalendarRange, Loader2, LogOut, Plus, Search } from "lucide-react";
import { reservationsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeReservation } from "@/components/Badges";
import { BoutonsExport } from "@/components/BoutonsExport";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { EnTeteTriable } from "@/components/TableauAvance";
import { useToast } from "@/components/Toast";
import { DetailReservation, peutSortir } from "@/components/reservations/DetailReservation";
import { FormulaireReservation } from "@/components/reservations/FormulaireReservation";
import { formatDateHeure, LIBELLES_STATUT_RESERVATION } from "@/lib/format";
import { useTri } from "@/lib/tri";
import { useDebounce } from "@/lib/useDebounce";
import type { Reservation, StatutReservation } from "@/types";

const PAGE_SIZE = 20;
const STATUTS: StatutReservation[] = ["confirmee", "non_honoree", "honoree", "annulee"];

export function ReservationsPage() {
  const { peut } = useAuth();
  const peutGerer = peut("magasin.reservations");
  const toast = useToast();
  const queryClient = useQueryClient();
  const [saisie, setSaisie] = useState("");
  const [page, setPage] = useState(1);
  const [params, setParams] = useSearchParams();
  const [statut, setStatut] = useState<StatutReservation | "a_venir" | "">(
    () => (params.get("statut") as StatutReservation | null) ?? "a_venir",
  );
  // Ouverture depuis la palette Ctrl+K : ?ouvrir=<id> ou ?nouvelle=1
  const [nouvelle, setNouvelle] = useState(() => params.get("nouvelle") === "1");
  const [ouverte, setOuverte] = useState<number | null>(() => (params.get("ouvrir") ? Number(params.get("ouvrir")) : null));
  // Aussi quand l'écran est déjà ouvert : la palette change seulement l'adresse
  useEffect(() => {
    if (!params.has("ouvrir") && !params.has("nouvelle") && !params.has("statut")) return;
    if (params.get("ouvrir")) {
      // Une fiche demandée (palette, notification) remplace le formulaire éventuellement ouvert.
      setNouvelle(false);
      setOuverte(Number(params.get("ouvrir")));
    }
    if (params.get("nouvelle") === "1") setNouvelle(true);
    if (params.get("statut")) setStatut(params.get("statut") as StatutReservation);
    const p = new URLSearchParams(params);
    p.delete("ouvrir");
    p.delete("nouvelle");
    p.delete("statut");
    setParams(p, { replace: true });
  }, [params, setParams]);
  const [sortieEnCours, setSortieEnCours] = useState<number | null>(null);
  const q = useDebounce(saisie, 300);
  const tri = useTri(useCallback(() => setPage(1), []));

  useEffect(() => setPage(1), [q, statut]);

  const filtres = {
    q,
    statut: statut === "a_venir" ? "" : statut,
    a_venir: statut === "a_venir" ? true : undefined,
  };
  const { data, isLoading, error } = useQuery({
    queryKey: ["reservations", "liste", { ...filtres, page, tri: tri.valeur }],
    queryFn: () => reservationsApi.lister({ ...filtres, tri: tri.valeur, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });

  const sortir = async (r: Reservation) => {
    setSortieEnCours(r.id);
    try {
      const res = await reservationsApi.honorer(r.id);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["reservations"] }),
        queryClient.invalidateQueries({ queryKey: ["materiels"] }),
        queryClient.invalidateQueries({ queryKey: ["mouvements"] }),
      ]);
      if (res.erreurs.length) {
        toast.avertissement(`${res.mouvements.length} sorti(s), ${res.erreurs.length} impossible(s).`, {
          detail: res.erreurs.map((e) => `${e.reference} : ${e.message}`).join(" "),
        });
      } else {
        toast.succes(`${r.numero} : ${res.mouvements.length} matériel(s) sorti(s).`, { detail: r.emprunteur_nom });
      }
    } catch (e) {
      toast.erreur(messageErreur(e));
    } finally {
      setSortieEnCours(null);
    }
  };

  return (
    <div>
      <EnTetePage
        titre="Réservations"
        sousTitre={data ? `${data.total} réservation(s)` : undefined}
        actions={
          <>
            {peut("magasin.exports") && (
              <BoutonsExport url="/magasin/exports/reservations" params={{ q, statut: filtres.statut }} nom="reservations" />
            )}
            <Link to="/magasin/planning" className="btn-secondary">
              <CalendarRange className="h-4 w-4" /> Planning
            </Link>
            {peutGerer && (
              <button type="button" className="btn-primary" onClick={() => setNouvelle(true)}>
                <Plus className="h-4 w-4" /> Nouvelle réservation
              </button>
            )}
          </>
        }
      />

      <div className="barre-grille card barre-liste mb-4 grid grid-cols-1 gap-3 p-4 sm:grid-cols-[1fr_220px]">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-5 w-5 text-slate-400" />
          <input
            value={saisie}
            onChange={(e) => setSaisie(e.target.value)}
            className="input pl-10"
            placeholder="Rechercher (n°, motif, emprunteur, matériel)…"
            aria-label="Rechercher une réservation"
          />
        </div>
        <select className="input" value={statut} onChange={(e) => setStatut(e.target.value as typeof statut)} aria-label="Statut">
          <option value="a_venir">À venir et en cours</option>
          <option value="">Toutes</option>
          {STATUTS.map((s) => (
            <option key={s} value={s}>
              {LIBELLES_STATUT_RESERVATION[s]}
            </option>
          ))}
        </select>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide
            icone={<CalendarClock className="h-10 w-10" />}
            titre="Aucune réservation"
            description={q || statut ? "Modifiez la recherche ou le filtre." : "Réservez le matériel d'un tournage à l'avance."}
            action={
              peutGerer ? (
                <button type="button" className="btn-primary" onClick={() => setNouvelle(true)}>
                  <Plus className="h-4 w-4" /> Nouvelle réservation
                </button>
              ) : undefined
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <EnTeteTriable champ="numero" tri={tri}>N°</EnTeteTriable>
                    <EnTeteTriable champ="date_debut" tri={tri}>Début</EnTeteTriable>
                    <EnTeteTriable champ="date_fin" tri={tri}>Fin</EnTeteTriable>
                    <EnTeteTriable champ="emprunteur" tri={tri}>Emprunteur</EnTeteTriable>
                    <EnTeteTriable champ="motif" tri={tri}>Motif</EnTeteTriable>
                    <th>Matériel</th>
                    <EnTeteTriable champ="statut" tri={tri}>Statut</EnTeteTriable>
                    <th className="w-px" aria-label="Actions" />
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((r) => (
                    <tr key={r.id} className="cursor-pointer" onClick={() => setOuverte(r.id)}>
                      <td>
                        <button type="button" className="font-medium text-brand-800 hover:underline" onClick={() => setOuverte(r.id)}>
                          {r.numero}
                        </button>
                      </td>
                      <td className="chiffres">{formatDateHeure(r.date_debut)}</td>
                      <td className="chiffres">{formatDateHeure(r.date_fin)}</td>
                      <td>
                        {r.emprunteur_nom}
                        {r.emprunteur_service && <div className="text-xs text-slate-500">{r.emprunteur_service}</div>}
                      </td>
                      <td className="w-full min-w-[10rem] max-w-0 truncate" title={r.motif}>
                        {r.motif}
                      </td>
                      <td className="max-w-[14rem] truncate" title={r.lignes.map((l) => l.reference).join(", ")}>
                        {r.nb_lignes === 1 ? r.lignes[0].reference : `${r.nb_lignes} matériels`}
                      </td>
                      <td>
                        <BadgeReservation statut={r.statut_calcule} />
                        {r.statut === "confirmee" && r.nb_sorties > 0 && (
                          <span className="ml-1 text-xs text-slate-500">
                            {r.nb_sorties}/{r.nb_lignes}
                          </span>
                        )}
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        {peutGerer && peutSortir(r) && (
                          <button
                            type="button"
                            className="btn-secondary btn-sm"
                            disabled={sortieEnCours !== null}
                            onClick={() => sortir(r)}
                            title="Enregistrer la sortie de tout le matériel réservé"
                          >
                            {sortieEnCours === r.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <LogOut className="h-3.5 w-3.5" />}
                            Sortir
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </>
        )}
      </div>

      <FormulaireReservation ouvert={nouvelle} onFermer={() => setNouvelle(false)} onEnregistree={(r) => setOuverte(r.id)} />
      <DetailReservation id={ouverte} onFermer={() => setOuverte(null)} />
    </div>
  );
}
