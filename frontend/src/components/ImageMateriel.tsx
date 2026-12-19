import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ImageOff } from "lucide-react";
import { imagesApi } from "@/api/endpoints";
import { Spinner } from "@/components/Feedback";

interface Props {
  materielId: number;
  nom: string;
  className?: string;
  alt?: string;
}

/** Image servie par l'API (authentifiée) : téléchargée en blob puis affichée via une URL locale. */
export function ImageMateriel({ materielId, nom, className = "", alt = "" }: Props) {
  const { data: blob, isLoading, isError } = useQuery({
    queryKey: ["image", materielId, nom],
    queryFn: () => imagesApi.contenu(materielId, nom),
    staleTime: Infinity,
    gcTime: 5 * 60_000,
  });
  const [url, setUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!blob) return;
    const u = URL.createObjectURL(blob);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [blob]);

  if (isLoading) {
    return (
      <div className={`flex items-center justify-center bg-slate-100 ${className}`}>
        <Spinner />
      </div>
    );
  }
  if (isError || !url) {
    return (
      <div className={`flex items-center justify-center bg-slate-100 text-slate-300 ${className}`}>
        <ImageOff className="h-6 w-6" />
      </div>
    );
  }
  return <img src={url} alt={alt} className={className} />;
}
