import {build} from "esbuild"
import {chdir} from "node:process"
import {fileURLToPath} from "node:url"
chdir(fileURLToPath(new URL("../",import.meta.url)))
await build({entryPoints:["src.jsx"],bundle:true,outfile:"desktop/macos/notar.workspace.js",format:"iife",minify:true,target:"safari16",loader:{".woff2":"dataurl",".woff":"dataurl"},define:{"process.env.NODE_ENV":'"production"'}})
