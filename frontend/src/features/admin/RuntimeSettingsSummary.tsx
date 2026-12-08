import type { RuntimeSettings } from "@/features/admin/api";

export function RuntimeSettingsSummary({ settings }: { settings: RuntimeSettings }) {
  const entries = [
    ["Model", settings.model],
    ["Temperature", settings.temperature],
    ["Maximum output tokens", settings.max_output_tokens],
    ["Request timeout", `${settings.timeout_seconds} s`],
    ["Keep-alive", settings.keep_alive === "-1" ? "Indefinite" : settings.keep_alive],
  ] as const;
  return (
    <dl className="grid gap-3 sm:grid-cols-2">
      {entries.map(([label, value]) => (
        <div key={label} className="min-w-0 rounded-md bg-muted px-3 py-2">
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="text-sm font-medium break-words">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
