import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from "lucide-react";

export type TypeToast = "succes" | "erreur" | "avertissement" | "info";

/** Bouton facultatif dans la notification (ex. « Imprimer le bon »). */
export interface ActionToast {
  libelle: string;
  onClick: () => void;
}

/** Précisions facultatives : bouton d'action, ligne de détail (ex. nom de fichier). */
export interface OptionsToast {
  action?: ActionToast;
  detail?: string;
}

interface Toast {
  id: number;
  type: TypeToast;
  message: string;
  detail?: string;
  action?: ActionToast;
  duree: number;
  /** Nombre d'occurrences du même message (affiché « ×3 ») */
  repetitions: number;
  /** Change quand le toast est relancé (doublon) : redémarre la barre de temps */
  version: number;
  sortie: boolean;
}

/** Notification gardée pour le centre de notifications (session en cours). */
export interface EntreeHistorique {
  id: number;
  type: TypeToast;
  message: string;
  detail?: string;
  date: Date;
  lu: boolean;
  repetitions: number;
}

/** Le second argument est une action (forme historique) ou des options. */
type Second = ActionToast | OptionsToast;

interface ToastApi {
  succes: (message: string, options?: Second) => void;
  erreur: (message: string, options?: Second) => void;
  avertissement: (message: string, options?: Second) => void;
  info: (message: string, options?: Second) => void;
}

const lireOptions = (o?: Second): OptionsToast => (o && "libelle" in o ? { action: o } : (o ?? {}));

interface HistoriqueApi {
  historique: EntreeHistorique[];
  nonLus: number;
  marquerLus: () => void;
  vider: () => void;
}

const ToastContext = createContext<ToastApi | null>(null);
const HistoriqueContext = createContext<HistoriqueApi | null>(null);

export const PRESENTATION: Record<TypeToast, { surtitre: string; icone: ReactNode; classe: string }> = {
  succes: { surtitre: "Effectué", icone: <CheckCircle2 className="h-4 w-4" />, classe: "statut-succes" },
  erreur: { surtitre: "Échec", icone: <XCircle className="h-4 w-4" />, classe: "statut-erreur" },
  avertissement: { surtitre: "Attention", icone: <AlertTriangle className="h-4 w-4" />, classe: "statut-avertissement" },
  info: { surtitre: "Information", icone: <Info className="h-4 w-4" />, classe: "statut-info" },
};

/** Durée d'affichage : plus longue pour ce qui demande une lecture ou une action. */
const DUREES: Record<TypeToast, number> = { succes: 4000, info: 5000, avertissement: 7000, erreur: 8000 };
const DUREE_AVEC_ACTION = 10000;
const MAX_VISIBLES = 4;
const MAX_HISTORIQUE = 30;
const DUREE_SORTIE_MS = 140;

let compteur = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [historique, setHistorique] = useState<EntreeHistorique[]>([]);
  const [pause, setPause] = useState(false);

  const retirer = useCallback((id: number) => {
    setToasts((t) => t.map((x) => (x.id === id ? { ...x, sortie: true } : x)));
    window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), DUREE_SORTIE_MS);
  }, []);

  const ajouter = useCallback((type: TypeToast, message: string, options?: Second) => {
    const { action, detail } = lireOptions(options);
    compteur += 1;
    const id = compteur;
    setHistorique((h) => {
      const dernier = h[0];
      // Même notification que la précédente : un seul élément « ×n » dans l'historique
      if (dernier && dernier.type === type && dernier.message === message && dernier.detail === detail) {
        return [{ ...dernier, date: new Date(), lu: false, repetitions: dernier.repetitions + 1 }, ...h.slice(1)];
      }
      return [{ id, type, message, detail, date: new Date(), lu: false, repetitions: 1 }, ...h].slice(0, MAX_HISTORIQUE);
    });
    setToasts((liste) => {
      // Même message déjà affiché : on le relance au lieu d'empiler un doublon
      const doublon = liste.find((x) => !x.sortie && x.type === type && x.message === message && x.detail === detail);
      if (doublon) {
        return liste.map((x) =>
          x === doublon ? { ...x, repetitions: x.repetitions + 1, version: x.version + 1, action: action ?? x.action } : x,
        );
      }
      const duree = action ? DUREE_AVEC_ACTION : DUREES[type];
      return [...liste.slice(-(MAX_VISIBLES - 1)), { id, type, message, detail, action, duree, repetitions: 1, version: 0, sortie: false }];
    });
  }, []);

  const api = useMemo<ToastApi>(
    () => ({
      succes: (m, a) => ajouter("succes", m, a),
      erreur: (m, a) => ajouter("erreur", m, a),
      avertissement: (m, a) => ajouter("avertissement", m, a),
      info: (m, a) => ajouter("info", m, a),
    }),
    [ajouter],
  );

  const apiHistorique = useMemo<HistoriqueApi>(
    () => ({
      historique,
      nonLus: historique.filter((e) => !e.lu).length,
      marquerLus: () => setHistorique((h) => (h.some((e) => !e.lu) ? h.map((e) => ({ ...e, lu: true })) : h)),
      vider: () => setHistorique([]),
    }),
    [historique],
  );

  return (
    <ToastContext.Provider value={api}>
      <HistoriqueContext.Provider value={apiHistorique}>
        {children}
        <section
          aria-label="Notifications"
          className="pile-toasts pointer-events-none fixed bottom-4 right-4 z-[100] flex flex-col items-end gap-2"
          onMouseEnter={() => setPause(true)}
          onMouseLeave={() => setPause(false)}
          onFocus={() => setPause(true)}
          onBlur={() => setPause(false)}
        >
          {toasts.map((t) => (
            <CarteToast key={t.id} toast={t} pause={pause} onFermer={() => retirer(t.id)} />
          ))}
        </section>
      </HistoriqueContext.Provider>
    </ToastContext.Provider>
  );
}

