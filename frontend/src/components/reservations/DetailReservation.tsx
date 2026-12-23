import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, FileText, Loader2, LogOut, Pencil } from "lucide-react";
import { reservationsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtat, BadgeReservation } from "@/components/Badges";
import { Chargement, MessageErreur } from "@/components/Feedback";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { useTelechargement } from "@/components/informatique/communs";
import { FormulaireReservation } from "@/components/reservations/FormulaireReservation";
import { formatDateHeure } from "@/lib/format";
import type { Reservation } from "@/types";

const DEUX_JOURS = 2 * 86_400_000;

/** Une réservation peut être sortie de 2 jours avant son début jusqu'à sa fin. */
export function peutSortir(r: Reservation, maintenant = Date.now()): boolean {
  return (
    r.statut === "confirmee" &&
    r.nb_sorties < r.nb_lignes &&
    Date.parse(r.date_fin) > maintenant &&
    Date.parse(r.date_debut) - DEUX_JOURS <= maintenant
  );
}

/** Fiche d'une réservation : matériel, actions (sortir, liste de préparation, modifier, annuler). */
export function DetailReservation({ id, onFermer }: { id: number | null; onFermer: () => void }) {
  const { peut } = useAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const { enCours, lancer } = useTelechargement();
  const [modification, setModification] = useState(false);
  const [annulation, setAnnulation] = useState(false);
  const [motifAnnulation, setMotifAnnulation] = useState("");
  const [action, setAction] = useState<"sortie" | "annulation" | null>(null);
  const peutGerer = peut("magasin.reservations");

  const { data: r, error, isLoading } = useQuery({
    queryKey: ["reservations", "detail", id],
    queryFn: () => reservationsApi.detail(id as number),
    enabled: id !== null,
  });

  const rafraichir = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["reservations"] }),
      queryClient.invalidateQueries({ queryKey: ["materiels"] }),
      queryClient.invalidateQueries({ queryKey: ["mouvements"] }),
      queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
    ]);

  const sortir = async () => {
    if (!r) return;
    setAction("sortie");
    try {
      const res = await reservationsApi.honorer(r.id);
      await rafraichir();
      if (res.erreurs.length === 0) {
        toast.succes(`${res.mouvements.length} matériel(s) sorti(s) pour ${r.emprunteur_nom}.`, {
          detail: `Retour prévu le ${formatDateHeure(r.date_fin)}.`,
        });
      } else {
        toast.avertissement(`${res.mouvements.length} sorti(s), ${res.erreurs.length} impossible(s).`, {
          detail: res.erreurs.map((e) => `${e.reference} : ${e.message}`).join(" "),
        });
      }
    } catch (e) {
      toast.erreur(messageErreur(e));
    } finally {
      setAction(null);
    }
  };

  const annuler = async () => {
    if (!r) return;
    setAction("annulation");
    try {
      await reservationsApi.annuler(r.id, motifAnnulation.trim());
      await rafraichir();
      toast.info(`Réservation ${r.numero} annulée : le matériel est libéré.`);
      setAnnulation(false);
    } catch (e) {
      toast.erreur(messageErreur(e));
    } finally {
      setAction(null);
    }
  };

  const modifiable = r && r.statut === "confirmee" && r.nb_sorties === 0;

  return (
    <>
      <Modal
        ouvert={id !== null && !modification}
        titre={r ? `Réservation ${r.numero}` : "Réservation"}
        onFermer={onFermer}
        largeur="lg"
        pied={
          r && (
            <>
              {peut("magasin.exports") && (
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={enCours !== null}
                  onClick={() => lancer(`/magasin/reservations/${r.id}/preparation.pdf`, {}, `preparation_${r.numero}.pdf`)}
                >
                  {enCours ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4 text-red-600" />}
                  Liste de préparation
                </button>
              )}
              {peutGerer && r.statut === "confirmee" && (
                <button type="button" className="btn-secondary" onClick={() => setAnnulation(true)} disabled={action !== null}>
                  <Ban className="h-4 w-4" /> Annuler la réservation
                </button>
              )}
              {peutGerer && modifiable && (
                <button type="button" className="btn-secondary" onClick={() => setModification(true)}>
                  <Pencil className="h-4 w-4" /> Modifier
                </button>
              )}
              {peutGerer && peutSortir(r) && (
                <button type="button" className="btn-primary" onClick={sortir} disabled={action !== null}>
                  {action === "sortie" ? <Loader2 className="h-4 w-4 animate-spin" /> : <LogOut className="h-4 w-4" />}
                  Sortir maintenant
                </button>
              )}
            </>
          )
        }
      >
        {isLoading && <Chargement />}
        {error && <MessageErreur message={messageErreur(error)} />}
        {r && (
          <div className="space-y-4">
            <dl className="grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-[8rem_1fr]">
              <dt className="text-slate-500">Statut</dt>
              <dd>
                <BadgeReservation statut={r.statut_calcule} />
                {r.statut === "confirmee" && r.nb_sorties > 0 && (
                  <span className="ml-2 text-xs text-slate-500">
                    {r.nb_sorties}/{r.nb_lignes} sorti(s)
                  </span>
                )}
              </dd>
              <dt className="text-slate-500">Emprunteur</dt>
              <dd className="font-medium">
                {r.emprunteur_nom}
                {(r.emprunteur_service || r.emprunteur_telephone) && (
                  <span className="font-normal text-slate-500"> · {[r.emprunteur_service, r.emprunteur_telephone].filter(Boolean).join(" · ")}</span>
                )}
              </dd>
              <dt className="text-slate-500">Période</dt>
              <dd className="chiffres">
                du {formatDateHeure(r.date_debut)} au {formatDateHeure(r.date_fin)}
              </dd>
              <dt className="text-slate-500">Motif</dt>
              <dd className="break-words">{r.motif}</dd>
              {r.remarque && (
                <>
                  <dt className="text-slate-500">Remarque</dt>
                  <dd className="whitespace-pre-line break-words">{r.remarque}</dd>
                </>
              )}
              <dt className="text-slate-500">Créée</dt>
              <dd>
                le {formatDateHeure(r.created_at)} par {r.cree_par ?? "—"}
              </dd>
              {r.statut === "annulee" && (
                <>
                  <dt className="text-slate-500">Annulée</dt>
                  <dd>
                    par {r.annulee_par ?? "—"}
                    {r.motif_annulation && ` : ${r.motif_annulation}`}
                  </dd>
                </>
              )}
            </dl>
            <div className="overflow-hidden rounded border border-slate-200">
              <table className="table-base">
                <thead>
                  <tr>
                    <th>Référence</th>
                    <th>Désignation</th>
                    <th>Emplacement</th>
                    <th>État</th>
                    <th>Sortie</th>
                  </tr>
                </thead>
                <tbody>
                  {r.lignes.map((l) => (
                    <tr key={l.id}>
                      <td>
                        <Link to={`/magasin/materiels/${l.materiel_id}`} className="text-brand-800 hover:underline" onClick={onFermer}>
                          {l.reference}
                        </Link>
                      </td>
                      <td className="max-w-[16rem] truncate" title={l.designation}>
                        {l.designation}
                      </td>
                      <td>{l.emplacement ?? "—"}</td>
                      <td>
                        <BadgeEtat etat={l.etat as Parameters<typeof BadgeEtat>[0]["etat"]} />
                      </td>
                      <td>{l.mouvement_id ? <span className="text-emerald-700">Bon n° {l.mouvement_id}</span> : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>

      <Modal
        ouvert={annulation}
        titre="Annuler la réservation"
        onFermer={() => setAnnulation(false)}
        largeur="sm"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={() => setAnnulation(false)}>
              Retour
            </button>
            <button type="button" className="btn-danger" onClick={annuler} disabled={action !== null}>
              {action === "annulation" && <Loader2 className="h-4 w-4 animate-spin" />} Annuler la réservation
            </button>
          </>
        }
      >
        <p className="mb-3 text-sm text-slate-600">Le matériel réservé redevient disponible pour d'autres équipes. Le matériel déjà sorti reste en prêt.</p>
        <label className="label" htmlFor="motif-annulation">
          Motif (facultatif)
        </label>
        <input id="motif-annulation" className="input" value={motifAnnulation} onChange={(e) => setMotifAnnulation(e.target.value)} placeholder="Ex. tournage reporté" />
      </Modal>

      <FormulaireReservation ouvert={modification} reservation={r} onFermer={() => setModification(false)} />
    </>
  );
}
