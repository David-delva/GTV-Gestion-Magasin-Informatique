import { useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Lock, ScanBarcode, Undo2 } from "lucide-react";
import { inventairesInfoApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BadgeEtatEquipement } from "@/components/Badges";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { bip } from "@/lib/bip";
import { formatDateHeure } from "@/lib/format";
import type { Pointage } from "@/types";

type Filtre = "pointes" | "manquants" | "ecarts";

export function InventaireInfoSessionPage() {
  const { ref = "" } = useParams();
  const { peut } = useAuth();
  const peutGerer = peut("informatique.inventaire");
  const toast = useToast();
  const queryClient = useQueryClient();
  const champ = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [emplacement, setEmplacement] = useState("");
  const [dernier, setDernier] = useState<{ ok: boolean; message: string } | null>(null);
  const [filtre, setFiltre] = useState<Filtre>("pointes");
  const [cloture, setCloture] = useState(false);
  const [majEmplacements, setMajEmplacements] = useState(false);

  const cle = ["info-inventaire", ref];
  const { data, isLoading, error } = useQuery({ queryKey: cle, queryFn: () => inventairesInfoApi.detail(ref), enabled: ref !== "" });

  const rafraichir = async () => {
    await queryClient.invalidateQueries({ queryKey: cle });
    await queryClient.invalidateQueries({ queryKey: ["info-inventaires"] });
  };

  const scanner = useMutation({
    mutationFn: (c: string) => inventairesInfoApi.scanner(ref, c, emplacement.trim() || null),
    onSuccess: async (r) => {
      bip(!r.doublon);
      setDernier({ ok: !r.doublon, message: r.message });
      await rafraichir();
    },
    onError: (e) => {
      bip(false);
      setDernier({ ok: false, message: messageErreur(e) });
    },
    onSettled: () => {
      setCode("");
      champ.current?.focus();
    },
  });

  const annulerPointage = useMutation({
    mutationFn: (p: Pointage) => inventairesInfoApi.annulerPointage(ref, p.equipement_id),
    onSuccess: rafraichir,
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const cloturer = useMutation({
    mutationFn: () => inventairesInfoApi.cloturer(ref, majEmplacements),
    onSuccess: async () => {
      setCloture(false);
      toast.succes("Inventaire clôturé.");
      await rafraichir();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const soumettre = (e: FormEvent) => {
    e.preventDefault();
    const c = code.trim();
    if (c && !scanner.isPending) scanner.mutate(c);
  };

  if (isLoading) return <Chargement />;
  if (error || !data) return <MessageErreur message={messageErreur(error, "Inventaire introuvable.")} />;

  const ouvert = data.statut === "ouvert";
  const lignes: Pointage[] =
    filtre === "manquants" ? data.manquants : filtre === "ecarts" ? data.pointages.filter((p) => p.emplacement_different || p.nb_scans > 1) : data.pointages;

  const onglets: { code: Filtre; libelle: string; nombre: number }[] = [
    { code: "pointes", libelle: "Pointés", nombre: data.pointages.length },
    { code: "manquants", libelle: ouvert ? "Pas encore vus" : "Manquants", nombre: data.manquants.length },
    { code: "ecarts", libelle: "Écarts", nombre: data.nb_emplacements_differents + data.nb_doublons },
  ];

  return (
    <div className="space-y-4">
      <Link to="/informatique/inventaires" className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-brand-700">
        <ArrowLeft className="h-4 w-4" /> Inventaires
      </Link>
      <EnTetePage
        titre={`Inventaire ${data.reference}`}
        sousTitre={`Ouvert le ${formatDateHeure(data.debut)}${data.ouvert_par ? ` par ${data.ouvert_par}` : ""}${data.fin ? ` · clôturé le ${formatDateHeure(data.fin)}` : ""}`}
        actions={
          ouvert &&
          peutGerer && (
            <button type="button" className="btn-primary" onClick={() => setCloture(true)}>
              <Lock className="h-4 w-4" /> Clôturer
            </button>
          )
        }
      />

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <div className="card p-4">
          <div className="text-xs text-slate-500">Présents</div>
          <div className="chiffres text-2xl font-semibold">
            {data.nb_presents} <span className="text-base text-slate-400">/ {data.nb_attendus}</span>
          </div>
        </div>
        <div className="card p-4">
          <div className="text-xs text-slate-500">{ouvert ? "Restants" : "Manquants"}</div>
          <div className={`chiffres text-2xl font-semibold ${!ouvert && data.nb_manquants > 0 ? "text-red-600" : ""}`}>{data.nb_manquants}</div>
        </div>
        <div className="card p-4">
          <div className="text-xs text-slate-500">Emplacements différents</div>
          <div className={`chiffres text-2xl font-semibold ${data.nb_emplacements_differents > 0 ? "text-orange-600" : ""}`}>{data.nb_emplacements_differents}</div>
        </div>
        <div className="card p-4">
          <div className="text-xs text-slate-500">Doublons</div>
          <div className="chiffres text-2xl font-semibold">{data.nb_doublons}</div>
        </div>
      </div>

      {ouvert && peutGerer && (
        <form onSubmit={soumettre} className="card grid gap-3 p-4 md:grid-cols-[1fr_260px_auto]">
          <div className="relative">
            <ScanBarcode className="pointer-events-none absolute left-3 top-2.5 h-5 w-5 text-slate-400" />
            <input
              ref={champ}
              autoFocus
              className="input pl-10 font-mono"
              placeholder="Scanner le code-barre ou saisir l'identifiant…"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              disabled={scanner.isPending}
            />
          </div>
          <input
            className="input"
            placeholder="Emplacement constaté (facultatif)"
            value={emplacement}
            onChange={(e) => setEmplacement(e.target.value)}
            maxLength={150}
            title="Reste rempli d'un scan à l'autre : pratique pour pointer toute une salle."
          />
          <button type="submit" className="btn-primary" disabled={!code.trim() || scanner.isPending}>
            Pointer
          </button>
          {dernier && (
            <p className={`text-sm md:col-span-3 ${dernier.ok ? "text-emerald-700" : "text-red-700"}`} role="status">
              {dernier.ok && <CheckCircle2 className="mr-1 inline h-4 w-4" />}
              {dernier.message}
            </p>
          )}
        </form>
      )}

      <div className="card overflow-hidden">
        <div className="flex flex-wrap gap-1 border-b border-slate-100 px-3 pt-2">
          {onglets.map((o) => (
            <button
              key={o.code}
              type="button"
              onClick={() => setFiltre(o.code)}
              className={`rounded-t-md px-3 py-2 text-sm ${filtre === o.code ? "border-b-2 border-brand-600 font-medium text-brand-800" : "text-slate-500 hover:text-slate-800"}`}
            >
              {o.libelle} ({o.nombre})
            </button>
          ))}
        </div>
        {lignes.length === 0 ? (
          <p className="p-4 text-sm text-slate-400">Rien à afficher.</p>
        ) : (
          <div className="max-h-[60vh] overflow-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Équipement</th>
                  <th>État</th>
                  <th>Emplacement attendu</th>
                  <th>Emplacement constaté</th>
                  <th>Pointé</th>
                  {ouvert && peutGerer && filtre !== "manquants" && <th />}
                </tr>
              </thead>
              <tbody>
                {lignes.map((p) => (
                  <tr key={p.equipement_id} className={p.emplacement_different ? "bg-orange-50/60" : undefined}>
                    <td>
                      <Link to={`/informatique/equipements/${p.equipement_id}`} className="font-mono text-sm text-brand-700 hover:underline">
                        {p.identifiant}
                      </Link>
                      <div className="text-xs text-slate-500">{p.designation}</div>
                    </td>
                    <td>
                      <BadgeEtatEquipement etat={p.etat} />
                    </td>
                    <td className="text-sm">{p.emplacement_attendu ?? "—"}</td>
                    <td className={`text-sm ${p.emplacement_different ? "font-medium text-orange-700" : ""}`}>{p.emplacement_constate ?? "—"}</td>
                    <td className="text-sm">
                      {p.present ? formatDateHeure(p.date) : "—"}
                      {p.nb_scans > 1 && <span className="ml-1 text-xs text-slate-500">({p.nb_scans} scans)</span>}
                      {p.observateur && <div className="text-xs text-slate-500">{p.observateur}</div>}
                    </td>
                    {ouvert && peutGerer && filtre !== "manquants" && (
                      <td className="text-right">
                        <button type="button" className="btn-ghost btn-sm" title="Annuler ce pointage" onClick={() => annulerPointage.mutate(p)}>
                          <Undo2 className="h-4 w-4" />
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal
        ouvert={cloture}
        titre="Clôturer l'inventaire"
        onFermer={() => setCloture(false)}
        largeur="sm"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={() => setCloture(false)} disabled={cloturer.isPending}>
              Annuler
            </button>
            <button type="button" className="btn-primary" onClick={() => cloturer.mutate()} disabled={cloturer.isPending}>
              Clôturer
            </button>
          </>
        }
      >
        <div className="space-y-3 text-sm text-slate-700">
          <p>
            {data.nb_manquants} équipement(s) non pointé(s) seront notés manquants. L'inventaire ne pourra plus être
            modifié.
          </p>
          {data.nb_emplacements_differents > 0 && (
            <label className="flex items-start gap-2">
              <input type="checkbox" className="mt-0.5" checked={majEmplacements} onChange={(e) => setMajEmplacements(e.target.checked)} />
              <span>Remplacer l'emplacement des {data.nb_emplacements_differents} équipement(s) par l'emplacement constaté.</span>
            </label>
          )}
        </div>
      </Modal>
    </div>
  );
}
