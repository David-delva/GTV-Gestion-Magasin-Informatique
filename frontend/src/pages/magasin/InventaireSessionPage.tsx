import { useMemo, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, FileSpreadsheet, Flag, ScanBarcode, Undo2, XCircle } from "lucide-react";
import { estErreur404, messageErreur } from "@/api/client";
import { inventairesApi } from "@/api/endpoints";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtat } from "@/components/Badges";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { ConfirmDialog } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { formatDateHeure } from "@/lib/format";
import { telecharger } from "@/lib/telecharger";
import type { EtatConstate, EtatMateriel, InventaireDetail, LigneInventaire } from "@/types";
import { bip } from "@/lib/bip";

const ETATS: { valeur: EtatConstate; libelle: string }[] = [
  { valeur: "bon", libelle: "Bon" },
  { valeur: "usage", libelle: "Usagé" },
  { valeur: "endommage", libelle: "Endommagé" },
  { valeur: "panne", libelle: "En panne" },
];
const LIBELLES_CONSTATE: Record<EtatConstate, string> = { bon: "Bon", usage: "Usagé", endommage: "Endommagé", panne: "En panne" };

/** Libellé d'un état constaté (une donnée reprise de GTV Stock peut porter une autre valeur). */
function libelleConstate(v: string): string {
  return v in LIBELLES_CONSTATE ? LIBELLES_CONSTATE[v as EtatConstate] : v;
}

type Filtre = "tous" | "presents" | "absents" | "en_pret" | "ecarts";
type Retour = { type: "ok" | "attention" | "erreur"; message: string };

function statut(l: LigneInventaire, cloture: boolean): { libelle: string; style: string } {
  if (l.present) return { libelle: "Présent", style: "bg-emerald-100 text-emerald-800" };
  if (l.etat_attendu === "en_pret") return { libelle: "En prêt", style: "bg-sky-100 text-sky-800" };
  return cloture
    ? { libelle: "Manquant", style: "bg-red-100 text-red-800" }
    : { libelle: "Non pointé", style: "bg-slate-100 text-slate-600" };
}

