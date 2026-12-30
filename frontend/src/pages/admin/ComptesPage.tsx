import { useSearchParams } from "react-router-dom";
import { useCallback, useEffect, useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { KeyRound, Pencil, Plus, Power, Search, ShieldCheck, UserCog } from "lucide-react";
import { comptesApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { EnTeteTriable } from "@/components/TableauAvance";
import { BadgeActif, BadgeRole } from "@/components/Badges";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { ConfirmDialog, Modal } from "@/components/Modal";
import { Pagination } from "@/components/Pagination";
import { useToast } from "@/components/Toast";
import { useTri } from "@/lib/tri";
import { formatDateHeure } from "@/lib/format";
import { AIDE_MOT_DE_PASSE, nouveauMotDePasse } from "@/lib/motDePasse";
import { useDebounce } from "@/lib/useDebounce";
import type { Compte, CompteCreate, CompteUpdate, RoleOut, Secteur } from "@/types";

const ROLES_PAR_DEFAUT: Record<Secteur, RoleOut[]> = { magasin: [], informatique: [], rh: [] };

const champsCommuns = {
  nom_complet: z.string().trim().min(1, "Le nom complet est obligatoire.").max(150),
  email: z.string().trim().min(3).max(150).regex(/^[^\s@]+@[^\s@]+$/, "Adresse e-mail invalide."),
  service: z.string().max(100),
  telephone: z.string().max(30),
  super_admin: z.boolean(),
  role_magasin: z.string(),
  role_informatique: z.string(),
  role_rh: z.string(),
};

const schemaCreation = z
  .object({ ...champsCommuns, password: nouveauMotDePasse, confirmation: z.string() })
  .refine((v) => v.password === v.confirmation, { message: "Les mots de passe ne correspondent pas.", path: ["confirmation"] });
const schemaModification = z.object({ ...champsCommuns, password: z.string(), confirmation: z.string() });
type Valeurs = z.infer<typeof schemaModification>;

interface FormProps {
  initial?: Compte;
  roles: Record<Secteur, RoleOut[]>;
  estMoi: boolean;
  onValider: (v: Valeurs) => Promise<void>;
  onAnnuler: () => void;
}

function CompteForm({ initial, roles, estMoi, onValider, onAnnuler }: FormProps) {
  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({
    resolver: zodResolver(initial ? schemaModification : schemaCreation),
    defaultValues: {
      nom_complet: initial?.nom_complet ?? "",
      email: initial?.email ?? "",
      service: initial?.service ?? "",
      telephone: initial?.telephone ?? "",
      super_admin: initial?.super_admin ?? false,
      role_magasin: initial?.roles.magasin ?? "",
      role_informatique: initial?.roles.informatique ?? "",
      role_rh: initial?.roles.rh ?? "",
      password: "",
      confirmation: "",
    },
  });
  const superAdmin = watch("super_admin");

  return (
    <form onSubmit={handleSubmit(onValider)} className="space-y-4" noValidate>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Champ label="Nom complet" requis erreur={errors.nom_complet?.message}>
          <input autoFocus className={`input ${errors.nom_complet ? "input-error" : ""}`} {...register("nom_complet")} />
        </Champ>
        <Champ label="E-mail (identifiant de connexion)" requis erreur={errors.email?.message}>
          <input type="email" className={`input ${errors.email ? "input-error" : ""}`} {...register("email")} />
        </Champ>
        <Champ label="Service">
          <input className="input" {...register("service")} />
        </Champ>
        <Champ label="Téléphone">
          <input className="input" {...register("telephone")} />
        </Champ>
        <Champ label="Rôle Magasin" aide="Aucun : le compte ne voit pas le Magasin.">
          <select className="input" {...register("role_magasin")}>
            <option value="">Aucun accès</option>
            {roles.magasin.map((r) => (
              <option key={r.code} value={r.code}>
                {r.libelle}
              </option>
            ))}
          </select>
        </Champ>
        <Champ label="Rôle Informatique" aide="Aucun : le compte ne voit pas l'Informatique.">
          <select className="input" {...register("role_informatique")}>
            <option value="">Aucun accès</option>
            {roles.informatique.map((r) => (
              <option key={r.code} value={r.code}>
                {r.libelle}
              </option>
            ))}
          </select>
        </Champ>
        <Champ label="Rôle RH" aide="Aucun : le compte ne voit pas les Ressources humaines.">
          <select className="input" {...register("role_rh")}>
            <option value="">Aucun accès</option>
            {roles.rh.map((r) => (
              <option key={r.code} value={r.code}>
                {r.libelle}
              </option>
            ))}
          </select>
        </Champ>
        <label className="flex items-start gap-2 text-sm md:col-span-2">
          <input type="checkbox" className="mt-0.5" disabled={estMoi} {...register("super_admin")} />
          <span>
            <strong>Super Admin</strong> : comptes, paramètres, sauvegardes, restauration et journaux de tous les
            secteurs.
            {estMoi && <span className="block text-xs text-slate-400">Vous ne pouvez pas retirer ce droit à votre propre compte.</span>}
          </span>
        </label>
        {superAdmin && !initial?.super_admin && (
          <p className="rounded-lg bg-amber-50 p-3 text-xs text-amber-800 md:col-span-2">
            Donnez ce droit à peu de personnes : il permet de restaurer une sauvegarde et de modifier tous les comptes.
          </p>
        )}
        {!initial && (
          <>
            <Champ label="Mot de passe provisoire" requis erreur={errors.password?.message} aide={AIDE_MOT_DE_PASSE}>
              <input type="password" autoComplete="new-password" className="input" {...register("password")} />
            </Champ>
            <Champ label="Confirmation" requis erreur={errors.confirmation?.message}>
              <input type="password" autoComplete="new-password" className="input" {...register("confirmation")} />
            </Champ>
            <p className="text-xs text-slate-500 md:col-span-2">
              La personne devra choisir son propre mot de passe à sa première connexion.
            </p>
          </>
        )}
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <button type="button" className="btn-secondary" onClick={onAnnuler} disabled={isSubmitting}>
          Annuler
        </button>
        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          {isSubmitting ? "Enregistrement…" : initial ? "Enregistrer" : "Créer le compte"}
        </button>
      </div>
    </form>
  );
}

const schemaProvisoire = z
  .object({ password: nouveauMotDePasse, confirmation: z.string() })
  .refine((v) => v.password === v.confirmation, { message: "Les mots de passe ne correspondent pas.", path: ["confirmation"] });
type ValeursProvisoire = z.infer<typeof schemaProvisoire>;

function MotDePasseProvisoireForm({ onValider, onAnnuler }: { onValider: (mdp: string) => Promise<void>; onAnnuler: () => void }) {
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ValeursProvisoire>({ resolver: zodResolver(schemaProvisoire), defaultValues: { password: "", confirmation: "" } });
  return (
    <form onSubmit={handleSubmit((v) => onValider(v.password))} className="space-y-4" noValidate>
      <p className="text-sm text-slate-600">
        Le compte devra changer ce mot de passe à sa prochaine connexion. Ses sessions ouvertes sont fermées et un
        éventuel blocage est levé.
      </p>
      <Champ label="Mot de passe provisoire" requis erreur={errors.password?.message} aide={AIDE_MOT_DE_PASSE}>
        <input type="password" autoFocus autoComplete="new-password" className="input" {...register("password")} />
      </Champ>
      <Champ label="Confirmation" requis erreur={errors.confirmation?.message}>
        <input type="password" autoComplete="new-password" className="input" {...register("confirmation")} />
      </Champ>
      <div className="flex justify-end gap-2 pt-2">
        <button type="button" className="btn-secondary" onClick={onAnnuler} disabled={isSubmitting}>
          Annuler
        </button>
        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          Définir
        </button>
      </div>
    </form>
  );
}

/** Comptes de connexion (base Auth) : rôles par secteur, Super Admin, activation, mot de passe provisoire. */
export function ComptesPage() {
  const { user } = useAuth();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [paramsUrl] = useSearchParams();
  // Recherche reçue de la palette Ctrl+K (?q=)
  const [saisie, setSaisie] = useState(() => paramsUrl.get("q") ?? "");
  const q = useDebounce(saisie, 300);
  const [filtreActif, setFiltreActif] = useState<"" | "1" | "0">("");
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));
  const [formulaire, setFormulaire] = useState<{ ouvert: boolean; cible?: Compte }>({ ouvert: false });
  const [cibleStatut, setCibleStatut] = useState<Compte | null>(null);
  const [cibleMdp, setCibleMdp] = useState<Compte | null>(null);

  useEffect(() => setPage(1), [q, filtreActif]);

  const { data, isLoading, error } = useQuery({
    queryKey: ["comptes", q, filtreActif, page, tri.valeur],
    queryFn: () =>
      comptesApi.lister({ q, tri: tri.valeur, page, page_size: 20, actif: filtreActif === "" ? undefined : filtreActif === "1" }),
    placeholderData: keepPreviousData,
  });
  const matrice = useQuery({ queryKey: ["matrice-roles"], queryFn: comptesApi.matrice, staleTime: Infinity });
  const roles = {
    magasin: matrice.data?.secteurs.magasin ?? ROLES_PAR_DEFAUT.magasin,
    informatique: matrice.data?.secteurs.informatique ?? ROLES_PAR_DEFAUT.informatique,
    rh: matrice.data?.secteurs.rh ?? ROLES_PAR_DEFAUT.rh,
  };

  const invalider = () => queryClient.invalidateQueries({ queryKey: ["comptes"] });

  const enregistrer = async (v: Valeurs) => {
    const commun = {
      nom_complet: v.nom_complet.trim(),
      email: v.email.trim(),
      service: v.service.trim() || null,
      telephone: v.telephone.trim() || null,
      super_admin: v.super_admin,
      roles: { magasin: v.role_magasin || null, informatique: v.role_informatique || null, rh: v.role_rh || null },
    };
    try {
      if (formulaire.cible) {
        const payload: CompteUpdate = commun;
        await comptesApi.modifier(formulaire.cible.id, payload);
        toast.succes("Compte modifié. Ses sessions ouvertes ont été fermées si ses droits ont changé.");
      } else {
        const payload: CompteCreate = { ...commun, password: v.password };
        await comptesApi.creer(payload);
        toast.succes("Compte créé.");
      }
      await invalider();
      setFormulaire({ ouvert: false });
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  const basculerStatut = useMutation({
    mutationFn: (c: Compte) => comptesApi.modifier(c.id, { actif: !c.actif }),
    onSuccess: async (c) => {
      toast.succes(c.actif ? "Compte réactivé." : "Compte désactivé : ses sessions sont fermées.");
      setCibleStatut(null);
      await invalider();
    },
    onError: (e) => {
      toast.erreur(messageErreur(e));
      setCibleStatut(null);
    },
  });

  const definirProvisoire = async (mdp: string) => {
    if (!cibleMdp) return;
    try {
      await comptesApi.motDePasseProvisoire(cibleMdp.id, mdp);
      toast.succes("Mot de passe provisoire défini.");
      setCibleMdp(null);
      await invalider();
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  return (
    <div>
      <EnTetePage
        titre="Comptes"
        sousTitre="Personnes qui se connectent à GTV Gestion. Chaque compte reçoit au plus un rôle par secteur."
        actions={
          <button type="button" className="btn-primary" onClick={() => setFormulaire({ ouvert: true })}>
            <Plus className="h-4 w-4" /> Nouveau compte
          </button>
        }
      />

      <div className="barre-filtres mb-4 flex flex-wrap justify-end gap-2">
        <select className="input w-44" value={filtreActif} onChange={(e) => setFiltreActif(e.target.value as "" | "1" | "0")}>
          <option value="">Tous les comptes</option>
          <option value="1">Actifs</option>
          <option value="0">Désactivés</option>
        </select>
        <div className="relative w-80">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Rechercher (nom, e-mail, service…)"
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
          <EtatVide icone={<UserCog className="h-10 w-10" />} titre="Aucun compte" description={q ? "Modifiez la recherche." : undefined} />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="table-base">
                <thead>
                  <tr>
                    <EnTeteTriable champ="nom_complet" tri={tri}>Nom</EnTeteTriable>
                    <th>Droits</th>
                    <EnTeteTriable champ="derniere_connexion" tri={tri}>Dernière connexion</EnTeteTriable>
                    <EnTeteTriable champ="actif" tri={tri}>Statut</EnTeteTriable>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((c) => (
                    <tr key={c.id} className={!c.actif ? "opacity-60" : undefined}>
                      <td>
                        <div className="font-medium text-slate-800">{c.nom_complet}</div>
                        <div className="text-xs text-slate-500">
                          {c.email}
                          {c.service ? ` · ${c.service}` : ""}
                        </div>
                      </td>
                      <td>
                        <div className="flex flex-wrap gap-1">
                          {c.super_admin && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-brand-700 px-2 py-0.5 text-xs font-medium text-white">
                              <ShieldCheck className="h-3 w-3" /> Super Admin
                            </span>
                          )}
                          {c.roles.magasin && <BadgeRole role={c.roles.magasin} prefixe="Magasin" />}
                          {c.roles.informatique && <BadgeRole role={c.roles.informatique} prefixe="Informatique" />}
                          {c.roles.rh && <BadgeRole role={c.roles.rh} prefixe="RH" />}
                          {!c.super_admin && !c.roles.magasin && !c.roles.informatique && !c.roles.rh && (
                            <span className="text-xs text-slate-400">Aucun droit</span>
                          )}
                        </div>
                        {c.doit_changer_mdp && <div className="mt-1 text-xs text-amber-700">Mot de passe à changer</div>}
                      </td>
                      <td className="text-sm">{c.derniere_connexion ? formatDateHeure(c.derniere_connexion) : "Jamais"}</td>
                      <td>
                        <BadgeActif actif={c.actif} />
                        {!c.actif && c.motif_desactivation && (
                          <div className="mt-1 max-w-56 text-xs text-slate-500">{c.motif_desactivation}</div>
                        )}
                      </td>
                      <td className="text-right">
                        <div className="inline-flex gap-1">
                          <button type="button" className="btn-ghost btn-sm" title="Modifier" onClick={() => setFormulaire({ ouvert: true, cible: c })}>
                            <Pencil className="h-4 w-4" />
                          </button>
                          <button type="button" className="btn-ghost btn-sm" title="Mot de passe provisoire" onClick={() => setCibleMdp(c)}>
                            <KeyRound className="h-4 w-4" />
                          </button>
                          {c.id !== user?.id && (
                            <button
                              type="button"
                              className={`btn-ghost btn-sm ${c.actif ? "text-red-600" : "text-emerald-600"}`}
                              title={c.actif ? "Désactiver" : "Réactiver"}
                              onClick={() => setCibleStatut(c)}
                            >
                              <Power className="h-4 w-4" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={20} total={data.total} onPage={setPage} />
          </>
        )}
      </div>

      <Modal
        ouvert={formulaire.ouvert}
        titre={formulaire.cible ? `Modifier ${formulaire.cible.nom_complet}` : "Nouveau compte"}
        onFermer={() => setFormulaire({ ouvert: false })}
        largeur="lg"
      >
        {formulaire.ouvert && (
          <CompteForm
            key={formulaire.cible?.id ?? "nouveau"}
            initial={formulaire.cible}
            roles={roles}
            estMoi={formulaire.cible?.id === user?.id}
            onValider={enregistrer}
            onAnnuler={() => setFormulaire({ ouvert: false })}
          />
        )}
      </Modal>

      <Modal ouvert={cibleMdp !== null} titre={`Mot de passe provisoire : ${cibleMdp?.nom_complet ?? ""}`} onFermer={() => setCibleMdp(null)} largeur="sm">
        {cibleMdp && <MotDePasseProvisoireForm onValider={definirProvisoire} onAnnuler={() => setCibleMdp(null)} />}
      </Modal>

      <ConfirmDialog
        ouvert={cibleStatut !== null}
        titre={cibleStatut?.actif ? "Désactiver ce compte ?" : "Réactiver ce compte ?"}
        danger={cibleStatut?.actif}
        libelleConfirmer={cibleStatut?.actif ? "Désactiver" : "Réactiver"}
        enCours={basculerStatut.isPending}
        message={
          cibleStatut
            ? cibleStatut.actif
              ? `${cibleStatut.nom_complet} ne pourra plus se connecter et ses sessions ouvertes seront fermées. L'historique est conservé.`
              : `${cibleStatut.nom_complet} pourra de nouveau se connecter avec ses droits actuels.`
            : ""
        }
        onAnnuler={() => setCibleStatut(null)}
        onConfirmer={() => cibleStatut && basculerStatut.mutate(cibleStatut)}
      />
    </div>
  );
}
