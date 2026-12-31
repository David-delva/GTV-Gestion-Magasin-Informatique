import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowLeftRight, LogOut, X } from "lucide-react";
import { materielsApi, mouvementsApi, type FiltresMouvements } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BoutonsExport } from "@/components/BoutonsExport";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Pagination } from "@/components/Pagination";
import { TableMouvements } from "@/components/TableMouvements";
import { ImpressionBon } from "@/components/BonMouvement";
import { useTri } from "@/lib/tri";
import type { Mouvement } from "@/types";

type Statut = "" | "en_cours" | "en_retard" | "clotures";

export function MouvementsPage() {
  const { peut } = useAuth();
  const peutGerer = peut("magasin.mouvements");
  const peutExporter = peut("magasin.exports");
  const [params, setParams] = useSearchParams();
  const materielId = params.get("materiel_id") ? Number(params.get("materiel_id")) : null;
  const [statut, setStatut] = useState<Statut>((params.get("statut") as Statut | null) ?? "");
  const [dateDebut, setDateDebut] = useState("");
  const [dateFin, setDateFin] = useState("");
  const [page, setPage] = useState(1);
  const tri = useTri(useCallback(() => setPage(1), []));
  const [bon, setBon] = useState<Mouvement | null>(null);

  useEffect(() => setPage(1), [statut, dateDebut, dateFin, materielId]);

  // Bon ouvert depuis la recherche globale (?bon=)
  const bonDemande = params.get("bon");
  useEffect(() => {
    if (!bonDemande) return;
    mouvementsApi
      .detail(Number(bonDemande))
      .then(setBon)
      .catch(() => undefined)
      .finally(() => {
        const p = new URLSearchParams(params);
        p.delete("bon");
        setParams(p, { replace: true });
      });
  }, [bonDemande, params, setParams]);

  const filtres: FiltresMouvements = {
    materiel_id: materielId,
    date_debut: dateDebut || undefined,
    date_fin: dateFin || undefined,
    en_cours: statut === "en_cours" ? true : statut === "clotures" ? false : undefined,
    en_retard: statut === "en_retard" ? true : undefined,
    tri: tri.valeur,
    page,
    page_size: 20,
  };

  const { data, isLoading, error } = useQuery({
    queryKey: ["mouvements", filtres],
    queryFn: () => mouvementsApi.lister(filtres),
    placeholderData: keepPreviousData,
  });

  const { data: materiel } = useQuery({
    queryKey: ["materiel", materielId],
    queryFn: () => materielsApi.detail(materielId ?? 0),
    enabled: materielId !== null,
  });

  const retirerMateriel = () => {
    const p = new URLSearchParams(params);
    p.delete("materiel_id");
    setParams(p);
  };

  const filtresActifs = statut !== "" || dateDebut !== "" || dateFin !== "";

  return (
    <div>
      <EnTetePage
        titre="Mouvements"
        sousTitre={data ? `${data.total} mouvement(s)` : undefined}
        actions={
          <>
            {peutExporter && (
              <BoutonsExport
                url="/magasin/exports/mouvements"
                params={{
                  materiel_id: filtres.materiel_id,
                  date_debut: filtres.date_debut,
                  date_fin: filtres.date_fin,
                  en_cours: filtres.en_cours,
                  en_retard: filtres.en_retard,
                }}
                nom="mouvements"
              />
            )}
            {peutGerer && (
              <Link to="/magasin/mouvements/sortie" className="btn-warning">
                <LogOut className="h-4 w-4" /> Nouvelle sortie
              </Link>
            )}
          </>
        }
      />

      <div className="barre-filtres card barre-liste mb-4 flex flex-wrap items-end gap-3 p-4">
        <div>
          <label className="label">Statut</label>
          <select className="input w-48" value={statut} onChange={(e) => setStatut(e.target.value as Statut)}>
            <option value="">Tous</option>
            <option value="en_cours">En cours</option>
            <option value="en_retard">En retard</option>
            <option value="clotures">Rendus</option>
          </select>
        </div>
        <div>
          <label className="label">Du</label>
          <input type="date" className="input w-44" value={dateDebut} onChange={(e) => setDateDebut(e.target.value)} />
        </div>
        <div>
          <label className="label">Au</label>
          <input type="date" className="input w-44" value={dateFin} onChange={(e) => setDateFin(e.target.value)} />
        </div>
        {filtresActifs && (
          <button
            type="button"
            className="btn-ghost"
            onClick={() => {
              setStatut("");
              setDateDebut("");
              setDateFin("");
            }}
          >
            Réinitialiser
          </button>
        )}
        {materielId !== null && (
          <span className="ml-auto inline-flex items-center gap-2 rounded-full bg-brand-50 px-3 py-1.5 text-sm text-brand-800">
            Matériel : {materiel?.reference ?? `#${materielId}`}
            <button type="button" onClick={retirerMateriel} aria-label="Retirer le filtre matériel">
              <X className="h-4 w-4" />
            </button>
          </span>
        )}
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.items.length === 0 ? (
          <EtatVide
            icone={<ArrowLeftRight className="h-10 w-10" />}
            titre="Aucun mouvement"
            description={filtresActifs || materielId ? "Aucun résultat pour ces filtres." : "Aucune sortie n'a encore été enregistrée."}
          />
        ) : (
          <>
            <TableMouvements mouvements={data.items} peutRetourner={peutGerer} onBon={peutExporter ? setBon : undefined} tri={tri} />
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </>
        )}
      </div>
      <ImpressionBon mouvement={bon} onFermer={() => setBon(null)} />
    </div>
  );
}
