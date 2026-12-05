import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Relative base so the build works at a GitHub Pages project URL
// (https://user.github.io/indiaciv/) and at a custom domain.
export default defineConfig({
  base: './',
  publicDir: '../public',
  plugins: [react()],
  build: { outDir: 'dist', sourcemap: false, chunkSizeWarningLimit: 1600 },
})
