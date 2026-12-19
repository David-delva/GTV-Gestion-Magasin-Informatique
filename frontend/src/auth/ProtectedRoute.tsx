import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "./AuthContext";
import { Chargement } from "@/components/Feedback";
import type { Permission } from "@/types";

interface Props {
  children: ReactNode;
  /** Permission exigée pour afficher la page (le serveur la vérifie aussi à chaque appel). */
  permission?: Permission;
}

export function AccesRefuse() {
  return (
    <div className="card mx-auto mt-16 max-w-md p-8 text-center">
      <ShieldAlert className="mx-auto mb-3 h-10 w-10 text-red-500" />
      <h2 className="text-lg font-semibold">Accès refusé</h2>
      <p className="mt-1 text-sm text-slate-500">Vos droits ne permettent pas d'ouvrir cette page.</p>
    </div>
  );
}

export function ProtectedRoute({ children, permission }: Props) {
  const { user, chargement, peut } = useAuth();
  const location = useLocation();

  if (chargement) return <Chargement plein />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  // Mot de passe provisoire : changement obligatoire avant tout autre écran
  if (user.doit_changer_mdp && location.pathname !== "/mon-compte") {
    return <Navigate to="/mon-compte" replace />;
  }
  if (permission && !peut(permission)) return <AccesRefuse />;
  return <>{children}</>;
}
