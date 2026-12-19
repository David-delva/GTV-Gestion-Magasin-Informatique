import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardCheck, Play } from "lucide-react";
import { inventairesInfoApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { formatDateHeure } from "@/lib/format";

const lien = (ref: string) => `/informatique/inventaires/${encodeURIComponent(ref)}`;

/** Inventaires du parc : pointage des équipements par scan, emplacements constatés, manquants. */
export function InventairesInfoPage() {
  const { peut } = useAuth();
  const peutGerer = peut("informatique.inventaire");
  const toast = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [ouvert, setOuvert] = useState(false);
  const [remarque, setRemarque] = useState("");

  const { data, isLoading, error } = useQuery({ queryKey: ["info-inventaires"], queryFn: inventairesInfoApi.lister });
  const enCours = data?.find((i) => i.statut === "ouvert");

  const demarrer = useMutation({
    mutationFn: () => inventairesInfoApi.demarrer(remarque.trim() || null),
    onSuccess: async (inv) => {
      await queryClient.invalidateQueries({ queryKey: ["info-inventaires"] });
      setOuvert(false);
      setRemarque("");
      navigate(lien(inv.reference));
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  return (
    <div>
      <EnTetePage
        titre="Inventaire du parc"
        sousTitre="Scannez chaque équipement sur place : présence, emplacement constaté, doublons."
        actions={
          peutGerer &&
          (enCours ? (
            <Link to={lien(enCours.reference)} className="btn-primary">
              <ClipboardCheck className="h-4 w-4" /> Reprendre l'inventaire en cours
            </Link>
          ) : (
            <button type="button" className="btn-primary" onClick={() => setOuvert(true)}>
              <Play className="h-4 w-4" /> Nouvel inventaire
            </button>
          ))
        }
      />

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.length === 0 ? (
          <EtatVide icone={<ClipboardCheck className="h-10 w-10" />} titre="Aucun inventaire" description="Démarrez un inventaire puis scannez chaque équipement." />
        ) : (
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Inventaire</th>
                  <th>Début</th>
                  <th>Fin</th>
                  <th>Ouvert par</th>
                  <th>Présents</th>
                  <th>Manquants</th>
                  <th>Emplacements différents</th>
                  <th>Doublons</th>
                </tr>
              </thead>
              <tbody>
                {data.map((i) => (
                  <tr key={i.id}>
                    <td>
                      <Link to={lien(i.reference)} className="font-medium text-brand-700 hover:underline">
                        {i.reference}
                      </Link>
                      {i.statut === "ouvert" && (
                        <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">En cours</span>
                      )}
                    </td>
                    <td>{formatDateHeure(i.debut)}</td>
                    <td>{formatDateHeure(i.fin)}</td>
                    <td>{i.ouvert_par ?? "—"}</td>
                    <td>
                      {i.nb_presents} / {i.nb_attendus}
                    </td>
                    <td className={i.statut === "cloture" && i.nb_manquants > 0 ? "font-semibold text-red-600" : undefined}>
                      {i.statut === "cloture" ? i.nb_manquants : "—"}
                    </td>
                    <td className={i.nb_emplacements_differents > 0 ? "font-semibold text-orange-600" : undefined}>{i.nb_emplacements_differents}</td>
                    <td>{i.nb_doublons}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        ouvert={ouvert}
        titre="Nouvel inventaire du parc"
        onFermer={() => setOuvert(false)}
        largeur="sm"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={() => setOuvert(false)} disabled={demarrer.isPending}>
              Annuler
            </button>
            <button type="button" className="btn-primary" onClick={() => demarrer.mutate()} disabled={demarrer.isPending}>
              Démarrer
            </button>
          </>
        }
      >
        <p className="mb-3 text-sm text-slate-600">
          Tous les équipements sont attendus, sauf les réformés et ceux en prêt. Un seul inventaire peut être ouvert à la fois.
        </p>
        <Champ label="Remarque" aide="Par exemple : bâtiment ou étage concerné.">
          <input className="input" value={remarque} onChange={(e) => setRemarque(e.target.value)} maxLength={1000} />
        </Champ>
      </Modal>
    </div>
  );
}