export function InventaireSessionPage() {
  const { ref = "" } = useParams();
  const { peut } = useAuth();
  const peutGerer = peut("magasin.inventaire");
  const toast = useToast();
  const queryClient = useQueryClient();
  const champ = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [etat, setEtat] = useState<EtatConstate>("bon");
  const [retour, setRetour] = useState<Retour | null>(null);
  const [derniers, setDerniers] = useState<LigneInventaire[]>([]);
  const [filtre, setFiltre] = useState<Filtre>("tous");
  const [confirmer, setConfirmer] = useState(false);

  const cle = ["inventaire", ref];
  const { data, isLoading, error } = useQuery({ queryKey: cle, queryFn: () => inventairesApi.detail(ref) });

  const majDetail = (maj: (d: InventaireDetail) => InventaireDetail) =>
    queryClient.setQueryData<InventaireDetail>(cle, (d) => (d ? maj(d) : d));

  const scanner = async (e: FormEvent) => {
    e.preventDefault();
    const valeur = code.trim();
    if (!valeur) return;
    // Champ vidé tout de suite : la douchette peut enchaîner le scan suivant sans attendre la réponse.
    const etatScan = etat;
    setCode("");
    setEtat("bon");
    try {
      const res = await inventairesApi.scanner(ref, valeur, etatScan, null);
      setRetour({ type: res.deja_scanne || res.ligne.ecart || res.ligne.etat_attendu === "en_pret" ? "attention" : "ok", message: res.message });
      bip(!res.deja_scanne);
      if (!res.deja_scanne) {
        setDerniers((d) => [res.ligne, ...d.filter((x) => x.materiel_id !== res.ligne.materiel_id)].slice(0, 8));
        majDetail((d) => ({
          ...d,
          ...res.resume,
          lignes: d.lignes.map((l) => (l.materiel_id === res.ligne.materiel_id ? res.ligne : l)),
        }));
      }
    } catch (err) {
      bip(false);
      setRetour({
        type: "erreur",
        message: estErreur404(err) ? `Code « ${valeur} » inconnu : ce matériel n'est pas enregistré.` : messageErreur(err),
      });
    }
    champ.current?.focus();
  };

  const annuler = async (l: LigneInventaire) => {
    try {
      await inventairesApi.annulerPointage(ref, l.materiel_id);
      setDerniers((d) => d.filter((x) => x.materiel_id !== l.materiel_id));
      await queryClient.invalidateQueries({ queryKey: cle });
      setRetour({ type: "attention", message: `Pointage de « ${l.reference} » annulé.` });
    } catch (err) {
      toast.erreur(messageErreur(err));
    }
    champ.current?.focus();
  };

  const cloturer = useMutation({
    mutationFn: () => inventairesApi.cloturer(ref),
    onSuccess: async (d) => {
      queryClient.setQueryData(cle, d);
      await queryClient.invalidateQueries({ queryKey: ["inventaires"] });
      setConfirmer(false);
      setFiltre(d.nb_manquants > 0 ? "absents" : "tous");
      toast.succes(`Inventaire clôturé : ${d.nb_manquants} manquant(s), ${d.nb_ecarts} écart(s).`);
    },
    onError: (e) => {
      setConfirmer(false);
      toast.erreur(messageErreur(e));
    },
  });

  const exporter = async () => {
    try {
      await telecharger(`/magasin/exports/inventaires/${encodeURIComponent(ref)}.xlsx`, {}, `inventaire_${ref}.xlsx`);
    } catch (e) {
      toast.erreur(messageErreur(e));
    }
  };

  const lignes = useMemo(() => {
    const toutes = data?.lignes ?? [];
    switch (filtre) {
      case "presents":
        return toutes.filter((l) => l.present);
      case "absents":
        return toutes.filter((l) => !l.present && l.etat_attendu !== "en_pret");
      case "en_pret":
        return toutes.filter((l) => !l.present && l.etat_attendu === "en_pret");
      case "ecarts":
        return toutes.filter((l) => l.ecart);
      default:
        return toutes;
    }
  }, [data, filtre]);

  if (isLoading) return <Chargement />;
  if (error) return <MessageErreur message={messageErreur(error)} />;
  if (!data) return null;

  const ouvert = !data.cloture;
  const traites = data.nb_presents + data.nb_en_pret;
  const progression = data.nb_attendus ? Math.round((traites / data.nb_attendus) * 100) : 100;
  const onglets: { id: Filtre; libelle: string; nb: number }[] = [
    { id: "tous", libelle: "Tous", nb: data.nb_attendus },
    { id: "presents", libelle: "Présents", nb: data.nb_presents },
    { id: "absents", libelle: ouvert ? "Non pointés" : "Manquants", nb: data.nb_manquants },
    { id: "en_pret", libelle: "En prêt", nb: data.nb_en_pret },
    { id: "ecarts", libelle: "Écarts", nb: data.nb_ecarts },
  ];

  return (
    <div>
      <EnTetePage
        titre={`Inventaire ${data.reference_session}`}
        sousTitre={
          <>
            Démarré le {formatDateHeure(data.debut)}
            {data.observateur ? ` par ${data.observateur}` : ""}
            {data.fin ? `, clôturé le ${formatDateHeure(data.fin)}` : ", en cours"}
          </>
        }
        actions={
          <>
            <Link to="/magasin/inventaires" className="btn-ghost">
              <ArrowLeft className="h-4 w-4" /> Inventaires
            </Link>
            <button type="button" className="btn-secondary" onClick={exporter}>
              <FileSpreadsheet className="h-4 w-4 text-emerald-600" /> Excel
            </button>
            {ouvert && peutGerer && (
              <button type="button" className="btn-warning" onClick={() => setConfirmer(true)}>
                <Flag className="h-4 w-4" /> Clôturer
              </button>
            )}
          </>
        }
      />

      <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-5">
        {[
          { libelle: "Attendus", valeur: data.nb_attendus, style: "text-brand-900" },
          { libelle: "Présents", valeur: data.nb_presents, style: "text-emerald-600" },
          { libelle: ouvert ? "Restant à pointer" : "Manquants", valeur: data.nb_manquants, style: ouvert ? "text-slate-700" : "text-red-600" },
          { libelle: "En prêt", valeur: data.nb_en_pret, style: "text-sky-600" },
          { libelle: "Écarts d'état", valeur: data.nb_ecarts, style: "text-orange-600" },
        ].map((c) => (
          <div key={c.libelle} className="card p-4">
            <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{c.libelle}</div>
            <div className={`mt-1 text-2xl font-bold ${c.style}`}>{c.valeur}</div>
          </div>
        ))}
      </div>

      {ouvert && peutGerer && (
        <div className="card mb-5 p-5">
          <div className="mb-3 flex items-center justify-between text-sm">
            <span className="font-medium text-slate-700">
              Progression : {traites} / {data.nb_attendus}
            </span>
            <span className="text-slate-500">{progression} %</span>
          </div>
          <div className="mb-4 h-2.5 overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${progression}%` }} />
          </div>
          <form onSubmit={scanner} className="flex flex-wrap items-center gap-3">
            <div className="relative min-w-[18rem] flex-1">
              <ScanBarcode className="pointer-events-none absolute left-3 top-3 h-6 w-6 text-slate-400" />
              <input
                ref={champ}
                autoFocus
                className="input py-3 pl-12 text-lg"
                placeholder="Scannez un code-barre (ou tapez une référence puis Entrée)…"
                value={code}
                onChange={(e) => setCode(e.target.value)}
              />
            </div>
            <div className="flex rounded-lg border border-slate-300 p-0.5" role="group" aria-label="État constaté">
              {ETATS.map((e) => (
                <button
                  key={e.valeur}
                  type="button"
                  onClick={() => {
                    setEtat(e.valeur);
                    champ.current?.focus();
                  }}
                  className={`rounded-md px-3 py-2 text-sm font-medium ${
                    etat === e.valeur ? "bg-brand-700 text-white" : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  {e.libelle}
                </button>
              ))}
            </div>
          </form>
          <p className="mt-2 text-xs text-slate-500">
            L'état constaté s'applique au prochain scan puis revient à « Bon ».
          </p>
          {retour && (
            <div
              className={`mt-4 flex items-center gap-2 rounded-lg p-3 text-sm font-medium ${
                retour.type === "ok"
                  ? "bg-emerald-50 text-emerald-800"
                  : retour.type === "attention"
                    ? "bg-amber-50 text-amber-800"
                    : "bg-red-50 text-red-800"
              }`}
              role="status"
            >
              {retour.type === "erreur" ? <XCircle className="h-5 w-5" /> : <CheckCircle2 className="h-5 w-5" />}
              {retour.message}
            </div>
          )}
          {derniers.length > 0 && (
            <ul className="mt-4 divide-y divide-slate-100 rounded-lg border border-slate-200">
              {derniers.map((l) => (
                <li key={l.materiel_id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                  <span>
                    <span className="font-medium text-brand-800">{l.reference}</span>{" "}
                    <span className="text-slate-500">{l.designation}</span>
                    {l.etat_constate && l.etat_constate !== "bon" && (
                      <span className="ml-2 text-xs text-orange-600">({libelleConstate(l.etat_constate)})</span>
                    )}
                  </span>
                  <button type="button" className="btn-ghost btn-sm" onClick={() => annuler(l)}>
                    <Undo2 className="h-3.5 w-3.5" /> Annuler
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="card overflow-hidden">
        <div className="flex flex-wrap gap-1 border-b border-slate-200 px-3 pt-3">
          {onglets.map((o) => (
            <button
              key={o.id}
              type="button"
              onClick={() => setFiltre(o.id)}
              className={`rounded-t-lg px-3 py-2 text-sm font-medium ${
                filtre === o.id ? "border-b-2 border-brand-700 text-brand-800" : "text-slate-500 hover:text-slate-700"
              }`}
            >
              {o.libelle} <span className="ml-1 rounded-full bg-slate-100 px-1.5 text-xs">{o.nb}</span>
            </button>
          ))}
        </div>
        <div className="max-h-[60vh] overflow-auto">
          <table className="table-base">
            <thead className="sticky top-0">
              <tr>
                <th>Référence</th>
                <th>Désignation</th>
                <th>Catégorie</th>
                <th>État enregistré</th>
                <th>Statut</th>
                <th>État constaté</th>
                <th>Pointé le</th>
              </tr>
            </thead>
            <tbody>
              {lignes.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">
                    Aucun matériel dans cette catégorie.
                  </td>
                </tr>
              ) : (
                lignes.map((l) => {
                  const s = statut(l, data.cloture);
                  return (
                    <tr key={l.materiel_id} className={l.ecart ? "bg-orange-50/50" : undefined}>
                      <td>
                        <Link to={`/magasin/materiels/${l.materiel_id}`} className="font-medium text-brand-700 hover:underline">
                          {l.reference}
                        </Link>
                      </td>
                      <td className="max-w-[260px] truncate">{l.designation}</td>
                      <td>{l.categorie_nom ?? "—"}</td>
                      <td>
                        <BadgeEtat etat={l.etat_attendu as EtatMateriel} />
                      </td>
                      <td>
                        <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${s.style}`}>{s.libelle}</span>
                      </td>
                      <td className={l.ecart ? "font-semibold text-orange-700" : undefined}>
                        {l.etat_constate ? libelleConstate(l.etat_constate) : "—"}
                      </td>
                      <td>{l.present ? formatDateHeure(l.date) : "—"}</td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      <ConfirmDialog
        ouvert={confirmer}
        titre="Clôturer l'inventaire ?"
        libelleConfirmer="Clôturer"
        enCours={cloturer.isPending}
        message={
          <>
            {data.nb_manquants > 0 ? (
              <>
                <strong>{data.nb_manquants}</strong> matériel(s) non pointé(s) seront notés <strong>manquants</strong>.
              </>
            ) : (
              "Tout le matériel attendu a été pointé."
            )}{" "}
            Plus aucun scan ne sera possible ensuite.
          </>
        }
        onAnnuler={() => setConfirmer(false)}
        onConfirmer={() => cloturer.mutate()}
      />
    </div>
  );
}
