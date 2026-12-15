import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
	plugins: [react()],
	// Used by "npm run dev" only. In normal use FastAPI serves the built page.
	server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
