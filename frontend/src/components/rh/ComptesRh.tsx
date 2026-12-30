import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { KeyRound, Link2, Pencil, Plus, Power } from "lucide-react";
import { comptesRhApi, personnelApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeActif, BadgeRole } from "@/components/Badges";
import { Champ } from "@/components/Champ";
import { Chargement, MessageErreur } from "@/components/Feedback";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { SelectRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import { formatDateHeure, libelleRole } from "@/lib/format";
import { AIDE_MOT_DE_PASSE, nouveauMotDePasse } from "@/lib/motDePasse";
import type { CompteRhOut } from "@/types";
import { useActualiserRh } from "./communs";

type Role = "gestionnaire_rh" | "chef_service";
const ROLES: Role[] = ["gestionnaire_rh", "chef_service"];

function useChoixAgents() {
  const { data } = useQuery({
    queryKey: ["rh", "personnel", "choix"],
    queryFn: () => personnelApi.lister({ actif: true, page_size: 500 }),
  });
  return (data?.items ?? []).map((a) => ({
    valeur: a.id,
    libelle: a.nom_complet,
    detail: [a.matricule, a.service_nom].filter(Boolean).join(" · "),
  }));
}

function erreurMdp(mdp: string): string | undefined {
  if (!mdp) return undefined;
  const r = nouveauMotDePasse.safeParse(mdp);
  return r.success ? undefined : r.error.issues[0]?.message;
}

function CompteForm({ cible, onFermer }: { cible?: CompteRhOut; onFermer: () => void }) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const agents = useChoixAgents();
  const [nom, setNom] = useState(cible?.nom_complet ?? "");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Role | "">((cible?.role as Role | undefined) ?? "");
  const [mdp, setMdp] = useState("");
  const [agent, setAgent] = useState<number | null>(null);
  const emailValide = email.trim() === "" || /^[^\s@]+@[^\s@]+$/.test(email.trim());
  const complet = nom.trim() && role && (cible || (email.trim() && emailValide && mdp && !erreurMdp(mdp)));

  const enregistrer = useMutation({
    mutationFn: () =>
      cible
        ? comptesRhApi.modifier(cible.id, { nom_complet: nom.trim(), role: role as Role })
        : comptesRhApi.creer({ nom_complet: nom.trim(), email: email.trim(), role: role as Role, mot_de_passe: mdp, agent_id: agent }),
    onSuccess: async () => {
      toast.succes(cible ? "Compte modifié." : "Compte créé.");
      await actualiser();
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  return (
    <Modal
      ouvert
      titre={cible ? `Modifier ${cible.nom_complet}` : "Nouveau compte RH"}
      onFermer={onFermer}
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={!complet || enregistrer.isPending} onClick={() => enregistrer.mutate()}>
            Enregistrer
          </button>
        </>
      }
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {!cible && (
            <Champ label="Dossier de l'agent" className="md:col-span-2" aide="Nécessaire pour un chef de service : son service vient de ce dossier.">
              <SelectRecherche options={agents} valeur={agent} onChange={setAgent} placeholder="Aucun" />
            </Champ>
        )}
        <Champ label="Nom complet" requis>
          <input autoFocus className="input" value={nom} onChange={(e) => setNom(e.target.value)} maxLength={150} />
        </Champ>
        <Champ label="Rôle" requis>
          <select className="input" value={role} onChange={(e) => setRole(e.target.value as Role | "")}>
            <option value="">Choisir…</option>
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {libelleRole(r)}
              </option>
            ))}
          </select>
        </Champ>
        {!cible && (
          <>
            <Champ label="E-mail (identifiant de connexion)" requis erreur={emailValide ? undefined : "Adresse e-mail invalide."}>
              <input type="email" className="input" value={email} onChange={(e) => setEmail(e.target.value)} maxLength={150} />
            </Champ>
            <Champ label="Mot de passe provisoire" requis aide={AIDE_MOT_DE_PASSE} erreur={erreurMdp(mdp)}>
              <input type="password" autoComplete="new-password" className="input" value={mdp} onChange={(e) => setMdp(e.target.value)} />
            </Champ>
          </>
        )}
      </div>
    </Modal>
  );
}

function MotDePasseForm({ cible, onFermer }: { cible: CompteRhOut; onFermer: () => void }) {
  const toast = useToast();
  const [mdp, setMdp] = useState("");
  const enregistrer = useMutation({
    mutationFn: () => comptesRhApi.motDePasse(cible.id, mdp),
    onSuccess: () => {
      toast.succes("Mot de passe provisoire défini.");
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });
  return (
    <Modal
      ouvert
      titre={`Mot de passe provisoire · ${cible.nom_complet}`}
      onFermer={onFermer}
      largeur="sm"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={!mdp || Boolean(erreurMdp(mdp)) || enregistrer.isPending} onClick={() => enregistrer.mutate()}>
            Définir
          </button>
        </>
      }
    >
      <p className="mb-4 text-sm text-slate-600">
        La personne devra le changer à sa prochaine connexion. Ses sessions ouvertes sont fermées.
      </p>
      <Champ label="Mot de passe provisoire" requis aide={AIDE_MOT_DE_PASSE} erreur={erreurMdp(mdp)}>
        <input type="password" autoFocus autoComplete="new-password" className="input" value={mdp} onChange={(e) => setMdp(e.target.value)} />
      </Champ>
    </Modal>
  );
}

