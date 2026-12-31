import { useMemo, useRef, useState, type CSSProperties, type PointerEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CalendarClock, ChevronLeft, ChevronRight, List, Plus, Search } from "lucide-react";
import { categoriesApi, reservationsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { DetailReservation } from "@/components/reservations/DetailReservation";
import { FormulaireReservation, type ValeursInitiales } from "@/components/reservations/FormulaireReservation";
import { aujourdhui, formatDateHeure } from "@/lib/format";
import {
  ajouterJours,
  dernierDuMois,
  indiceJour,
  joursPeriode,
  lundiDe,
  positionBarre,
  positionMaintenant,
  premierDuMois,
} from "@/lib/planning";
import { useDebounce } from "@/lib/useDebounce";
import type { BarrePlanning, Planning } from "@/types";

type Vue = "semaine" | "quinzaine" | "mois";
const LIBELLES_VUE: Record<Vue, string> = { semaine: "Semaine", quinzaine: "2 semaines", mois: "Mois" };
const MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];

function periode(vue: Vue, ancre: string): [string, string] {
  if (vue === "mois") return [premierDuMois(ancre), dernierDuMois(ancre)];
  const lundi = lundiDe(ancre);
  return [lundi, ajouterJours(lundi, vue === "semaine" ? 6 : 13)];
}

function decaler(vue: Vue, ancre: string, sens: 1 | -1): string {
  if (vue === "mois") {
    const [a, m] = ancre.split("-").map(Number);
    const total = a * 12 + (m - 1) + sens;
    return `${Math.floor(total / 12)}-${String((total % 12) + 1).padStart(2, "0")}-01`;
  }
  return ajouterJours(ancre, sens * (vue === "semaine" ? 7 : 14));
}

function titrePeriode(du: string, au: string): string {
  const [, m1, j1] = du.split("-").map(Number);
  const [a2, m2, j2] = au.split("-").map(Number);
  return m1 === m2 ? `${j1} – ${j2} ${MOIS[m2 - 1]} ${a2}` : `${j1} ${MOIS[m1 - 1]} – ${j2} ${MOIS[m2 - 1]} ${a2}`;
}

function infoBulle(b: BarrePlanning): string {
  const nature = b.type === "reservation" ? (b.statut === "non_honoree" ? "Réservation non honorée" : "Réservation") : b.en_retard ? "Prêt en retard" : b.statut === "rendu" ? "Prêt rendu" : "Prêt en cours";
  return [`${nature} · ${b.libelle}`, b.detail, `du ${formatDateHeure(b.debut)} au ${formatDateHeure(b.fin)}`].filter(Boolean).join("\n");
}

interface Brouillon {
  materielId: number;
  depart: number;
  courant: number;
}

