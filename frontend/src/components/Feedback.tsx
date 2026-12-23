import type { ReactNode } from "react";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";

export function Spinner({ className = "h-5 w-5" }: { className?: string }) {
  return <Loader2 className={`animate-spin text-brand-600 ${className}`} aria-label="Chargement" />;
}

export function Chargement({ plein = false, texte = "Chargement…" }: { plein?: boolean; texte?: string }) {
  return (
    <div className={`flex items-center justify-center gap-3 text-slate-500 ${plein ? "h-full min-h-[60vh]" : "py-12"}`}>
      <Spinner />
      <span className="text-sm">{texte}</span>
    </div>
  );
}

export function EtatVide({
  titre,
  description,
  action,
  icone,
}: {
  titre: string;
  description?: string;
  action?: ReactNode;
  icone?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="mb-3 text-slate-300">{icone ?? <Inbox className="h-10 w-10" />}</div>
      <p className="font-medium text-slate-600">{titre}</p>
      {description && <p className="mt-1 max-w-md text-sm text-slate-400">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function MessageErreur({ message, action }: { message: string; action?: ReactNode }) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="flex-1">{message}</div>
      {action}
    </div>
  );
}

export function EnTetePage({
  titre,
  sousTitre,
  actions,
  compact = false,
}: {
  titre: string;
  sousTitre?: ReactNode;
  actions?: ReactNode;
  /** Sans marge basse : l'écran (tableau de bord) gère l'espacement lui-même. */
  compact?: boolean;
}) {
  return (
    <div className={`${compact ? "" : "mb-6"} flex shrink-0 flex-wrap items-end justify-between gap-4`}>
      <div className="min-w-0">
        <h1 className="break-words text-2xl font-bold leading-tight sm:text-[1.75rem]">{titre}</h1>
        {sousTitre && <div className="mt-1 text-sm text-slate-500">{sousTitre}</div>}
      </div>
      {actions && <div className="flex max-w-full flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
