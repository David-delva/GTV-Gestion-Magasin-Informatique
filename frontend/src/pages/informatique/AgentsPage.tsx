import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Loader2, Pencil, Plus, Power, Printer, Search, Users } from "lucide-react";
import { agentsApi } from "@/api/informatique";
import { FicheAgentInfo, fichierFicheAffectation, PortraitAgentInfo } from "@/components/informatique/FicheAgentInfo";
import { useFiche } from "@/components/personne/useFiche";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { EnTeteTriable } from "@/components/TableauAvance";
import { BadgeActif } from "@/components/Badges";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { SERVICES_GTV, texteOuNull, useTelechargement } from "@/components/informatique/communs";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { Pagination } from "@/components/Pagination";
import { useToast } from "@/components/Toast";
import { useTri } from "@/lib/tri";
import { useDebounce } from "@/lib/useDebounce";
import type { Agent, AgentIn } from "@/types";

const PAGE_SIZE = 20;
const CHAMPS = ["nom_complet", "matricule", "service", "fonction", "bureau", "email", "telephone"] as const;
type Saisie = Record<(typeof CHAMPS)[number], string>;

function versSaisie(a?: Agent): Saisie {
  return {
    nom_complet: a?.nom_complet ?? "",
    matricule: a?.matricule ?? "",
    service: a?.service ?? "",
    fonction: a?.fonction ?? "",
    bureau: a?.bureau ?? "",
    email: a?.email ?? "",
    telephone: a?.telephone ?? "",
  };
}

