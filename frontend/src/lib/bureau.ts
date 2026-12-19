/** Pont vers l'application de bureau (pywebview). Absent en développement dans un navigateur. */

interface PontBureau {
  ouvrir_dossier_donnees: () => Promise<boolean>;
  signaler_retards: (nombre: number) => Promise<boolean>;
  informations: () => Promise<{ webview2: string | null }>;
}

declare global {
  interface Window {
    pywebview?: { api?: Partial<PontBureau> };
  }
}

function pont(): Partial<PontBureau> | null {
  return window.pywebview?.api ?? null;
}

export const bureau = {
  disponible: (): boolean => typeof pont()?.ouvrir_dossier_donnees === "function",

  ouvrirDossierDonnees: async (): Promise<boolean> => {
    const fn = pont()?.ouvrir_dossier_donnees;
    return fn ? fn() : false;
  },

  /** Fait clignoter la barre des tâches s'il y a des retards (ignoré hors application). */
  signalerRetards: (nombre: number): void => {
    const fn = pont()?.signaler_retards;
    if (fn) void fn(nombre).catch(() => undefined);
  },

  versionWebView2: async (): Promise<string | null> => {
    const fn = pont()?.informations;
    if (!fn) return null;
    try {
      return (await fn()).webview2;
    } catch {
      return null;
    }
  },
};
