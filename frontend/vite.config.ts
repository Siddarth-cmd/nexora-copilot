import react, { reactCompilerPreset } from '@vitejs/plugin-react'
import babel from '@rolldown/plugin-babel'
import { defineConfig } from 'vite'
import { fileURLToPath, URL } from 'node:url'

// https://vite.dev/config/
export default defineConfig({
  resolve: {alias: {'@': fileURLToPath(new URL('./src',import.meta.url))}},
  plugins: [
    {
      name: 'offline-desktop-fonts',
      transformIndexHtml(html) {
        return process.env.VITE_SUPABASE_URL === 'http://127.0.0.1:58123'
          ? html.replace(/<link [^>]*https:\/\/fonts\.[^>]*>/g, '')
          : html;
      },
    },
    react(),
    babel({ presets: [reactCompilerPreset()] })
  ],
})

