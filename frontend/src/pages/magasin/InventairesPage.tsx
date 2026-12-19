import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardCheck, Play } from "lucide-react";
import { inventairesApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { formatDateHeure } from "@/lib/format";

export function InventairesPage() {
  const { peut } = useAuth();
  const peutGerer = peut("magasin.inventaire");
  const toast = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [ouvert, setOuvert] = useState(false);
  const [remarque, setRemarque] = useState("");

  const { data, isLoading, error } = useQuery({ queryKey: ["inventaires"], queryFn: inventairesApi.lister });
  const enCours = data?.find((i) => !i.cloture);

  const demarrer = useMutation({
    mutationFn: () => inventairesApi.demarrer(remarque.trim() || null),
    onSuccess: async (inv) => {
      await queryClient.invalidateQueries({ queryKey: ["inventaires"] });
      setOuvert(false);
      setRemarque("");
      navigate(`/magasin/inventaires/${encodeURIComponent(inv.reference_session)}`);
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  return (
    <div>
      <EnTetePage
        titre="Inventaire"
        sousTitre="Pointage physique du magasin à la douchette : présents, manquants et écarts d'état."
        actions={
          peutGerer &&
          (enCours ? (
            <Link to={`/magasin/inventaires/${encodeURIComponent(enCours.reference_session)}`} className="btn-primary">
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
          <EtatVide
            icone={<ClipboardCheck className="h-10 w-10" />}
            titre="Aucun inventaire"
            description="Démarrez un inventaire puis scannez chaque matériel présent dans le magasin."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Inventaire</th>
                  <th>Début</th>
                  <th>Fin</th>
                  <th>Responsable</th>
                  <th>Présents</th>
                  <th>Manquants</th>
                  <th>En prêt</th>
                  <th>Écarts</th>
                </tr>
              </thead>
              <tbody>
                {data.map((i) => (
                  <tr key={i.reference_session}>
                    <td>
                      <Link
                        to={`/magasin/inventaires/${encodeURIComponent(i.reference_session)}`}
                        className="font-medium text-brand-700 hover:underline"
                      >
                        {i.reference_session}
                      </Link>
                      {!i.cloture && (
                        <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                          En cours
                        </span>
                      )}
                    </td>
                    <td>{formatDateHeure(i.debut)}</td>
                    <td>{formatDateHeure(i.fin)}</td>
                    <td>{i.observateur ?? "—"}</td>
                    <td>
                      {i.nb_presents} / {i.nb_attendus}
                    </td>
                    <td className={i.cloture && i.nb_manquants > 0 ? "font-semibold text-red-600" : undefined}>
                      {i.cloture ? i.nb_manquants : "—"}
                    </td>
                    <td>{i.nb_en_pret}</td>
                    <td className={i.nb_ecarts > 0 ? "font-semibold text-orange-600" : undefined}>{i.nb_ecarts}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        ouvert={ouvert}
        titre="Nouvel inventaire"
        onFermer={() => setOuvert(false)}
        largeur="sm"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={() => setOuvert(false)}>
              Annuler
            </button>
            <button type="button" className="btn-primary" onClick={() => demarrer.mutate()} disabled={demarrer.isPending}>
              <Play className="h-4 w-4" /> Démarrer
            </button>
          </>
        }
      >
        <div className="space-y-3 text-sm text-slate-600">
          <p>
            Scannez ensuite chaque matériel présent dans le magasin. À la clôture, le matériel non scanné sera noté
            manquant (sauf s'il est en prêt).
          </p>
          <Champ label="Remarque (facultatif)">
            <input
              className="input"
              placeholder="Inventaire annuel, contrôle trimestriel…"
              value={remarque}
              onChange={(e) => setRemarque(e.target.value)}
            />
          </Champ>
        </div>
      </Modal>
    </div>
  );
}
