import { lazy, Suspense, type ReactNode } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { useAuth } from "@/auth/AuthContext";

// La fiche s'ouvre par-dessus l'écran courant : son agent est inscrit dans l'adresse (?fiche=<id>)
const FicheAgentModale = lazy(() => import("./FicheAgentModale").then((m) => ({ default: m.FicheAgentModale })));

/** Nom d'un agent : ouvre sa fiche sans quitter l'écran. */
export function LienAgent({ id, className, children }: { id: number; className?: string; children: ReactNode }) {
  const params = new URLSearchParams(useLocation().search);
  params.set("fiche", String(id));
  return (
    <Link to={{ search: `?${params}` }} replace className={className} onClick={(e) => e.stopPropagation()}>
      {children}
    </Link>
  );
}

export function useOuvrirFiche() {
  const [, setParams] = useSearchParams();
  return (id: number) =>
    setParams(
      (actuels) => {
        const params = new URLSearchParams(actuels);
        params.set("fiche", String(id));
        return params;
      },
      { replace: true },
    );
}

/** Monté une fois dans la mise en page : affiche la fiche demandée par l'adresse, sur les écrans RH. */
export function FicheSelonAdresse() {
  const { peut } = useAuth();
  const { pathname } = useLocation();
  const [params, setParams] = useSearchParams();
  const id = Number(params.get("fiche"));
  if (!pathname.startsWith("/rh") || !peut("rh.lecture") || !Number.isInteger(id) || id <= 0) return null;
  const fermer = () => {
    const suite = new URLSearchParams(params);
    suite.delete("fiche");
    setParams(suite, { replace: true });
  };
  return (
    <Suspense fallback={null}>
      <FicheAgentModale key={id} agentId={id} onFermer={fermer} />
    </Suspense>
  );
}
