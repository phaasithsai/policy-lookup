const fs = require("node:fs");
for (const [source, name] of [
  ["app/js/document-parser.js", "parser.js"],
  ["app/lib/jszip.min.js", "zip.js"]
]) fs.copyFileSync(source, "web/out/" + name);
for (const file of ["web/out/index.html", "web/out/training/accounts.csv",
                    "ml/intent_terms.json", "ml/rank_weights.json", "ml/topics.txt", "app/js/intent-weights.js",
                    "browser-tools/manifest.json"]) fs.accessSync(file);
