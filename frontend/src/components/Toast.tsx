import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { CheckCircle2, Info, X, XCircle } from "lucide-react";

type TypeToast = "succes" | "erreur" | "info";

/** Bouton facultatif dans la notification (ex. « Imprimer le bon »). */
export interface ActionToast {
  libelle: string;
  onClick: () => void;
}

interface Toast {
  id: number;
  type: TypeToast;
  message: string;
  action?: ActionToast;
}

interface ToastApi {
  succes: (message: string, action?: ActionToast) => void;
  erreur: (message: string) => void;
  info: (message: string, action?: ActionToast) => void;
}

const ToastContext = createContext<ToastApi | null>(null);

const STYLES: Record<TypeToast, string> = {
  succes: "border-emerald-200 bg-emerald-50 text-emerald-800",
  erreur: "border-red-200 bg-red-50 text-red-800",
  info: "border-brand-200 bg-brand-50 text-brand-800",
};

const ICONES: Record<TypeToast, ReactNode> = {
  succes: <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />,
  erreur: <XCircle className="h-5 w-5 shrink-0 text-red-600" />,
  info: <Info className="h-5 w-5 shrink-0 text-brand-600" />,
};

let compteur = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);

  const retirer = useCallback((id: number) => {
    setToasts((t) => t.filter((x) => x.id !== id));
  }, []);

  const ajouter = useCallback(
    (type: TypeToast, message: string, action?: ActionToast) => {
      compteur += 1;
      const id = compteur;
      setToasts((t) => [...t.slice(-4), { id, type, message, action }]);
      window.setTimeout(() => retirer(id), action ? 10000 : type === "erreur" ? 6000 : 3500);
    },
    [retirer],
  );

  const api = useMemo<ToastApi>(
    () => ({
      succes: (m, a) => ajouter("succes", m, a),
      erreur: (m) => ajouter("erreur", m),
      info: (m, a) => ajouter("info", m, a),
    }),
    [ajouter],
  );

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[100] flex w-96 max-w-[calc(100vw-2rem)] flex-col gap-2">
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className={`pointer-events-auto flex items-start gap-3 rounded border border-l-4 p-3 text-sm shadow-lg ${STYLES[t.type]}`}
          >
            {ICONES[t.type]}
            <div className="flex-1">
              <p>{t.message}</p>
              {t.action && (
                <button
                  type="button"
                  className="mt-1.5 font-semibold underline underline-offset-2 hover:no-underline"
                  onClick={() => {
                    t.action?.onClick();
                    retirer(t.id);
                  }}
                >
                  {t.action.libelle}
                </button>
              )}
            </div>
            <button type="button" onClick={() => retirer(t.id)} className="opacity-60 hover:opacity-100" aria-label="Fermer">
              <X className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast doit être utilisé dans ToastProvider");
  return ctx;
}
