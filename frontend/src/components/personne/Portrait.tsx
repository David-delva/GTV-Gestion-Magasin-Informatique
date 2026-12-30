import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";

/** Adresse locale d'un fichier reçu de l'API, libérée quand il change ou disparaît. */
export function useUrlObjet(blob: Blob | undefined): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!blob) return;
    const u = URL.createObjectURL(blob);
    setUrl(u);
    return () => {
      URL.revokeObjectURL(u);
      setUrl(null);
    };
  }, [blob]);
  return url;
}

function initiales(nom: string): string {
  const mots = nom.trim().split(/\s+/);
  const dernier = mots.length > 1 ? mots[mots.length - 1][0] : "";
  return `${mots[0]?.[0] ?? ""}${dernier}`.toUpperCase();
}

interface Props {
  /** Doit contenir le nom du fichier : il change à chaque remplacement, ce qui recharge l'image */
  cle: readonly unknown[];
  charger: () => Promise<Blob>;
  presente: boolean;
  nom: string;
  className?: string;
}

/** Image reçue de l'API, cadrée par le haut pour ne pas couper le visage ; à défaut, les initiales. */
export function Portrait({ cle, charger, presente, nom, className = "" }: Props) {
  const { data } = useQuery({
    queryKey: cle,
    queryFn: charger,
    enabled: presente,
    staleTime: Infinity,
    gcTime: 5 * 60_000,
  });
  const url = useUrlObjet(data);
  if (presente && url) return <img src={url} alt={`Photo de ${nom}`} className={`object-cover object-top ${className}`} />;
  return (
    <div className={`flex items-center justify-center bg-slate-100 font-display font-bold text-slate-400 ${className}`} aria-hidden>
      {initiales(nom)}
    </div>
  );
}