function LienForm({ cible, onFermer }: { cible: CompteRhOut; onFermer: () => void }) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const agents = useChoixAgents();
  const [agent, setAgent] = useState<number | null>(cible.agent_id);
  const enregistrer = useMutation({
    mutationFn: () => comptesRhApi.lier(cible.id, agent),
    onSuccess: async () => {
      toast.succes(agent === null ? "Compte détaché." : "Compte relié au dossier.");
      await actualiser();
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });
  return (
    <Modal
      ouvert
      titre={`Dossier de ${cible.nom_complet}`}
      onFermer={onFermer}
      largeur="sm"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={agent === cible.agent_id || enregistrer.isPending} onClick={() => enregistrer.mutate()}>
            Enregistrer
          </button>
        </>
      }
    >
      <div className="min-h-[18rem]">
        <Champ label="Dossier de l'agent" aide="Effacez le champ pour détacher le compte.">
          <SelectRecherche options={agents} valeur={agent} onChange={setAgent} placeholder="Aucun" />
        </Champ>
      </div>
    </Modal>
  );
}

export function ComptesRh() {
  const { user } = useAuth();
  const toast = useToast();
  const actualiser = useActualiserRh();
  const { data, isLoading, error } = useQuery({ queryKey: ["rh", "comptes"], queryFn: comptesRhApi.lister });
  const [formulaire, setFormulaire] = useState<{ cible?: CompteRhOut } | null>(null);
  const [mdp, setMdp] = useState<CompteRhOut | null>(null);
  const [lien, setLien] = useState<CompteRhOut | null>(null);
  const [statut, setStatut] = useState<CompteRhOut | null>(null);

  const basculer = useMutation({
    mutationFn: (c: CompteRhOut) => comptesRhApi.modifier(c.id, { actif: !c.actif }),
    onSuccess: (c) => toast.succes(c.actif ? "Compte réactivé." : "Compte désactivé : ses sessions sont fermées."),
    onError: (e) => toast.erreur(messageErreur(e)),
    onSettled: async () => {
      setStatut(null);
      await actualiser();
    },
  });

  return (
    <>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-500">
          Vous gérez les comptes Gestionnaire RH et Chef de service. Les autres sont gérés par le Super Admin.
        </p>
        <button type="button" className="btn-primary" onClick={() => setFormulaire({})}>
          <Plus className="h-4 w-4" /> Nouveau compte
        </button>
      </div>
      {error && <MessageErreur message={messageErreur(error)} />}
      <div className="card overflow-hidden">
        {isLoading || !data ? (
          <Chargement />
        ) : (
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Compte</th>
                  <th>Rôle RH</th>
                  <th>Dossier</th>
                  <th>Dernière connexion</th>
                  <th>État</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {data.map((c) => (
                  <tr key={c.id} className={c.actif ? undefined : "opacity-60"}>
                    <td>
                      <div>{c.nom_complet}</div>
                      <div className="text-xs text-slate-500">{c.email}</div>
                    </td>
                    <td>
                      <BadgeRole role={c.super_admin ? "super_admin" : (c.role ?? "consultation")} />
                    </td>
                    <td className="max-w-[16rem]">
                      <div className="truncate">{c.agent_nom ?? "—"}</div>
                      {c.services.length > 0 && <div className="truncate text-xs text-slate-500">Chef : {c.services.join(", ")}</div>}
                      {c.role === "chef_service" && c.services.length === 0 && (
                        <div className="text-xs font-medium text-amber-700">Aucun service dirigé</div>
                      )}
                    </td>
                    <td>{formatDateHeure(c.derniere_connexion)}</td>
                    <td>
                      <BadgeActif actif={c.actif} />
                    </td>
                    <td className="text-right">
                      <div className="inline-flex gap-1">
                        {(c.gerable || user?.super_admin) && (
                          <button type="button" className="btn-ghost btn-sm" title="Relier à un dossier" aria-label={`Relier ${c.nom_complet} à un dossier`} onClick={() => setLien(c)}>
                            <Link2 className="h-4 w-4" />
                          </button>
                        )}
                        {c.gerable && (
                          <>
                            <button type="button" className="btn-ghost btn-sm" title="Modifier" aria-label={`Modifier ${c.nom_complet}`} onClick={() => setFormulaire({ cible: c })}>
                              <Pencil className="h-4 w-4" />
                            </button>
                            <button type="button" className="btn-ghost btn-sm" title="Mot de passe provisoire" aria-label={`Mot de passe provisoire de ${c.nom_complet}`} onClick={() => setMdp(c)}>
                              <KeyRound className="h-4 w-4" />
                            </button>
                            <button type="button" className={`btn-ghost btn-sm ${c.actif ? "text-red-600" : "text-emerald-600"}`} title={c.actif ? "Désactiver" : "Réactiver"} aria-label={`${c.actif ? "Désactiver" : "Réactiver"} ${c.nom_complet}`} onClick={() => setStatut(c)}>
                              <Power className="h-4 w-4" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {formulaire && <CompteForm cible={formulaire.cible} onFermer={() => setFormulaire(null)} />}
      {mdp && <MotDePasseForm cible={mdp} onFermer={() => setMdp(null)} />}
      {lien && <LienForm cible={lien} onFermer={() => setLien(null)} />}
      <ConfirmDialog
        ouvert={statut !== null}
        titre={statut?.actif ? "Désactiver ce compte ?" : "Réactiver ce compte ?"}
        danger={statut?.actif}
        libelleConfirmer={statut?.actif ? "Désactiver" : "Réactiver"}
        enCours={basculer.isPending}
        message={statut ? (statut.actif ? `${statut.nom_complet} ne pourra plus se connecter.` : `${statut.nom_complet} pourra de nouveau se connecter.`) : ""}
        onAnnuler={() => setStatut(null)}
        onConfirmer={() => statut && basculer.mutate(statut)}
      />
    </>
  );
}