function CarteToast({ toast: t, pause, onFermer }: { toast: Toast; pause: boolean; onFermer: () => void }) {
  const p = PRESENTATION[t.type];
  // Minuterie qui s'arrête pendant le survol et reprend avec le temps restant
  const restant = useRef(t.duree);
  const debut = useRef(0);
  useEffect(() => {
    restant.current = t.duree; // doublon : on repart de la durée complète
  }, [t.version, t.duree]);
  useEffect(() => {
    if (pause || t.sortie) return;
    debut.current = Date.now();
    const minuterie = window.setTimeout(onFermer, restant.current);
    return () => {
      window.clearTimeout(minuterie);
      restant.current = Math.max(0, restant.current - (Date.now() - debut.current));
    };
  }, [pause, t.sortie, t.version, onFermer]);

  return (
    <div
      role={t.type === "erreur" ? "alert" : "status"}
      aria-live={t.type === "erreur" ? "assertive" : "polite"}
      data-sortie={t.sortie ? "1" : undefined}
      className={`toast ${p.classe}`}
    >
      <span className="toast-icone" aria-hidden>
        {p.icone}
      </span>
      <div className="min-w-0 flex-1 pt-px">
        <div className="flex items-center gap-2">
          <span className="toast-surtitre">{p.surtitre}</span>
          {t.repetitions > 1 && (
            <span className="rounded-sm bg-slate-100 px-1 text-[0.7rem] font-semibold tabular-nums text-slate-600">
              ×{t.repetitions}
            </span>
          )}
        </div>
        <p className="mt-0.5 break-words leading-snug text-slate-700">{t.message}</p>
        {t.detail && (
          <p className="mt-0.5 truncate text-xs text-slate-500" title={t.detail}>
            {t.detail}
          </p>
        )}
        {t.action && (
          <button
            type="button"
            className="btn-secondary btn-sm mt-2"
            onClick={() => {
              t.action?.onClick();
              onFermer();
            }}
          >
            {t.action.libelle}
          </button>
        )}
      </div>
      <button
        type="button"
        onClick={onFermer}
        className="flex h-7 w-7 shrink-0 items-center justify-center rounded text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ciel-400"
        aria-label="Fermer la notification"
      >
        <X className="h-4 w-4" />
      </button>
      <span
        key={t.version}
        className="toast-progression"
        style={{ animationDuration: `${t.duree}ms` }}
        aria-hidden
      />
    </div>
  );
}

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast doit être utilisé dans ToastProvider");
  return ctx;
}

/** Notifications de la session, pour le centre de notifications de l'en-tête. */
export function useHistoriqueNotifications(): HistoriqueApi {
  const ctx = useContext(HistoriqueContext);
  if (!ctx) throw new Error("useHistoriqueNotifications doit être utilisé dans ToastProvider");
  return ctx;
}