/** Agents de Gabon Télévision à qui les équipements sont affectés ou prêtés. Ils ne se connectent pas. */
export function AgentsPage() {
  const { peut } = useAuth();
  const gestion = peut("informatique.gestion");
  const peutExporter = peut("informatique.exports");
  const { enCours, lancer } = useTelechargement();
  const ficheAgent = (a: Agent) => {
    const [adresse, nom] = fichierFicheAffectation(a);
    return lancer(adresse, {}, nom);
  };
  const { fiche, ouvrirFiche, fermerFiche } = useFiche();
  const [service, setService] = useState("");
  const [presence, setPresence] = useState<"1" | "0" | "">("");
  const toast = useToast();
  const queryClient = useQueryClient();
  const [paramsUrl] = useSearchParams();
  // Recherche reçue de la palette Ctrl+K (?q=)
  const [recherche, setRecherche] = useState(() => paramsUrl.get("q") ?? "");
  const q = useDebounce(recherche, 300);
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));
  const [formulaire, setFormulaire] = useState<{ cible?: Agent; saisie: Saisie } | null>(null);
  const [cibleStatut, setCibleStatut] = useState<Agent | null>(null);

  useEffect(() => setPage(1), [q, service, presence]);

  const actif = presence === "" ? undefined : presence === "1";
  const { data, isLoading, error } = useQuery({
    queryKey: ["info-agents", q, service, presence, page, tri.valeur],
    queryFn: () => agentsApi.lister({ q, service: service || undefined, actif, tri: tri.valeur, page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });
  // Services réellement saisis (champ libre), pour le filtre
  const services = useQuery({
    queryKey: ["info-agents", "services"],
    queryFn: async () => {
      const { items } = await agentsApi.lister({ page_size: 500 });
      return [...new Set(items.map((a) => a.service).filter((v): v is string => !!v))].sort((x, y) => x.localeCompare(y, "fr"));
    },
  });

  const invalider = () => queryClient.invalidateQueries({ queryKey: ["info-agents"] });

  const enregistrer = useMutation({
    mutationFn: async (f: { cible?: Agent; saisie: Saisie }) => {
      const payload: AgentIn = {
        nom_complet: f.saisie.nom_complet.trim(),
        matricule: texteOuNull(f.saisie.matricule),
        service: texteOuNull(f.saisie.service),
        fonction: texteOuNull(f.saisie.fonction),
        bureau: texteOuNull(f.saisie.bureau),
        email: texteOuNull(f.saisie.email),
        telephone: texteOuNull(f.saisie.telephone),
      };
      return f.cible ? agentsApi.modifier(f.cible.id, payload) : agentsApi.creer(payload);
    },
    onSuccess: async (a, f) => {
      toast.succes("Agent enregistré.");
      setFormulaire(null);
      await invalider();
      // Nouvel agent : sa fiche s'ouvre pour poser la photo
      if (!f.cible) ouvrirFiche(a.id);
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const basculer = useMutation({
    mutationFn: (a: Agent) => agentsApi.modifier(a.id, { actif: !a.actif }),
    onSuccess: async (a) => {
      toast.succes(a.actif ? "Agent réactivé." : "Agent désactivé.");
      setCibleStatut(null);
      await invalider();
    },
    onError: (e) => {
      toast.erreur(messageErreur(e));
      setCibleStatut(null);
    },
  });

  const s = formulaire?.saisie;
  const maj = (cle: keyof Saisie, v: string) => setFormulaire((f) => (f ? { ...f, saisie: { ...f.saisie, [cle]: v } } : f));
  const emailValide = !s || s.email.trim() === "" || /^[^\s@]+@[^\s@]+$/.test(s.email.trim());

  return (
    <div>
      <EnTetePage
        titre="Agents"
        sousTitre="Personnel qui reçoit les équipements. Un agent n'a pas d'accès à l'application."
        actions={
          <>
            {peutExporter && (
              <button
                type="button"
                className="btn-secondary"
                disabled={enCours !== null}
                onClick={() => lancer("/informatique/agents/fiches.pdf", {}, "fiches_affectation.pdf")}
                title="Une fiche par agent qui détient du matériel, chacune sur sa page, prête à signer"
              >
                {enCours === "/informatique/agents/fiches.pdf" ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <FileText className="h-4 w-4 text-red-600" />
                )}
                Toutes les fiches (PDF)
              </button>
            )}
            {gestion && (
              <button type="button" className="btn-primary" onClick={() => setFormulaire({ saisie: versSaisie() })}>
                <Plus className="h-4 w-4" /> Nouvel agent
              </button>
            )}
          </>
        }
      />

      <div className="barre-filtres mb-4 flex flex-wrap justify-end gap-2">
        <select className="input w-44" aria-label="Service" value={service} onChange={(e) => setService(e.target.value)}>
          <option value="">Tous les services</option>
          {(services.data ?? []).map((v) => (
            <option key={v} value={v}>
              {v}
            </option>
          ))}
        </select>
        <select className="input w-44" aria-label="Présence" value={presence} onChange={(e) => setPresence(e.target.value as "1" | "0" | "")}>
          <option value="">Tous les agents</option>
          <option value="1">Actifs</option>
          <option value="0">Désactivés</option>
        </select>
        <div className="relative w-72">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input pl-9" placeholder="Nom, matricule, service…" value={recherche} onChange={(e) => setRecherche(e.target.value)} />
        </div>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide icone={<Users className="h-10 w-10" />} titre="Aucun agent" description={q || service || presence ? "Modifiez la recherche ou les filtres." : undefined} />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <EnTeteTriable champ="nom_complet" tri={tri}>Nom</EnTeteTriable>
                    <EnTeteTriable champ="service" tri={tri}>Service / fonction</EnTeteTriable>
                    <th>Bureau</th>
                    <th>Contact</th>
                    <th>Équipements</th>
                    <EnTeteTriable champ="actif" tri={tri}>Statut</EnTeteTriable>
                    {(gestion || peutExporter) && <th />}
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((a) => (
                    <tr key={a.id} className={`cursor-pointer ${a.actif ? "" : "opacity-60"}`} onClick={() => ouvrirFiche(a.id)}>
                      <td>
                        <div className="flex items-center gap-3">
                          <PortraitAgentInfo a={a} className="h-10 w-8 shrink-0 rounded-md text-xs" />
                          <div className="min-w-0">
                            <button type="button" className="text-left font-medium text-brand-700 hover:underline">
                              {a.nom_complet}
                            </button>
                            {a.matricule && <div className="text-xs text-slate-500">Mle {a.matricule}</div>}
                          </div>
                        </div>
                      </td>
                      <td className="max-w-[12rem] text-sm">
                        <div className="truncate">{a.service || "—"}</div>
                        {a.fonction && <div className="truncate text-xs text-slate-500" title={a.fonction}>{a.fonction}</div>}
                      </td>
                      <td className="max-w-[8rem] truncate text-sm" title={a.bureau ?? undefined}>{a.bureau ?? "—"}</td>
                      <td className="max-w-[12rem] text-sm">
                        <div className="truncate">{a.telephone || "—"}</div>
                        {a.email && <div className="truncate text-xs text-slate-500" title={a.email}>{a.email}</div>}
                      </td>
                      <td className="text-sm">
                        {a.nb_equipements > 0 ? (
                          <Link to={`/informatique/equipements?agent=${a.id}`} className="text-brand-700 hover:underline" onClick={(e) => e.stopPropagation()}>
                            {a.nb_equipements}
                          </Link>
                        ) : (
                          0
                        )}
                      </td>
                      <td>
                        <BadgeActif actif={a.actif} />
                      </td>
                      {(gestion || peutExporter) && (
                        <td className="text-right" onClick={(e) => e.stopPropagation()}>
                          <div className="inline-flex gap-1">
                            {peutExporter && (
                              <button
                                type="button"
                                className="btn-ghost btn-sm"
                                title="Fiche individuelle d'affectation (PDF à imprimer et faire signer)"
                                aria-label={`Fiche d'affectation de ${a.nom_complet}`}
                                disabled={enCours !== null}
                                onClick={() => ficheAgent(a)}
                              >
                                {enCours === `/informatique/agents/${a.id}/fiche.pdf` ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : (
                                  <Printer className="h-4 w-4" />
                                )}
                              </button>
                            )}
                            {gestion && (
                              <>
                                <button type="button" className="btn-ghost btn-sm" title="Modifier" onClick={() => setFormulaire({ cible: a, saisie: versSaisie(a) })}>
                                  <Pencil className="h-4 w-4" />
                                </button>
                                <button
                                  type="button"
                                  className={`btn-ghost btn-sm ${a.actif ? "text-red-600" : "text-emerald-600"}`}
                                  title={a.actif ? "Désactiver" : "Réactiver"}
                                  onClick={() => setCibleStatut(a)}
                                >
                                  <Power className="h-4 w-4" />
                                </button>
                              </>
                            )}
                          </div>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPage={setPage} />
          </>
        )}
      </div>

      {/* Avant le formulaire : « Modifier » depuis la fiche l'affiche par-dessus */}
      {fiche !== null && (
        <FicheAgentInfo key={fiche} agentId={fiche} onFermer={fermerFiche} onModifier={(a) => setFormulaire({ cible: a, saisie: versSaisie(a) })} />
      )}

      <Modal
        ouvert={formulaire !== null}
        titre={formulaire?.cible ? `Modifier ${formulaire.cible.nom_complet}` : "Nouvel agent"}
        onFermer={() => setFormulaire(null)}
        largeur="md"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={() => setFormulaire(null)} disabled={enregistrer.isPending}>
              Annuler
            </button>
            <button
              type="button"
              className="btn-primary"
              disabled={!s || !s.nom_complet.trim() || !emailValide || enregistrer.isPending}
              onClick={() => formulaire && enregistrer.mutate(formulaire)}
            >
              Enregistrer
            </button>
          </>
        }
      >
        {s && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Champ label="Nom complet" requis className="md:col-span-2">
              <input autoFocus className="input" value={s.nom_complet} onChange={(e) => maj("nom_complet", e.target.value)} maxLength={150} />
            </Champ>
            <Champ label="Matricule">
              <input className="input" value={s.matricule} onChange={(e) => maj("matricule", e.target.value)} maxLength={50} />
            </Champ>
            <Champ label="Service">
              <input className="input" list="services-agents" value={s.service} onChange={(e) => maj("service", e.target.value)} maxLength={100} />
              <datalist id="services-agents">
                {SERVICES_GTV.map((v) => (
                  <option key={v} value={v} />
                ))}
              </datalist>
            </Champ>
            <Champ label="Fonction">
              <input className="input" value={s.fonction} onChange={(e) => maj("fonction", e.target.value)} maxLength={100} />
            </Champ>
            <Champ label="Bureau">
              <input className="input" value={s.bureau} onChange={(e) => maj("bureau", e.target.value)} maxLength={100} />
            </Champ>
            <Champ label="Téléphone">
              <input className="input" value={s.telephone} onChange={(e) => maj("telephone", e.target.value)} maxLength={30} />
            </Champ>
            <Champ label="E-mail" erreur={emailValide ? undefined : "Adresse e-mail invalide."}>
              <input type="email" className="input" value={s.email} onChange={(e) => maj("email", e.target.value)} maxLength={150} />
            </Champ>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        ouvert={cibleStatut !== null}
        titre={cibleStatut?.actif ? "Désactiver cet agent ?" : "Réactiver cet agent ?"}
        danger={cibleStatut?.actif}
        libelleConfirmer={cibleStatut?.actif ? "Désactiver" : "Réactiver"}
        enCours={basculer.isPending}
        message={
          cibleStatut
            ? cibleStatut.actif
              ? `${cibleStatut.nom_complet} ne sera plus proposé pour les affectations. L'historique est conservé.`
              : `${cibleStatut.nom_complet} sera de nouveau proposé pour les affectations.`
            : ""
        }
        onAnnuler={() => setCibleStatut(null)}
        onConfirmer={() => cibleStatut && basculer.mutate(cibleStatut)}
      />
    </div>
  );
}
