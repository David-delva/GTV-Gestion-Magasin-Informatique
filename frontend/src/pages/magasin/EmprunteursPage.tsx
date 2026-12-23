import { useSearchParams } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Power, Search, Users } from "lucide-react";
import { emprunteursApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { EnTeteTriable } from "@/components/TableauAvance";
import { BadgeActif } from "@/components/Badges";
import { EmprunteurForm } from "@/components/EmprunteurForm";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { Pagination } from "@/components/Pagination";
import { useToast } from "@/components/Toast";
import { useTri } from "@/lib/tri";
import { useDebounce } from "@/lib/useDebounce";
import type { Emprunteur, EmprunteurPayload } from "@/types";

/** Personnel qui emprunte du matériel au Magasin. Les comptes de connexion sont gérés par le Super Admin. */
export function EmprunteursPage() {
  const { peut } = useAuth();
  const gestion = peut("magasin.emprunteurs");
  const toast = useToast();
  const queryClient = useQueryClient();
  const [paramsUrl] = useSearchParams();
  // Recherche reçue de la palette Ctrl+K (?q=)
  const [saisie, setSaisie] = useState(() => paramsUrl.get("q") ?? "");
  const q = useDebounce(saisie, 300);
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));
  const [formulaire, setFormulaire] = useState<{ ouvert: boolean; cible?: Emprunteur }>({ ouvert: false });
  const [cibleStatut, setCibleStatut] = useState<Emprunteur | null>(null);

  useEffect(() => setPage(1), [q]);

  const { data, isLoading, error } = useQuery({
    queryKey: ["emprunteurs", q, page, tri.valeur],
    queryFn: () => emprunteursApi.lister({ q, tri: tri.valeur, page, page_size: 20 }),
    placeholderData: keepPreviousData,
  });

  const invalider = () => queryClient.invalidateQueries({ queryKey: ["emprunteurs"] });

  const enregistrer = async (payload: EmprunteurPayload) => {
    try {
      if (formulaire.cible) {
        await emprunteursApi.modifier(formulaire.cible.id, payload);
        toast.succes("Modifications enregistrées.");
      } else {
        await emprunteursApi.creer(payload);
        toast.succes("Emprunteur ajouté.");
      }
      await invalider();
      setFormulaire({ ouvert: false });
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  const basculerStatut = useMutation({
    mutationFn: (u: Emprunteur) => emprunteursApi.modifier(u.id, { actif: !u.actif }),
    onSuccess: async (u) => {
      toast.succes(u.actif ? "Emprunteur réactivé." : "Emprunteur désactivé.");
      setCibleStatut(null);
      await invalider();
    },
    onError: (e) => {
      toast.erreur(messageErreur(e));
      setCibleStatut(null);
    },
  });

  return (
    <div>
      <EnTetePage
        titre="Emprunteurs"
        sousTitre="Personnel qui emprunte du matériel au Magasin. Un emprunteur n'a pas d'accès à l'application."
        actions={
          gestion && (
            <button type="button" className="btn-primary" onClick={() => setFormulaire({ ouvert: true })}>
              <Plus className="h-4 w-4" /> Nouvel emprunteur
            </button>
          )
        }
      />

      <div className="barre-filtres mb-4 flex justify-end">
        <div className="relative w-80">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Rechercher (nom, service, téléphone…)"
            value={saisie}
            onChange={(e) => setSaisie(e.target.value)}
          />
        </div>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide
            icone={<Users className="h-10 w-10" />}
            titre="Aucun emprunteur"
            description={q ? "Modifiez la recherche." : undefined}
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <EnTeteTriable champ="nom_complet" tri={tri}>Nom</EnTeteTriable>
                    <EnTeteTriable champ="service" tri={tri}>Service</EnTeteTriable>
                    <EnTeteTriable champ="telephone" tri={tri}>Téléphone</EnTeteTriable>
                    <EnTeteTriable champ="email" tri={tri}>E-mail</EnTeteTriable>
                    <EnTeteTriable champ="actif" tri={tri}>Statut</EnTeteTriable>
                    {gestion && <th />}
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((u) => (
                    <tr key={u.id} className={!u.actif ? "opacity-60" : undefined}>
                      <td className="font-medium text-slate-800">{u.nom_complet}</td>
                      <td>{u.service ?? "—"}</td>
                      <td>{u.telephone ?? "—"}</td>
                      <td>{u.email ?? "—"}</td>
                      <td>
                        <BadgeActif actif={u.actif} />
                      </td>
                      {gestion && (
                        <td className="text-right">
                          <div className="inline-flex gap-1">
                            <button
                              type="button"
                              className="btn-ghost btn-sm"
                              title="Modifier"
                              onClick={() => setFormulaire({ ouvert: true, cible: u })}
                            >
                              <Pencil className="h-4 w-4" />
                            </button>
                            <button
                              type="button"
                              className={`btn-ghost btn-sm ${u.actif ? "text-red-600" : "text-emerald-600"}`}
                              title={u.actif ? "Désactiver" : "Réactiver"}
                              onClick={() => setCibleStatut(u)}
                            >
                              <Power className="h-4 w-4" />
                            </button>
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </>
        )}
      </div>

      <Modal
        ouvert={formulaire.ouvert}
        titre={formulaire.cible ? `Modifier ${formulaire.cible.nom_complet}` : "Nouvel emprunteur"}
        onFermer={() => setFormulaire({ ouvert: false })}
      >
        {formulaire.ouvert && (
          <EmprunteurForm
            key={formulaire.cible?.id ?? "nouveau"}
            initial={formulaire.cible}
            onValider={enregistrer}
            onAnnuler={() => setFormulaire({ ouvert: false })}
          />
        )}
      </Modal>

      <ConfirmDialog
        ouvert={cibleStatut !== null}
        titre={cibleStatut?.actif ? "Désactiver cet emprunteur ?" : "Réactiver cet emprunteur ?"}
        danger={cibleStatut?.actif ?? false}
        enCours={basculerStatut.isPending}
        libelleConfirmer={cibleStatut?.actif ? "Désactiver" : "Réactiver"}
        message={
          cibleStatut?.actif
            ? `${cibleStatut.nom_complet} ne pourra plus emprunter de matériel. L'historique est conservé.`
            : `${cibleStatut?.nom_complet ?? ""} pourra de nouveau emprunter du matériel.`
        }
        onAnnuler={() => setCibleStatut(null)}
        onConfirmer={() => cibleStatut && basculerStatut.mutate(cibleStatut)}
      />
    </div>
  );
}
