import { fileURLToPath } from "node:url";

export default {
  output: "export",
  outputFileTracingRoot: fileURLToPath(new URL(".", import.meta.url)),
  env: { NEXT_PUBLIC_POLICY_VERCEL: process.env.VERCEL === "1" ? "1" : "0" },
  devIndicators: false,
  experimental: { cpus: 2 },
};
