import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

export default function verifyTarget() {
  const jaeger = process.env.E2E_HANDOVER === "1" ? [] : ["--jaeger"];
  execFileSync("uv", ["run", "--frozen", "--no-sync", "python", "-m", "scripts.test_target", ...jaeger], {
    cwd: resolve(process.cwd(), "../backend"),
    stdio: "inherit",
  });
}
