export default { env: { NEXT_PUBLIC_POLICY_VERCEL: process.env.VERCEL === "1" ? "1" : "0" }, output: "export", devIndicators: false, experimental: { cpus: 2 } };
