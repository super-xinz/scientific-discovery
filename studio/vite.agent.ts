import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"
import path from "node:path"
export default defineConfig({
  plugins: [react(),tailwindcss()],
  resolve:{alias:{cn:path.resolve("src/shadcn/cn.ts")}},
  define:{"process.env.NODE_ENV":JSON.stringify("production")},
  build:{
    outDir:"assistant-dist",
    lib:{entry:"src/shadcn/Assistant.jsx",formats:["es"],fileName:()=>"app.js"},
    rollupOptions:{output:{assetFileNames:"[name][extname]"}}
  }
})
