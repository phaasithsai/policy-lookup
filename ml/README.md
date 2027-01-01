# Local matching

Start from the project root with `python ml/desk.py` and open http://localhost:3000. The prebuilt frontend is in web/out. To rebuild it after a fresh checkout run `npm --prefix web ci` then `npm run build`. Use Python 3.12 with `python -m pip install -r ml/requirements.txt`. Run `npm ci` at the root for Node test dependencies. Run `npm test` and then `npm run test:live` with the server running. See DEPLOY.md for Vercel settings.

## Search

Use a CSV with Policy ID, Policy Name, Conditions, Resolution and Exceptions. Question and Answer are aliases. The parser can normalize spacing and line endings during extraction. The response copies the stored resolution without generation. ID, title, then conditions are checked as whole fields ignoring case and whitespace differences. Exact is a document lookup, not proof that a customer qualifies. Check the conditions and exceptions. Duplicate keys require review. No answer is invented for an empty resolution.

Python uses word and character TF-IDF cosine similarity, unique one-edit spelling suggestions, and a bounded SVM intent boost when the query and title support it. Approximate results always require review. Similarity is not a probability. The new frontend keeps imports in tab memory. Refresh to clear the session. Training examples are fictional and are replaced when you import your own policies. See DEPLOY.md for public configuration. Browser tools send selected text by message, without putting case text in a URL. The extension source lives in browser-tools.

## Supervised fallback

The existing router can abstain. For the 18 sample topics, a logistic classifier and a two-hidden-layer neural network must then agree before the app can suggest a policy. Explicit exclusions and evidence checks still apply. The frozen weights live in ml/router.json and work in both runtime modes. Training uses scikit-learn offline.

The local public folder contains the evaluation archive. Read models.txt, accuracy.txt and sources.txt there for training settings, first-run results and reproduction steps. Keep this folder out of the website. Tests on synthetic cases do not measure accuracy on real customer tickets.

## Training

The [Bitext customer support dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) by Bitext is hybrid synthetic English data under [CDLA-Sharing-1.0](https://cdla.dev/sharing-1-0/). See metrics.json for the pinned source, checksum, split counts and scores. Only instructions and intent labels are used. Responses are excluded. No raw corpus is bundled.

Download the CSV from the source URL in metrics.json. Run `python ml/train_intent.py path/to/bitext.csv` to regenerate the weights shared by Python and JavaScript. Fit on grouped training examples, select by validation macro F1, refit on development data and evaluate rounded coefficients on the held-out split. Groups use sorted unique normalized words after removing placeholders. Templates may still overlap. Scores measure 27-way intent classification before abstention, not retrieval quality or performance on real workloads. The abstention thresholds assume the shipped LinearSVC. Recheck them if retraining changes the winner.

The JavaScript regression cases are hand-built development checks, not a representative benchmark. For production evaluation use independently labelled tickets from your own policy library.

## Case files

On Lookup, choose Upload case or drop a single file. Cases go to the Python service and are not added to the policy library. Use View case text to inspect or correct extracted text. The suggested response is the stored policy wording. Review conditions and exceptions before using it. To change the document used for matching, use Library.

The extraction limit is 10 MB and 12,000 characters per case. PDFs support up to 30 pages with up to five scanned pages. OCR uses local Tesseract with English language data on PATH or in the standard Windows Tesseract-OCR folder. EML uses the subject and message body without attachments. DOCX and XLSX use text and cells. Other UTF-8 text exports can be read directly. Run python ml/test_case_files.py to test extraction and node tests/lookup-live.js with the server running for sample case checks.

## Cross-library tests

The local archive has 12 fictional CSVs in public/testing/libraries. Load BAK, CITY and MUS together to reproduce the final scenario set in public/testing/final_blind.csv. The model settings and first-run results are in public/models.txt and public/accuracy.txt. Use Python 3.12, Node and the project dependencies. From the root, run the following once for an additional in-process local check. The runner refuses to overwrite a previous result.

```powershell
$env:POLICY_COMPACT='0'
python -B ml/library_check.py final_blind BAK,CITY,MUS --retest
```

Use a new set name and freeze its libraries using --freeze before adding future cases. Additional results are diagnostics once a test has influenced development.