export function PlanningPage() {
  const { peut } = useAuth();
  const peutReserver = peut("magasin.reservations");
  const navigate = useNavigate();
  const jour = aujourdhui();
  const [vue, setVue] = useState<Vue>("quinzaine");
  const [ancre, setAncre] = useState(jour);
  const [categorie, setCategorie] = useState("");
  const [saisie, setSaisie] = useState("");
  const [occupes, setOccupes] = useState(false);
  const [brouillon, setBrouillon] = useState<Brouillon | null>(null);
  const [formulaire, setFormulaire] = useState<ValeursInitiales | null>(null);
  const [ouverte, setOuverte] = useState<number | null>(null);
  const q = useDebounce(saisie, 300);
  const [du, au] = periode(vue, ancre);
  const jours = useMemo(() => joursPeriode(du, au, jour), [du, au, jour]);
  const piste = useRef<HTMLDivElement | null>(null);

  const { data: categories = [] } = useQuery({ queryKey: ["categories"], queryFn: categoriesApi.lister });
  const { data, isLoading, error, isFetching } = useQuery({
    queryKey: ["reservations", "planning", { du, au, categorie, q, occupes }],
    queryFn: () =>
      reservationsApi.planning({ du, au, categorie_id: categorie ? Number(categorie) : null, q, occupes_seulement: occupes }),
    placeholderData: keepPreviousData,
  });

  const barresParMateriel = useMemo(() => {
    const m = new Map<number, BarrePlanning[]>();
    for (const b of data?.barres ?? []) m.set(b.materiel_id, [...(m.get(b.materiel_id) ?? []), b]);
    return m;
  }, [data]);

  const groupes = useMemo(() => {
    const g: { categorie: string; materiels: Planning["materiels"] }[] = [];
    for (const m of data?.materiels ?? []) {
      const nom = m.categorie ?? "Sans catégorie";
      if (g.length === 0 || g[g.length - 1].categorie !== nom) g.push({ categorie: nom, materiels: [] });
      g[g.length - 1].materiels.push(m);
    }
    return g;
  }, [data]);

  const maintenant = positionMaintenant(du, au);
  const style = { "--planning-jours": jours.length } as CSSProperties;

  // Glisser sur une zone libre : nouvelle réservation pour ce matériel et ces jours
  const indice = (e: PointerEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    return indiceJour(e.clientX - rect.left, rect.width, jours.length);
  };
  const debutGlisser = (e: PointerEvent<HTMLDivElement>, materielId: number) => {
    if (!peutReserver || e.button !== 0 || (e.target as HTMLElement).closest(".planning-barre")) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    piste.current = e.currentTarget;
    const i = indice(e);
    setBrouillon({ materielId, depart: i, courant: i });
  };
  const glisser = (e: PointerEvent<HTMLDivElement>) => {
    if (!brouillon || piste.current !== e.currentTarget) return;
    const i = indice(e);
    if (i !== brouillon.courant) setBrouillon({ ...brouillon, courant: i });
  };
  const finGlisser = () => {
    if (!brouillon || !data) return;
    const m = data.materiels.find((x) => x.id === brouillon.materielId);
    const a = Math.min(brouillon.depart, brouillon.courant);
    const b = Math.max(brouillon.depart, brouillon.courant);
    setBrouillon(null);
    piste.current = null;
    if (!m) return;
    setFormulaire({
      materiels: [{ id: m.id, reference: m.reference, designation: m.designation }],
      debut: `${jours[a].iso}T08:00`,
      fin: `${jours[b].iso}T18:00`,
    });
  };

  const ouvrirBarre = (b: BarrePlanning) => {
    if (b.reservation_id) setOuverte(b.reservation_id);
    else navigate(`/magasin/materiels/${b.materiel_id}`);
  };

  return (
    <div>
      <EnTetePage
        titre="Planning du matériel"
        sousTitre={
          data
            ? `${titrePeriode(du, au)} · ${data.total_materiels} matériel(s)${data.total_materiels > data.materiels.length ? ` (${data.materiels.length} affichés : affinez le filtre)` : ""}`
            : titrePeriode(du, au)
        }
        actions={
          <>
            <Link to="/magasin/reservations" className="btn-secondary">
              <List className="h-4 w-4" /> Liste des réservations
            </Link>
            {peutReserver && (
              <button type="button" className="btn-primary" onClick={() => setFormulaire({})}>
                <Plus className="h-4 w-4" /> Nouvelle réservation
              </button>
            )}
          </>
        }
      />

      <div className="barre-filtres card barre-liste mb-4 flex flex-wrap items-center gap-3 p-3">
        <div className="inline-flex" role="group" aria-label="Période">
          <button type="button" className="btn-secondary rounded-r-none px-2" onClick={() => setAncre(decaler(vue, ancre, -1))} aria-label="Période précédente">
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button type="button" className="btn-secondary -ml-px rounded-none" onClick={() => setAncre(jour)}>
            Aujourd'hui
          </button>
          <button type="button" className="btn-secondary -ml-px rounded-l-none px-2" onClick={() => setAncre(decaler(vue, ancre, 1))} aria-label="Période suivante">
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
        <div className="inline-flex" role="radiogroup" aria-label="Affichage">
          {(Object.keys(LIBELLES_VUE) as Vue[]).map((v, n) => (
            <button
              key={v}
              type="button"
              role="radio"
              aria-checked={vue === v}
              className={`${vue === v ? "btn-primary" : "btn-secondary"} ${n > 0 ? "-ml-px" : ""} ${n === 0 ? "rounded-r-none" : n === 2 ? "rounded-l-none" : "rounded-none"}`}
              onClick={() => setVue(v)}
            >
              {LIBELLES_VUE[v]}
            </button>
          ))}
        </div>
        <div className="relative min-w-[12rem] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input pl-9" value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder="Filtrer le matériel…" aria-label="Filtrer le matériel" />
        </div>
        <select className="input w-auto" value={categorie} onChange={(e) => setCategorie(e.target.value)} aria-label="Catégorie">
          <option value="">Toutes les catégories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nom}
            </option>
          ))}
        </select>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input type="checkbox" className="case-selection" checked={occupes} onChange={(e) => setOccupes(e.target.checked)} />
          Occupé seulement
        </label>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}

      <div className="card overflow-hidden">
        {isLoading ? (
          <Chargement />
        ) : !data || data.materiels.length === 0 ? (
          <EtatVide
            icone={<CalendarClock className="h-10 w-10" />}
            titre="Rien à afficher"
            description={occupes ? "Aucun matériel réservé ou prêté sur cette période." : "Aucun matériel ne correspond au filtre."}
          />
        ) : (
          <div className={`planning ${isFetching ? "opacity-80" : ""}`} style={style}>
            <div className="planning-grille">
              <div className="planning-coin">Matériel</div>
              <div className="planning-entete planning-jours">
                {jours.map((j) => (
                  <div key={j.iso} className={`planning-jour ${j.weekend ? "est-weekend" : ""} ${j.aujourdhui ? "est-aujourdhui" : ""}`}>
                    <span className="planning-jour-nom">{j.nom}</span>
                    <span className="planning-jour-num">{j.numero}</span>
                  </div>
                ))}
              </div>

              {groupes.map((g) => (
                <div key={g.categorie} className="contents">
                  <div className="planning-categorie">{g.categorie}</div>
                  {g.materiels.map((m) => (
                    <div key={m.id} className="contents">
                      <div className="planning-libelle">
                        <Link to={`/magasin/materiels/${m.id}`} className="truncate text-sm font-medium text-brand-800 hover:underline">
                          {m.reference}
                        </Link>
                        <span className="truncate text-xs text-slate-500" title={m.designation}>
                          {m.designation}
                        </span>
                      </div>
                      <div
                        className={`planning-piste ${peutReserver ? "" : "lecture-seule"}`}
                        onPointerDown={(e) => debutGlisser(e, m.id)}
                        onPointerMove={glisser}
                        onPointerUp={finGlisser}
                        onPointerCancel={() => setBrouillon(null)}
                      >
                        {jours.map((j, n) => (
                          <div
                            key={j.iso}
                            className={`planning-fond-jour ${j.weekend ? "est-weekend" : ""}`}
                            style={{ left: `${(n / jours.length) * 100}%`, width: `${100 / jours.length}%` }}
                          />
                        ))}
                        {maintenant !== null && <div className="planning-maintenant" style={{ left: `${maintenant}%` }} />}
                        {(barresParMateriel.get(m.id) ?? []).map((b, n) => {
                          const pos = positionBarre(b.debut, b.fin, du, au);
                          if (!pos) return null;
                          const classes = [
                            "planning-barre",
                            b.type,
                            b.statut === "non_honoree" ? "non-honoree" : "",
                            b.statut === "rendu" ? "rendu" : "",
                            b.en_retard ? "retard" : "",
                          ].join(" ");
                          return (
                            <button
                              key={`${b.type}-${b.reservation_id ?? b.mouvement_id}-${n}`}
                              type="button"
                              className={classes}
                              style={{ left: `${pos.gauche}%`, width: `${pos.largeur}%` }}
                              title={infoBulle(b)}
                              onClick={() => ouvrirBarre(b)}
                            >
                              {pos.coupeAvant && <ChevronLeft className="h-3 w-3 shrink-0" aria-hidden />}
                              <span className="truncate">{b.libelle}</span>
                            </button>
                          );
                        })}
                        {brouillon?.materielId === m.id && (
                          <div
                            className="planning-brouillon"
                            style={{
                              left: `${(Math.min(brouillon.depart, brouillon.courant) / jours.length) * 100}%`,
                              width: `${((Math.abs(brouillon.courant - brouillon.depart) + 1) / jours.length) * 100}%`,
                            }}
                          />
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-slate-600">
        <span>
          <span className="legende-pastille mr-1.5" style={{ background: "rgb(var(--planning-reservation))" }} /> Réservé
        </span>
        <span>
          <span className="legende-pastille mr-1.5" style={{ background: "repeating-linear-gradient(135deg, rgb(var(--statut-avertissement)) 0 4px, rgb(var(--p-ambre-700)) 4px 8px)" }} /> Non honoré
        </span>
        <span>
          <span className="legende-pastille mr-1.5" style={{ background: "rgb(var(--planning-pret))" }} /> En prêt
        </span>
        <span>
          <span className="legende-pastille mr-1.5" style={{ background: "rgb(var(--couleur-alerte))" }} /> En retard
        </span>
        <span>
          <span className="legende-pastille mr-1.5" style={{ background: "rgb(var(--p-encre-300))" }} /> Rendu
        </span>
        {peutReserver && <span className="text-slate-500">Glissez sur une ligne pour réserver ce matériel sur les jours choisis.</span>}
      </div>

      <FormulaireReservation
        ouvert={formulaire !== null}
        initial={formulaire ?? undefined}
        onFermer={() => setFormulaire(null)}
        onEnregistree={(r) => setOuverte(r.id)}
      />
      <DetailReservation id={ouverte} onFermer={() => setOuverte(null)} />
    </div>
  );
}
