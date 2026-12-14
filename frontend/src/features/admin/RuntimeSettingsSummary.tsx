import type { RuntimeSettings } from "@/features/admin/api";
import { formatSetting, settingFields } from "@/features/admin/runtime-format";
import { Facts } from "@/features/admin/ui";

export function RuntimeSettingsSummary({ settings, columns = 2 }: { settings: RuntimeSettings; columns?: 2 | 3 }) {
  return (
    <Facts columns={columns}
      items={settingFields.filter(({ key }) => key !== "keep_alive" || settings.provider !== "bedrock")
        .map(({ key, label }) => [label, formatSetting(key, settings)] as const)} />
  );
}
