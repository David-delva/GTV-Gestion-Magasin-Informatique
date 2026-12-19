import axios from "axios";
import { api, ErreurMessage, messageErreur } from "@/api/client";
import { nettoyer, type Params } from "@/api/endpoints";

/** Nom de fichier annoncé par le serveur (Content-Disposition), sinon `defaut`. */
function nomFichier(disposition: string | undefined, defaut: string): string {
  if (!disposition) return defaut;
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposition);
  if (utf8) return decodeURIComponent(utf8[1]);
  const simple = /filename="?([^";]+)"?/i.exec(disposition);
  return simple ? simple[1] : defaut;
}

/** Lit le message { detail } d'une réponse d'erreur reçue sous forme de Blob. */
async function detailBlob(error: unknown): Promise<string> {
  if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
    try {
      const charge: unknown = JSON.parse(await error.response.data.text());
      if (charge && typeof charge === "object" && "detail" in charge) {
        const detail = (charge as { detail: unknown }).detail;
        if (typeof detail === "string") return detail;
      }
    } catch {
      // réponse non JSON : message générique ci-dessous
    }
  }
  return messageErreur(error, "Le téléchargement a échoué.");
}

/**
 * Télécharge un fichier de l'API (jeton inclus) puis l'enregistre.
 * Dans l'application, WebView2 ouvre la boîte « Enregistrer sous » ; dans un navigateur, le fichier
 * va dans le dossier Téléchargements.
 */
export async function telecharger(url: string, params: Params = {}, defaut = "export"): Promise<string> {
  try {
    const reponse = await api.get<Blob>(url, { params: nettoyer(params), responseType: "blob", timeout: 300000 });
    const nom = nomFichier(reponse.headers["content-disposition"] as string | undefined, defaut);
    const lien = document.createElement("a");
    const objet = URL.createObjectURL(reponse.data);
    lien.href = objet;
    lien.download = nom;
    document.body.appendChild(lien);
    lien.click();
    lien.remove();
    // Laisse le temps à la boîte « Enregistrer sous » de lire le fichier
    window.setTimeout(() => URL.revokeObjectURL(objet), 120000);
    return nom;
  } catch (e) {
    throw new ErreurMessage(await detailBlob(e));
  }
}
