import { providerColor, providerLabel } from "../services/providers";

export function ProviderName({ name }: { name: string | null | undefined }) {
  if (!name) return <>—</>;
  return (
    <span className="provider-name">
      <span className="provider-name__key" style={{ background: providerColor(name) }} />
      {providerLabel(name)}
    </span>
  );
}
