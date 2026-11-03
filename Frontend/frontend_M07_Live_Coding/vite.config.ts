import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

/**
 * M07 — Live Coding, on its reserved port 5207 (PORTS.txt: 5200 + module number).
 *
 * `@ai/core` is aliased as SOURCE from the sibling Platform_Core checkout, the
 * same way Platform_Shell does it: only its stylesheet is used here, but
 * resolving it this way means the design tokens are always the ones the shell
 * ships, never a pinned copy that drifted.
 */
const here = dirname(fileURLToPath(import.meta.url));
const core = resolve(here, "../../../Platform_Core/src");

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: [
      { find: /^@ai\/core\/styles\.css$/, replacement: resolve(core, "styles.css") },
      { find: /^@ai\/core$/, replacement: resolve(core, "index.ts") },
    ],
    // Core's own React would otherwise be a second copy next to this app's.
    dedupe: ["react", "react-dom"],
  },
  server: {
    port: 5207,
    strictPort: true,
    fs: { allow: [resolve(here, "../../..")] },
    // M07's own backend (PORTS.txt: 8100 + module number), for `?backend=on`.
    proxy: { "/v1/coding": { target: "http://127.0.0.1:8107", changeOrigin: true } },
  },
  preview: { port: 5207 },
});
