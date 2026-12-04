import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// The built app is served by server.py (same origin as the API, so no CORS).
// In development (`npm run dev`), Vite serves the app on :5173 and forwards /api
// to the running server. The forwarded request is rewritten to look same-origin,
// because server.py refuses writes whose Origin isn't its own.
const SERVER = "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [react()],
  base: "/next/",
  server: {
    proxy: {
      "/api": { target: SERVER, changeOrigin: true, headers: { origin: SERVER } },
    },
  },
  test: { environment: "node" },
});
