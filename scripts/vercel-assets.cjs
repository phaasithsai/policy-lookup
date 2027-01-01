const fs = require("node:fs");
for (const [source, name] of [
  ["app/js/document-parser.js", "parser.js"],
  ["app/lib/jszip.min.js", "zip.js"]
]) fs.copyFileSync(source, "web/out/" + name);
for (const file of ["web/out/index.html", "web/out/editorial.webp", "web/out/bookmark.svg", "web/out/extension.svg",
                    "web/out/policy-lookup.svg", "web/out/policy-tab.png", "web/out/apple-touch-icon.png", "web/out/training/orders.csv", "web/out/training/it.csv", "web/out/training/accounts.csv",
                    "ml/evidence.py", "ml/desk.py", "ml/library_rank.py", "ml/lightweight.py",
                    "ml/router.py", "ml/ranking.py", "ml/case_files.py", "ml/service.py",
                    "ml/normalization.py", "ml/intent_features.py", "ml/tessdata/eng.traineddata", "ml/router.json", "ml/intent_terms.json", "ml/rank_weights.json", "ml/topics.txt", "app/js/intent-weights.js",
                    ...[16,32,48,128].map(n=>"browser-tools/icon"+n+".png"),
                    "browser-tools/manifest.json", "browser-tools/worker.js"]) fs.accessSync(file);

const pdfRoot = "web/node_modules/pdfjs-dist";
fs.mkdirSync("web/out/pdfjs", { recursive: true });
for (const file of ["build/pdf.min.mjs", "build/pdf.worker.min.mjs", "LICENSE", "cmaps", "standard_fonts", "wasm"]) {
  fs.cpSync(pdfRoot + "/" + file, "web/out/pdfjs/" + file.replace("build/", ""), { recursive: true });
}
