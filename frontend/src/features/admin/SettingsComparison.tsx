import type { RuntimeSettings } from "@/features/admin/contracts";
import { formatSetting, settingFields } from "@/features/admin/runtime-format";
import { StatusPill } from "@/components/ui/status-pill";
import { cn } from "@/lib/utils";

/**
 * Side-by-side runtime settings. Differences are stated in a "Difference" column as well as tinted,
 * so they are readable without colour. Values come only from the two stored revisions.
 */
export function SettingsComparison({ caption, leftLabel, rightLabel, left, right }: {
  caption: string; leftLabel: string; rightLabel: string; left: RuntimeSettings; right: RuntimeSettings;
}) {
  return (
    <div className="overflow-x-auto rounded-md border" tabIndex={0} role="region" aria-label={caption}>
      <table className="w-full min-w-[28rem] text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-muted text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="px-3 py-2 font-semibold">Setting</th>
            <th scope="col" className="px-3 py-2 font-semibold">{leftLabel}</th>
            <th scope="col" className="px-3 py-2 font-semibold">{rightLabel}</th>
            <th scope="col" className="px-3 py-2 font-semibold">Difference</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {settingFields.map(({ key, label }) => {
            const differs = formatSetting(key, left) !== formatSetting(key, right);
            return (
              <tr key={key} className={cn(differs && "bg-warning-soft/60")}>
                <th scope="row" className="px-3 py-2 font-medium">{label}</th>
                <td className={cn("px-3 py-2 break-words", differs && "font-semibold")}>{formatSetting(key, left)}</td>
                <td className={cn("px-3 py-2 break-words", differs && "font-semibold")}>{formatSetting(key, right)}</td>
                <td className="px-3 py-2">
                  {differs ? <StatusPill tone="warning">Differs</StatusPill> : <span className="text-xs text-muted-foreground">Same</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
