import type { ReactNode } from "react";

interface Props {
  label: string;
  requis?: boolean;
  erreur?: string;
  aide?: string;
  children: ReactNode;
  className?: string;
}

/** Libellé + champ + message d'erreur. */
export function Champ({ label, requis, erreur, aide, children, className }: Props) {
  return (
    <div className={className}>
      <label className="label">
        {label}
        {requis && <span className="ml-0.5 text-red-500">*</span>}
      </label>
      {children}
      {erreur ? (
        <p className="mt-1 text-xs text-red-600">{erreur}</p>
      ) : (
        aide && <p className="mt-1 text-xs text-slate-400">{aide}</p>
      )}
    </div>
  );
}
