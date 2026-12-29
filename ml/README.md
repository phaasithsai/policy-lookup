# Local matching

Start from the project root with `python ml/desk.py` and open http://localhost:3000. The prebuilt frontend is in web/out. To rebuild it after a fresh checkout run `npm --prefix web ci` then `npm run build`. Use Python 3.12 with `python -m pip install -r ml/requirements.txt`. Run `npm ci` in the root for the legacy portal and Node tests. Run `npm test`. The previous Node portal remains available separately via `npm run start:legacy` on the same port after stopping Python. Vercel configuration targets the legacy app.

## Search

Use a CSV with Policy ID, Policy Name, Conditions, Resolution and Exceptions. Question and Answer are aliases. The parser can normalize spacing and line endings during extraction. The response copies the stored resolution without generation. ID, title, then conditions are checked as whole fields ignoring case and whitespace differences. Exact is a document lookup, not proof that a customer qualifies. Check the conditions and exceptions. Duplicate keys require review. No answer is invented for an empty resolution.

Python uses word and character TF-IDF cosine similarity, unique one-edit spelling suggestions, and a bounded SVM intent boost when the query and title support it. Approximate results always require review. Similarity is not a probability. The new frontend keeps imports in tab memory. Refresh to clear the session. Training examples are fictional and are replaced when you import your own policies. See DEPLOY.md for public configuration. Browser tools send selected text by message, without putting case text in a URL. The previous portal and extension in the legacy folders are separate.

## Training

The [Bitext customer support dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) by Bitext is hybrid synthetic English data under [CDLA-Sharing-1.0](https://cdla.dev/sharing-1-0/). See metrics.json for the pinned source, checksum, split counts and scores. Only instructions and intent labels are used. Responses are excluded. No raw corpus is bundled.

Download the CSV from the source URL in metrics.json. Run `python ml/train_intent.py path/to/bitext.csv` to regenerate the weights shared by Python and JavaScript. Fit on grouped training examples, select by validation macro F1, refit on development data and evaluate rounded coefficients on the held-out split. Groups use sorted unique normalized words after removing placeholders. Templates may still overlap. Scores measure 27-way intent classification before abstention, not retrieval quality or performance on real workloads. The abstention thresholds assume the shipped LinearSVC. Recheck them if retraining changes the winner.

The JavaScript regression cases are hand-built development checks, not a representative benchmark. For production evaluation use independently labelled tickets from your own policy library.

## Case files

On Lookup, choose Upload case or drop a single file. Cases go to the Python service and are not added to the policy library. Use View case text to inspect or correct extracted text. The suggested response is the stored policy wording. Review conditions and exceptions before using it. To change the document used for matching, use Library.

The extraction limit is 10 MB and 12,000 characters per case. PDFs support up to 30 pages with up to five scanned pages. OCR uses local Tesseract with English language data on PATH or in the standard Windows Tesseract-OCR folder. EML uses the subject and message body without attachments. DOCX and XLSX use text and cells. Other UTF-8 text exports can be read directly. Run python ml/test_case_files.py to test extraction and node tests/lookup-live.js with the server running for sample case checks.
