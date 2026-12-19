import { useEffect, useState, type KeyboardEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertTriangle, LogOut, ScanBarcode, X } from "lucide-react";
import { emprunteursApi, materielsApi, mouvementsApi } from "@/api/endpoints";
import { estErreur404, messageErreur } from "@/api/client";
import { BadgeEtat } from "@/components/Badges";
import { Champ } from "@/components/Champ";
import { EnTetePage } from "@/components/Feedback";
import { SelectRecherche, type OptionRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import {
  LIBELLES_ETAT_SORTIE,
  localVersIso,
  maintenantLocal,
  retourParDefaut,
} from "@/lib/format";
import { useDebounce } from "@/lib/useDebounce";
import type { EtatSortie, Materiel } from "@/types";

const MINUTE = 60_000;
const ANTERIORITE_MAX_MS = 90 * 24 * 60 * MINUTE;

const schema = z
  .object({
    emprunteur_id: z.number().nullable().superRefine((v, ctx) => {
      if (v === null) ctx.addIssue({ code: "custom", message: "Choisissez un emprunteur." });
    }),
    motif: z.string().trim().min(1, "Le motif est obligatoire.").max(500, "500 caractères maximum."),
    date_sortie: z.string().min(1, "La date de sortie est obligatoire."),
    /** Vrai si l'utilisateur a modifié la date de sortie (saisie a posteriori). */
    date_sortie_saisie: z.boolean(),
    date_retour_prevue: z.string().min(1, "La date de retour prévue est obligatoire."),
    etat_sortie: z.enum(["neuf", "bon", "usage"]),
    remarque: z.string(),
  })
  .superRefine((v, ctx) => {
    const maintenant = Date.now();
    const sortie = v.date_sortie_saisie ? new Date(localVersIso(v.date_sortie)).getTime() : maintenant;
    const retour = new Date(localVersIso(v.date_retour_prevue)).getTime();
    if (v.date_sortie_saisie) {
      if (sortie > maintenant + MINUTE) {
        ctx.addIssue({ code: "custom", path: ["date_sortie"], message: "La date de sortie ne peut pas être dans le futur." });
      } else if (sortie < maintenant - ANTERIORITE_MAX_MS) {
        ctx.addIssue({ code: "custom", path: ["date_sortie"], message: "90 jours maximum dans le passé." });
      }
    }
    if (Number.isFinite(retour) && retour <= sortie) {
      ctx.addIssue({
        code: "custom",
        path: ["date_retour_prevue"],
        message: "Le retour prévu doit être postérieur à la sortie.",
      });
    }
  });
type Valeurs = z.infer<typeof schema>;

export function SortiePage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [materiel, setMateriel] = useState<Materiel | null>(null);
  const [recherche, setRecherche] = useState("");
  const q = useDebounce(recherche, 250);

  // Pré-remplissage depuis la fiche matériel
  const idInitial = params.get("materiel_id");
  useEffect(() => {
    if (!idInitial) return;
    materielsApi
      .detail(Number(idInitial))
      .then((m) => setMateriel(m))
      .catch((e: unknown) => toast.erreur(messageErreur(e)));
  }, [idInitial, toast]);

  const { data: resultats } = useQuery({
    queryKey: ["materiels", "sortie", q],
    queryFn: () => materielsApi.lister({ q, etat: "disponible", page_size: 8 }),
    enabled: materiel === null && q.trim().length > 0,
  });

  const { data: emprunteurs } = useQuery({
    queryKey: ["emprunteurs", "actifs"],
    queryFn: () => emprunteursApi.lister({ actif: true, page_size: 500 }),
  });
  const options: OptionRecherche[] = (emprunteurs?.items ?? []).map((u) => ({
    valeur: u.id,
    libelle: u.nom_complet,
    detail: [u.service, u.telephone].filter(Boolean).join(" · "),
  }));

  const {
    register,
    control,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<Valeurs>({
    resolver: zodResolver(schema),
    defaultValues: {
      emprunteur_id: null,
      motif: "",
      date_sortie: maintenantLocal(),
      date_sortie_saisie: false,
      date_retour_prevue: retourParDefaut(),
      etat_sortie: "bon",
      remarque: "",
    },
  });
  const saisieAPosteriori = watch("date_sortie_saisie");

  const scanner = async (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const code = recherche.trim();
    if (!code) return;
    try {
      setMateriel(await materielsApi.parCode(code));
      setRecherche("");
    } catch (err) {
      if (estErreur404(err)) {
        if (resultats && resultats.items.length === 1) {
          setMateriel(resultats.items[0]);
          setRecherche("");
        } else {
          toast.info(`Aucun code-barre « ${code} » : choisissez dans la liste.`);
        }
      } else {
        toast.erreur(messageErreur(err));
      }
    }
  };

  const onSubmit = async (v: Valeurs) => {
    if (!materiel) {
      toast.erreur("Sélectionnez le matériel à sortir.");
      return;
    }
    if (v.emprunteur_id === null) return;
    try {
      const mv = await mouvementsApi.sortie({
        materiel_id: materiel.id,
        emprunteur_id: v.emprunteur_id,
        motif: v.motif.trim(),
        date_retour_prevue: localVersIso(v.date_retour_prevue),
        // Non modifiée : l'heure exacte de validation est enregistrée par le serveur
        date_sortie: v.date_sortie_saisie ? localVersIso(v.date_sortie) : null,
        etat_sortie: v.etat_sortie as EtatSortie,
        remarque: v.remarque.trim() || null,
      });
      await Promise.all(
        [["materiels"], ["materiel", materiel.id], ["mouvements"], ["dashboard"], ["retards"]].map((k) =>
          queryClient.invalidateQueries({ queryKey: k }),
        ),
      );
      const idMateriel = materiel.id;
      toast.succes(`Sortie de « ${materiel.reference} » enregistrée.`, {
        libelle: "Imprimer le bon de sortie",
        onClick: () => {
          window.location.hash = `#/materiels/${idMateriel}?bon=${mv.id}`;
        },
      });
      navigate(`/magasin/materiels/${materiel.id}`, { replace: true });
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  return (
    <div className="mx-auto max-w-3xl">
      <EnTetePage titre="Enregistrer une sortie" sousTitre="Prêt de matériel à un emprunteur." />
      <form onSubmit={handleSubmit(onSubmit)} className="card space-y-5 p-6" noValidate>
        <Champ label="Matériel" requis>
          {materiel ? (
            <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
              <div>
                <div className="font-semibold text-brand-800">
                  {materiel.reference} <BadgeEtat etat={materiel.etat} />
                </div>
                <div className="text-sm text-slate-500">{materiel.designation}</div>
              </div>
              <button type="button" className="btn-ghost btn-sm" onClick={() => setMateriel(null)}>
                <X className="h-4 w-4" /> Changer
              </button>
            </div>
          ) : (
            <div className="relative">
              <ScanBarcode className="pointer-events-none absolute left-3 top-2.5 h-5 w-5 text-slate-400" />
              <input
                autoFocus
                className="input pl-10"
                placeholder="Scanner le code-barre ou rechercher un matériel disponible…"
                value={recherche}
                onChange={(e) => setRecherche(e.target.value)}
                onKeyDown={scanner}
              />
              {resultats && q.trim() && (
                <ul className="absolute z-20 mt-1 w-full overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg">
                  {resultats.items.length === 0 ? (
                    <li className="px-3 py-2 text-sm text-slate-400">Aucun matériel disponible ne correspond.</li>
                  ) : (
                    resultats.items.map((m) => (
                      <li
                        key={m.id}
                        className="cursor-pointer px-3 py-2 text-sm hover:bg-brand-50"
                        onMouseDown={(e) => {
                          e.preventDefault();
                          setMateriel(m);
                          setRecherche("");
                        }}
                      >
                        <span className="font-medium text-brand-800">{m.reference}</span>{" "}
                        <span className="text-slate-500">{m.designation}</span>
                      </li>
                    ))
                  )}
                </ul>
              )}
            </div>
          )}
        </Champ>

        {materiel && materiel.etat !== "disponible" && (
          <div className="flex items-center gap-2 rounded-lg border border-orange-200 bg-orange-50 p-3 text-sm text-orange-800">
            <AlertTriangle className="h-4 w-4" /> Ce matériel n'est pas disponible : la sortie sera refusée.
          </div>
        )}

        <Champ label="Emprunteur" requis erreur={errors.emprunteur_id?.message}>
          <Controller
            control={control}
            name="emprunteur_id"
            render={({ field }) => (
              <SelectRecherche
                options={options}
                valeur={field.value}
                onChange={field.onChange}
                placeholder="Rechercher un emprunteur (nom, service)…"
                erreur={Boolean(errors.emprunteur_id)}
              />
            )}
          />
        </Champ>

        <Champ label="Motif" requis erreur={errors.motif?.message}>
          <input className={`input ${errors.motif ? "input-error" : ""}`} placeholder="Reportage, tournage, direct…" {...register("motif")} />
        </Champ>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Champ
            label="Date de sortie"
            requis
            erreur={errors.date_sortie?.message}
            aide={
              saisieAPosteriori
                ? "Sortie saisie a posteriori : elle sera signalée dans le journal."
                : "Maintenant par défaut. Modifiez-la pour une sortie déjà effectuée."
            }
          >
            <input
              type="datetime-local"
              max={maintenantLocal()}
              className={`input ${errors.date_sortie ? "input-error" : ""}`}
              {...register("date_sortie", {
                onChange: () => setValue("date_sortie_saisie", true),
              })}
            />
          </Champ>
          <Champ label="Date de retour prévue" requis erreur={errors.date_retour_prevue?.message} aide="Heure de Libreville.">
            <input type="datetime-local" className={`input ${errors.date_retour_prevue ? "input-error" : ""}`} {...register("date_retour_prevue")} />
          </Champ>
          <Champ label="État à la sortie">
            <select className="input" {...register("etat_sortie")}>
              {(Object.keys(LIBELLES_ETAT_SORTIE) as EtatSortie[]).map((e) => (
                <option key={e} value={e}>
                  {LIBELLES_ETAT_SORTIE[e]}
                </option>
              ))}
            </select>
          </Champ>
        </div>

        <Champ label="Remarque">
          <textarea rows={2} className="input" {...register("remarque")} />
        </Champ>

        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <button type="button" className="btn-secondary" onClick={() => navigate(-1)} disabled={isSubmitting}>
            Annuler
          </button>
          <button type="submit" className="btn-warning" disabled={isSubmitting}>
            <LogOut className="h-4 w-4" />
            {isSubmitting ? "Enregistrement…" : "Valider la sortie"}
          </button>
        </div>
      </form>
    </div>
  );
}
