import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { FolderCheck, Save } from "lucide-react";
import { sauvegardesApi, supervisionApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { useToast } from "@/components/Toast";
import type { ParametresIn, ParametresOut } from "@/types";

function entier(min: number, max: number) {
  return z.number({ error: "Nombre attendu." }).int("Nombre entier attendu.").min(min, `Minimum ${min}.`).max(max, `Maximum ${max}.`);
}

const schema = z.object({
  nom_organisation: z.string().trim().min(1, "Obligatoire.").max(150),
  inactivite_minutes: entier(5, 480),
  verrou_echecs: entier(3, 20),
  verrou_fenetre_minutes: entier(1, 1440),
  verrou_duree_minutes: entier(1, 1440),
  sauvegarde_auto: z.boolean(),
  sauvegarde_intervalle_heures: entier(1, 168),
  sauvegarde_retention: entier(3, 365),
  destination_externe: z.string().trim().max(400),
  seuil_renouvellement_ans: entier(1, 20),
});
type Valeurs = z.infer<typeof schema>;

function versValeurs(p: ParametresOut): Valeurs {
  return { ...p };
}

/** Paramètres généraux (base Auth). Chaque modification est journalisée. */
export function ParametresPage() {
  const toast = useToast();
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["parametres"], queryFn: supervisionApi.parametres });
  const [testEnCours, setTestEnCours] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    getValues,
    watch,
    formState: { errors, isDirty },
  } = useForm<Valeurs>({ resolver: zodResolver(schema) });

  useEffect(() => {
    if (data) reset(versValeurs(data));
  }, [data, reset]);

  const enregistrer = useMutation({
    mutationFn: (v: Valeurs) => {
      const payload: ParametresIn = { ...v, destination_externe: v.destination_externe.trim() };
      return supervisionApi.modifierParametres(payload);
    },
    onSuccess: async (p) => {
      reset(versValeurs(p));
      await queryClient.invalidateQueries({ queryKey: ["parametres"] });
      await queryClient.invalidateQueries({ queryKey: ["sauvegardes"] });
      toast.succes("Paramètres enregistrés.");
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const tester = async () => {
    const destination = getValues("destination_externe").trim();
    if (!destination) {
      toast.erreur("Indiquez d'abord un dossier.");
      return;
    }
    setTestEnCours(true);
    try {
      const r = await sauvegardesApi.testerDestination(destination);
      toast.succes(r.detail);
    } catch (e) {
      toast.erreur(messageErreur(e));
    } finally {
      setTestEnCours(false);
    }
  };

  const auto = watch("sauvegarde_auto");
  const nombre = { valueAsNumber: true } as const;

  return (
    <div>
      <EnTetePage titre="Paramètres" sousTitre="Réglages communs à tous les postes qui utilisent ces données." />
      {error && <MessageErreur message={messageErreur(error)} />}
      {isLoading || !data ? (
        <Chargement />
      ) : (
        <form onSubmit={handleSubmit((v) => enregistrer.mutate(v))} className="space-y-6" noValidate>
          <section className="card p-5">
            <h2 className="mb-4 font-semibold text-slate-800">Organisation</h2>
            <Champ label="Nom affiché sur les rapports" requis erreur={errors.nom_organisation?.message} className="max-w-md">
              <input className="input" {...register("nom_organisation")} />
            </Champ>
          </section>

          <section className="card p-5">
            <h2 className="mb-4 font-semibold text-slate-800">Sessions et verrouillage</h2>
            <div className="grid gap-4 md:grid-cols-2">
              <Champ
                label="Déconnexion après inactivité (minutes)"
                erreur={errors.inactivite_minutes?.message}
                aide="Entre 5 et 480. S'applique à la prochaine connexion."
              >
                <input type="number" className="input" {...register("inactivite_minutes", nombre)} />
              </Champ>
              <Champ label="Échecs avant blocage" erreur={errors.verrou_echecs?.message} aide="Entre 3 et 20.">
                <input type="number" className="input" {...register("verrou_echecs", nombre)} />
              </Champ>
              <Champ label="Fenêtre de comptage des échecs (minutes)" erreur={errors.verrou_fenetre_minutes?.message}>
                <input type="number" className="input" {...register("verrou_fenetre_minutes", nombre)} />
              </Champ>
              <Champ label="Durée du blocage (minutes)" erreur={errors.verrou_duree_minutes?.message}>
                <input type="number" className="input" {...register("verrou_duree_minutes", nombre)} />
              </Champ>
            </div>
          </section>

          <section className="card p-5">
            <h2 className="mb-4 font-semibold text-slate-800">Sauvegardes</h2>
            <div className="grid gap-4 md:grid-cols-2">
              <label className="flex items-center gap-2 text-sm md:col-span-2">
                <input type="checkbox" {...register("sauvegarde_auto")} />
                Sauvegarde automatique
              </label>
              <Champ label="Toutes les (heures)" erreur={errors.sauvegarde_intervalle_heures?.message} aide="Entre 1 et 168.">
                <input type="number" className="input" readOnly={!auto} {...register("sauvegarde_intervalle_heures", nombre)} />
              </Champ>
              <Champ
                label="Sauvegardes automatiques conservées"
                erreur={errors.sauvegarde_retention?.message}
                aide="Les plus anciennes sont supprimées. Les sauvegardes manuelles sont toujours gardées."
              >
                <input type="number" className="input" {...register("sauvegarde_retention", nombre)} />
              </Champ>
              <Champ
                label="Copie externe (clé USB, disque ou dossier réseau)"
                erreur={errors.destination_externe?.message}
                aide="Exemple : E:\Sauvegardes GTV ou \\serveur\partage\GTV. Laisser vide pour ne pas copier."
                className="md:col-span-2"
              >
                <div className="flex gap-2">
                  <input className="input" {...register("destination_externe")} />
                  <button type="button" className="btn-secondary shrink-0" onClick={tester} disabled={testEnCours}>
                    <FolderCheck className="h-4 w-4" /> {testEnCours ? "Test…" : "Tester"}
                  </button>
                </div>
              </Champ>
            </div>
          </section>

          <section className="card p-5">
            <h2 className="mb-4 font-semibold text-slate-800">Parc informatique</h2>
            <Champ
              label="Renouvellement conseillé après (années)"
              erreur={errors.seuil_renouvellement_ans?.message}
              aide="Les équipements plus anciens apparaissent dans les alertes et les rapports."
              className="max-w-md"
            >
              <input type="number" className="input" {...register("seuil_renouvellement_ans", nombre)} />
            </Champ>
          </section>

          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" disabled={!isDirty || enregistrer.isPending} onClick={() => reset(versValeurs(data))}>
              Annuler les changements
            </button>
            <button type="submit" className="btn-primary" disabled={!isDirty || enregistrer.isPending}>
              <Save className="h-4 w-4" /> {enregistrer.isPending ? "Enregistrement…" : "Enregistrer"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
