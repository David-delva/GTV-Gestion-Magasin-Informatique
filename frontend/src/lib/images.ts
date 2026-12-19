export const TYPES_IMAGE = ["image/jpeg", "image/png", "image/webp"];
export const ACCEPT_IMAGES = TYPES_IMAGE.join(",");
export const TAILLE_MAX_IMAGE = 5 * 1024 * 1024;
export const NB_MAX_IMAGES = 10;

/** Message d'erreur si le fichier ne peut pas être envoyé, sinon null. */
export function erreurFichierImage(f: File): string | null {
  if (!TYPES_IMAGE.includes(f.type)) return `« ${f.name} » : format non pris en charge (JPEG, PNG ou WebP).`;
  if (f.size > TAILLE_MAX_IMAGE) return `« ${f.name} » : image trop volumineuse (5 Mo maximum).`;
  return null;
}

export function tailleLisible(octets: number): string {
  if (octets < 1024) return `${octets} o`;
  if (octets < 1024 * 1024) return `${Math.round(octets / 1024)} Ko`;
  return `${(octets / 1024 / 1024).toFixed(1).replace(".", ",")} Mo`;
}
