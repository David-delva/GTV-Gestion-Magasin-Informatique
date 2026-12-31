import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { SESSION_EXPIREE, tokenStorage } from "@/api/client";
import { authApi } from "@/api/endpoints";
import { viderRecherchesRecentes } from "@/components/PaletteCommande";
import { useHistoriqueNotifications } from "@/components/Toast";
import { useDeconnexionInactivite } from "@/lib/inactivite";
import { reinitialiserAlerteRetards } from "@/lib/session";
import type { Moi, Permission } from "@/types";

const CLE_MOTIF = "gtvgestion.motif-deconnexion";
const INACTIVITE_PAR_DEFAUT_MIN = 30;

export type MotifDeconnexion = "inactivite" | "restauration" | "droits";

export const MESSAGES_DECONNEXION: Record<MotifDeconnexion, string> = {
  inactivite: "Vous avez été déconnecté après une période d'inactivité.",
  restauration: "Les données ont été restaurées : reconnectez-vous.",
  droits: "Votre session a été fermée (droits modifiés ou compte désactivé). Reconnectez-vous.",
};

/** Lit (et efface) le motif de la dernière déconnexion automatique. */
export function lireMotifDeconnexion(): MotifDeconnexion | null {
  const motif = sessionStorage.getItem(CLE_MOTIF);
  sessionStorage.removeItem(CLE_MOTIF);
  return motif === "inactivite" || motif === "restauration" || motif === "droits" ? motif : null;
}

export interface Acces {
  magasin: boolean;
  informatique: boolean;
  /** Ressources humaines (un chef de service n'y voit que son équipe) */
  rh: boolean;
  /** Au moins un écran d'administration générale */
  administration: boolean;
}

interface AuthState {
  user: Moi | null;
  chargement: boolean;
  login: (email: string, password: string) => Promise<Moi>;
  logout: (motif?: MotifDeconnexion) => void;
  /** Met à jour le compte connecté (ex. après changement de mot de passe). */
  majUtilisateur: (u: Moi) => void;
  /** Vrai si le compte a la permission (contrôle d'affichage : le serveur vérifie chaque appel). */
  peut: (permission: Permission) => boolean;
  acces: Acces;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<Moi | null>(null);
  const [chargement, setChargement] = useState<boolean>(() => tokenStorage.get() !== null);
  // Mis à jour tout de suite (pas au rendu suivant) : lu par le gestionnaire d'expiration.
  const connecte = useRef(false);
  const { vider: viderNotifications } = useHistoriqueNotifications();

  // Poste partagé : l'historique des notifications et les recherches récentes de la personne qui
  // vient de partir ne doivent pas rester visibles à la prochaine connexion sur ce même poste.
  const effacerTracesSession = useCallback(() => {
    viderNotifications();
    viderRecherchesRecentes();
  }, [viderNotifications]);

  // Au démarrage : valide le jeton existant (session encore ouverte côté serveur ?)
  useEffect(() => {
    if (!tokenStorage.get()) return;
    let annule = false;
    authApi
      .me()
      .then((u) => {
        if (!annule) {
          connecte.current = true;
          setUser(u);
        }
      })
      .catch(() => {
        tokenStorage.clear();
      })
      .finally(() => {
        if (!annule) setChargement(false);
      });
    return () => {
      annule = true;
    };
  }, []);

  const logout = useCallback(
    (motif?: MotifDeconnexion) => {
      if (motif) sessionStorage.setItem(CLE_MOTIF, motif);
      const jeton = tokenStorage.get();
      if (jeton && motif !== "restauration") {
        // Révocation côté serveur ; sans effet si la session est déjà fermée
        void authApi.logout(jeton).catch(() => undefined);
      }
      reinitialiserAlerteRetards();
      tokenStorage.clear();
      connecte.current = false;
      setUser(null);
      queryClient.clear();
      effacerTracesSession();
    },
    [queryClient, effacerTracesSession],
  );

  const delaiMs = (user?.inactivite_minutes ?? INACTIVITE_PAR_DEFAUT_MIN) * 60 * 1000;
  useDeconnexionInactivite(
    user !== null,
    delaiMs,
    () => {
      logout("inactivite");
      window.location.hash = "#/login";
    },
    () => {
      void authApi.activite().catch(() => undefined);
    },
  );

  useEffect(() => {
    const surExpiration = () => {
      // Déjà déconnecté : un 401 tardif (requête partie avant la déconnexion) ne doit pas vider le
      // cache, sinon la requête de l'écran de connexion est perdue et « Chargement » ne finit plus.
      if (!connecte.current) return;
      connecte.current = false;
      setUser(null);
      queryClient.clear();
      effacerTracesSession();
    };
    window.addEventListener(SESSION_EXPIREE, surExpiration);
    return () => window.removeEventListener(SESSION_EXPIREE, surExpiration);
  }, [queryClient, effacerTracesSession]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await authApi.login(email, password);
    tokenStorage.set(res.access_token);
    connecte.current = true;
    setUser(res.user);
    return res.user;
  }, []);

  const valeur = useMemo<AuthState>(() => {
    const permissions = new Set(user?.permissions ?? []);
    const peut = (p: Permission) => permissions.has(p);
    return {
      user,
      chargement,
      login,
      logout,
      majUtilisateur: setUser,
      peut,
      acces: {
        magasin: peut("magasin.lecture"),
        informatique: peut("informatique.lecture"),
        rh: peut("rh.planning"),
        administration:
          peut("admin.tableau_bord") ||
          peut("admin.comptes") ||
          peut("admin.journaux") ||
          peut("admin.parametres") ||
          peut("admin.sauvegardes"),
      },
    };
  }, [user, chargement, login, logout]);

  return <AuthContext.Provider value={valeur}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth doit être utilisé dans AuthProvider");
  return ctx;
}

/** Première page utile pour ce compte, selon ses droits. */
export function pageAccueil(u: Moi | null): string {
  if (!u) return "/login";
  if (u.doit_changer_mdp) return "/mon-compte";
  const p = new Set(u.permissions);
  if (p.has("admin.tableau_bord")) return "/admin";
  if (p.has("magasin.lecture")) return "/magasin";
  if (p.has("informatique.lecture")) return "/informatique";
  if (p.has("rh.planning")) return "/rh";
  return "/mon-compte";
}
