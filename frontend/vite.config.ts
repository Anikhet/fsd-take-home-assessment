import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
	plugins: [react()],
	// "/src" is read from the project root, so no Node path helpers are needed.
	resolve: { alias: { "@": "/src" } },
	// Used by "npm run dev" only. In normal use FastAPI serves the built page.
	server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});
