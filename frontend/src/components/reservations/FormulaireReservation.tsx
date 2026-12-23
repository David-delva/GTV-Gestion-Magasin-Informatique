import { useEffect, useMemo, useState, type FormEvent, type KeyboardEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Loader2, ScanBarcode, X, XCircle } from "lucide-react";
import { emprunteursApi, materielsApi, reservationsApi } from "@/api/endpoints";
import { estErreur404, messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { Modal } from "@/components/Modal";
import { SelectRecherche, type OptionRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import { isoVersLocal, localVersIso } from "@/lib/format";
import { useDebounce } from "@/lib/useDebounce";
import type { Disponibilite, Reservation } from "@/types";

export interface MaterielChoisi {
  id: number;
  reference: string;
  designation: string;
}

export interface ValeursInitiales {
  materiels?: MaterielChoisi[];
  /** Valeurs d'<input type="datetime-local"> (heure de Libreville) */
  debut?: string;
  fin?: string;
}

interface Props {
  ouvert: boolean;
  /** Réservation à modifier ; absente : nouvelle réservation */
  reservation?: Reservation | null;
  initial?: ValeursInitiales;
  onFermer: () => void;
  onEnregistree?: (r: Reservation) => void;
}

const ICONES_DISPO = {
  libre: <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-label="Disponible" />,
  avertissement: <AlertTriangle className="h-4 w-4 text-amber-600" aria-label="À surveiller" />,
  conflit: <XCircle className="h-4 w-4 text-red-600" aria-label="Déjà réservé" />,
  indisponible: <XCircle className="h-4 w-4 text-red-600" aria-label="Indisponible" />,
};

function demain(heure: string): string {
  const d = new Date(Date.now() + 86_400_000);
  return `${isoVersLocal(d.toISOString()).slice(0, 10)}T${heure}`;
}

/** Création et modification d'une réservation, avec vérification de disponibilité en direct. */
export function FormulaireReservation({ ouvert, reservation, initial, onFermer, onEnregistree }: Props) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const [emprunteur, setEmprunteur] = useState<number | null>(null);
  const [motif, setMotif] = useState("");
  const [debut, setDebut] = useState("");
  const [fin, setFin] = useState("");
  const [remarque, setRemarque] = useState("");
  const [materiels, setMateriels] = useState<MaterielChoisi[]>([]);
  const [saisie, setSaisie] = useState("");
  const [erreurs, setErreurs] = useState<Record<string, string>>({});
  const [envoi, setEnvoi] = useState(false);
  const q = useDebounce(saisie, 250);

  useEffect(() => {
    if (!ouvert) return;
    setErreurs({});
    setSaisie("");
    if (reservation) {
      setEmprunteur(reservation.emprunteur_id);
      setMotif(reservation.motif);
      setDebut(isoVersLocal(reservation.date_debut));
      setFin(isoVersLocal(reservation.date_fin));
      setRemarque(reservation.remarque ?? "");
      setMateriels(reservation.lignes.map((l) => ({ id: l.materiel_id, reference: l.reference, designation: l.designation })));
    } else {
      setEmprunteur(null);
      setMotif("");
      setDebut(initial?.debut ?? demain("08:00"));
      setFin(initial?.fin ?? demain("18:00"));
      setRemarque("");
      setMateriels(initial?.materiels ?? []);
    }
  }, [ouvert, reservation, initial]);

  const { data: emprunteurs } = useQuery({
    queryKey: ["emprunteurs", "actifs"],
    queryFn: () => emprunteursApi.lister({ actif: true, page_size: 500 }),
    enabled: ouvert,
  });
  const options: OptionRecherche[] = useMemo(() => {
    const liste = (emprunteurs?.items ?? []).map((u) => ({
      valeur: u.id,
      libelle: u.nom_complet,
      detail: [u.service, u.telephone].filter(Boolean).join(" · "),
    }));
    // Emprunteur désactivé depuis : il reste affiché quand on modifie sa réservation
    if (reservation && !liste.some((o) => o.valeur === reservation.emprunteur_id)) {
      liste.unshift({ valeur: reservation.emprunteur_id, libelle: reservation.emprunteur_nom, detail: "" });
    }
    return liste;
  }, [emprunteurs, reservation]);

  const { data: resultats } = useQuery({
    queryKey: ["materiels", "reservation", q],
    queryFn: () => materielsApi.lister({ q, page_size: 8 }),
    enabled: ouvert && q.trim().length > 0,
  });

  // Disponibilité en direct : dates valides et au moins un matériel
  const periodeValide = Boolean(debut && fin && fin > debut);
  const cleDispo = useDebounce(JSON.stringify([materiels.map((m) => m.id), debut, fin]), 300);
  const { data: dispos, isFetching: verification } = useQuery({
    queryKey: ["reservations", "disponibilite", cleDispo, reservation?.id ?? null],
    queryFn: () => {
      const [ids, d, f] = JSON.parse(cleDispo) as [number[], string, string];
      return reservationsApi.disponibilite(ids, localVersIso(d), localVersIso(f), reservation?.id);
    },
    enabled: ouvert && periodeValide && materiels.length > 0,
    retry: false,
  });
  const dispoDe = (id: number): Disponibilite | undefined => dispos?.find((d) => d.materiel_id === id);
  const bloquants = materiels.filter((m) => {
    const d = dispoDe(m.id);
    return d && (d.statut === "conflit" || d.statut === "indisponible");
  });

  const ajouter = (m: MaterielChoisi) => {
    setMateriels((liste) => (liste.some((x) => x.id === m.id) ? liste : [...liste, m]));
    setSaisie("");
  };

  const scanner = async (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const code = saisie.trim();
    if (!code) return;
    try {
      const m = await materielsApi.parCode(code);
      ajouter(m);
    } catch (err) {
      if (estErreur404(err) && resultats?.items.length === 1) ajouter(resultats.items[0]);
      else if (estErreur404(err)) toast.info(`Aucun code-barre « ${code} » : choisissez dans la liste.`);
      else toast.erreur(messageErreur(err));
    }
  };

  const valider = (): boolean => {
    const e: Record<string, string> = {};
    if (emprunteur === null) e.emprunteur = "Choisissez un emprunteur.";
    if (!motif.trim()) e.motif = "Le motif est obligatoire (émission, tournage…).";
    if (!debut) e.debut = "Date de début obligatoire.";
    if (!fin) e.fin = "Date de fin obligatoire.";
    else if (debut && fin <= debut) e.fin = "La fin doit suivre le début.";
    if (materiels.length === 0) e.materiels = "Ajoutez au moins un matériel.";
    setErreurs(e);
    return Object.keys(e).length === 0;
  };

  const enregistrer = async (ev: FormEvent) => {
    ev.preventDefault();
    if (!valider() || emprunteur === null) return;
    setEnvoi(true);
    try {
      const corps = {
        emprunteur_id: emprunteur,
        motif: motif.trim(),
        date_debut: localVersIso(debut),
        date_fin: localVersIso(fin),
        materiel_ids: materiels.map((m) => m.id),
        remarque: remarque.trim() || null,
      };
      const r = reservation ? await reservationsApi.modifier(reservation.id, corps) : await reservationsApi.creer(corps);
      await queryClient.invalidateQueries({ queryKey: ["reservations"] });
      toast.succes(reservation ? `Réservation ${r.numero} modifiée.` : `Réservation ${r.numero} enregistrée.`, {
        detail: r.avertissements.length ? r.avertissements.join(" ") : `${r.nb_lignes} matériel(s) bloqué(s).`,
      });
      onEnregistree?.(r);
      onFermer();
    } catch (err) {
      toast.erreur(messageErreur(err));
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <Modal
      ouvert={ouvert}
      titre={reservation ? `Modifier ${reservation.numero}` : "Nouvelle réservation"}
      onFermer={onFermer}
      largeur="lg"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={envoi}>
            Annuler
          </button>
          <button type="submit" form="form-reservation" className="btn-primary" disabled={envoi || bloquants.length > 0}>
            {envoi && <Loader2 className="h-4 w-4 animate-spin" />}
            {reservation ? "Enregistrer" : "Réserver"}
          </button>
        </>
      }
    >
      <form id="form-reservation" onSubmit={enregistrer} className="grid grid-cols-1 gap-4 sm:grid-cols-2" noValidate>
        <Champ label="Emprunteur" requis erreur={erreurs.emprunteur} className="sm:col-span-2">
          <SelectRecherche
            options={options}
            valeur={emprunteur}
            onChange={setEmprunteur}
            placeholder="Rechercher un emprunteur…"
            erreur={Boolean(erreurs.emprunteur)}
          />
        </Champ>
        <Champ label="Motif" requis erreur={erreurs.motif} className="sm:col-span-2">
          <input
            className={`input ${erreurs.motif ? "input-error" : ""}`}
            value={motif}
            maxLength={500}
            onChange={(e) => setMotif(e.target.value)}
            placeholder="Ex. Tournage « Journal de 20 h », couverture du sommet…"
          />
        </Champ>
        <Champ label="Début" requis erreur={erreurs.debut}>
          <input type="datetime-local" className={`input ${erreurs.debut ? "input-error" : ""}`} value={debut} onChange={(e) => setDebut(e.target.value)} />
        </Champ>
        <Champ label="Fin (retour prévu)" requis erreur={erreurs.fin}>
          <input type="datetime-local" className={`input ${erreurs.fin ? "input-error" : ""}`} value={fin} min={debut || undefined} onChange={(e) => setFin(e.target.value)} />
        </Champ>

        <div className="sm:col-span-2">
          <div className="mb-1 flex items-center justify-between">
            <span className="label mb-0">
              Matériel<span className="ml-0.5 text-red-500">*</span>
            </span>
            {verification && (
              <span className="flex items-center gap-1 text-xs text-slate-500">
                <Loader2 className="h-3.5 w-3.5 animate-spin" /> Vérification…
              </span>
            )}
          </div>
          <div className="relative">
            <ScanBarcode className="pointer-events-none absolute left-3 top-2.5 h-5 w-5 text-slate-400" />
            <input
              className={`input pl-10 ${erreurs.materiels ? "input-error" : ""}`}
              value={saisie}
              onChange={(e) => setSaisie(e.target.value)}
              onKeyDown={scanner}
              placeholder="Scanner un code-barre ou rechercher (référence, désignation)…"
              aria-label="Ajouter du matériel"
            />
            {saisie.trim() && resultats && resultats.items.length > 0 && (
              <ul className="absolute z-10 mt-1 max-h-60 w-full overflow-y-auto rounded border border-slate-200 bg-white py-1 shadow-lg">
                {resultats.items.map((m) => (
                  <li key={m.id}>
                    <button
                      type="button"
                      className="flex w-full items-center justify-between gap-3 px-3 py-1.5 text-left text-sm hover:bg-brand-50"
                      onClick={() => ajouter(m)}
                    >
                      <span className="min-w-0 truncate">
                        <span className="font-medium text-brand-800">{m.reference}</span> · {m.designation}
                      </span>
                      {materiels.some((x) => x.id === m.id) && <span className="text-xs text-slate-400">ajouté</span>}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          {erreurs.materiels && <p className="mt-1 text-xs text-red-600">{erreurs.materiels}</p>}
          {materiels.length > 0 && (
            <ul className="mt-2 divide-y divide-slate-100 rounded border border-slate-200">
              {materiels.map((m) => {
                const d = dispoDe(m.id);
                return (
                  <li key={m.id} className="flex items-start gap-2 px-3 py-2 text-sm">
                    <span className="mt-0.5 shrink-0">{d ? ICONES_DISPO[d.statut] : <span className="inline-block h-4 w-4" />}</span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate">
                        <span className="font-medium text-brand-800">{m.reference}</span> · {m.designation}
                      </div>
                      {d?.message && (
                        <div className={`mt-0.5 text-xs ${d.statut === "avertissement" ? "text-amber-700" : "text-red-600"}`}>{d.message}</div>
                      )}
                    </div>
                    <button
                      type="button"
                      className="btn-ghost p-1"
                      onClick={() => setMateriels((l) => l.filter((x) => x.id !== m.id))}
                      aria-label={`Retirer ${m.reference}`}
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
          {bloquants.length > 0 && (
            <p className="mt-2 text-xs font-medium text-red-600">
              Retirez le matériel marqué d'une croix rouge ou changez les dates pour pouvoir réserver.
            </p>
          )}
        </div>

        <Champ label="Remarque" className="sm:col-span-2">
          <textarea className="input" rows={2} value={remarque} onChange={(e) => setRemarque(e.target.value)} />
        </Champ>
      </form>
    </Modal>
  );
}
