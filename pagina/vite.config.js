import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue()],
  base: './', // indirizzi relativi: su GitHub Pages il sito sta in una sottocartella
  server: { fs: { allow: ['..'] } }, // supabase.json è fuori da questa cartella
})
