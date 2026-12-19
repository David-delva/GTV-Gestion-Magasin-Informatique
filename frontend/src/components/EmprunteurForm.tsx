import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Champ } from "@/components/Champ";
import type { Emprunteur, EmprunteurPayload } from "@/types";

const schema = z.object({
  nom_complet: z.string().trim().min(1, "Le nom complet est obligatoire.").max(150),
  service: z.string().max(100),
  email: z
    .string()
    .trim()
    .max(150)
    .refine((v) => v === "" || /^[^\s@]+@[^\s@]+$/.test(v), "Adresse e-mail invalide."),
  telephone: z.string().max(30),
});
type Valeurs = z.infer<typeof schema>;

interface Props {
  initial?: Emprunteur;
  onValider: (payload: EmprunteurPayload) => Promise<void>;
  onAnnuler: () => void;
}

/** Fiche d'un emprunteur du Magasin (personne qui reçoit du matériel). Ce n'est pas un compte de connexion. */
export function EmprunteurForm({ initial, onValider, onAnnuler }: Props) {
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({
    resolver: zodResolver(schema),
    defaultValues: {
      nom_complet: initial?.nom_complet ?? "",
      service: initial?.service ?? "",
      email: initial?.email ?? "",
      telephone: initial?.telephone ?? "",
    },
  });

  const soumettre = async (v: Valeurs) => {
    await onValider({
      nom_complet: v.nom_complet.trim(),
      service: v.service.trim() || null,
      email: v.email.trim() || null,
      telephone: v.telephone.trim() || null,
      actif: initial?.actif ?? true,
    });
  };

  return (
    <form onSubmit={handleSubmit(soumettre)} className="space-y-4" noValidate>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Champ label="Nom complet" requis erreur={errors.nom_complet?.message} className="md:col-span-2">
          <input autoFocus className={`input ${errors.nom_complet ? "input-error" : ""}`} {...register("nom_complet")} />
        </Champ>
        <Champ label="Service">
          <input className="input" list="services-gtv" placeholder="Rédaction, Production, Technique…" {...register("service")} />
          <datalist id="services-gtv">
            <option value="Rédaction" />
            <option value="Production" />
            <option value="Technique" />
            <option value="Magasin" />
          </datalist>
        </Champ>
        <Champ label="Téléphone">
          <input className="input" placeholder="+241 …" {...register("telephone")} />
        </Champ>
        <Champ label="E-mail" erreur={errors.email?.message} className="md:col-span-2">
          <input type="email" className={`input ${errors.email ? "input-error" : ""}`} {...register("email")} />
        </Champ>
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <button type="button" className="btn-secondary" onClick={onAnnuler} disabled={isSubmitting}>
          Annuler
        </button>
        <button type="submit" className="btn-primary" disabled={isSubmitting}>
          {isSubmitting ? "Enregistrement…" : initial ? "Enregistrer" : "Créer"}
        </button>
      </div>
    </form>
  );
}
