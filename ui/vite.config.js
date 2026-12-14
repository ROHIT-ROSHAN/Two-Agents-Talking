import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The UI calls the FastAPI backend at /api. In development, Vite forwards
// those requests to uvicorn on port 8000, so no CORS setup is needed.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
    },
  },
});
