import { z } from "zod";

/** Même règle que le serveur : 8 caractères minimum, au moins une lettre et un chiffre, 72 octets maximum. */
export const nouveauMotDePasse = z
  .string()
  .min(8, "8 caractères minimum.")
  .refine((v) => new TextEncoder().encode(v).length <= 72, "72 octets maximum.")
  .refine((v) => /\p{L}/u.test(v) && /\d/.test(v), "Au moins une lettre et un chiffre.");

export const AIDE_MOT_DE_PASSE = "8 caractères minimum, avec au moins une lettre et un chiffre.";
