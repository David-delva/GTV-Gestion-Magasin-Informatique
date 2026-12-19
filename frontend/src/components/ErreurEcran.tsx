import { Component, type ErrorInfo, type ReactNode } from "react";
import { AlertTriangle, RotateCw } from "lucide-react";

interface Props {
  children: ReactNode;
  /** Change à chaque navigation : l'erreur d'un écran ne bloque pas les autres. */
  cle: string;
}

interface Etat {
  erreur: boolean;
  cle: string;
}

/** Filet de sécurité : un écran en erreur affiche un message au lieu d'une page blanche. */
export class ErreurEcran extends Component<Props, Etat> {
  state: Etat = { erreur: false, cle: this.props.cle };

  static getDerivedStateFromError(): Partial<Etat> {
    return { erreur: true };
  }

  static getDerivedStateFromProps(props: Props, etat: Etat): Partial<Etat> | null {
    return props.cle !== etat.cle ? { erreur: false, cle: props.cle } : null;
  }

  componentDidCatch(erreur: Error, info: ErrorInfo): void {
    console.error("Erreur d'affichage", erreur, info.componentStack);
  }

  render(): ReactNode {
    if (!this.state.erreur) return this.props.children;
    return (
      <div className="card mx-auto mt-16 max-w-md p-8 text-center">
        <AlertTriangle className="mx-auto mb-3 h-10 w-10 text-orange-500" />
        <h2 className="text-lg font-semibold text-brand-900">Cet écran n'a pas pu s'afficher</h2>
        <p className="mt-1 text-sm text-slate-500">
          Rechargez l'application. Si le problème persiste, redémarrez GTV Gestion.
        </p>
        <button type="button" className="btn-primary mt-5" onClick={() => window.location.reload()}>
          <RotateCw className="h-4 w-4" /> Recharger
        </button>
      </div>
    );
  }
}
