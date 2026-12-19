import axios, { AxiosError } from "axios";

const TOKEN_KEY = "gtvgestion.token";

// sessionStorage : la session ne survit pas à la fermeture de l'application (poste partagé).
export const tokenStorage = {
  get: (): string | null => sessionStorage.getItem(TOKEN_KEY),
  set: (token: string): void => sessionStorage.setItem(TOKEN_KEY, token),
  clear: (): void => sessionStorage.removeItem(TOKEN_KEY),
};

/** Événement émis quand la session expire (401) : l'AuthContext se déconnecte. */
export const SESSION_EXPIREE = "gtvgestion:session-expiree";

export const api = axios.create({ baseURL: "/api", timeout: 20000 });

api.interceptors.request.use((config) => {
  const token = tokenStorage.get();
  if (token) {
    config.headers.set("Authorization", `Bearer ${token}`);
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const url = error.config?.url ?? "";
    // /auth/logout : la déconnexion est déjà faite côté interface, un 401 n'y change rien.
    const ignore = ["/auth/login", "/auth/logout", "/auth/recuperation"].some((u) => url.includes(u));
    if (error.response?.status === 401 && !ignore) {
      tokenStorage.clear();
      window.dispatchEvent(new Event(SESSION_EXPIREE));
      if (!window.location.hash.startsWith("#/login")) {
        window.location.hash = "#/login";
      }
    }
    return Promise.reject(error);
  },
);

/** Erreur dont le message (français) est destiné à l'utilisateur. */
export class ErreurMessage extends Error {}

/** Message d'erreur lisible (français) à partir d'une erreur d'appel API. */
export function messageErreur(error: unknown, defaut = "Une erreur est survenue."): string {
  if (error instanceof ErreurMessage) return error.message;
  if (axios.isAxiosError(error)) {
    const data: unknown = error.response?.data;
    if (data && typeof data === "object" && "detail" in data) {
      const detail = (data as { detail: unknown }).detail;
      if (typeof detail === "string" && detail.length > 0) return detail;
    }
    if (!error.response) return "Impossible de joindre le serveur local. Relancez l'application.";
    if (error.response.status === 403) return "Accès refusé : droits insuffisants.";
    if (error.response.status === 404) return "Élément introuvable.";
  }
  return defaut;
}

export function estErreur404(error: unknown): boolean {
  return axios.isAxiosError(error) && error.response?.status === 404;
}
