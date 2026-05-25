**Onboarding Guide for Graders — AI Evaluation System**

Purpose
- Help human graders understand automated evaluations, interpret results, and perform review/overrides.

Quick Start (UI)
- Open the app and sign in.
- Navigate to the `Evaluate` or `Review` page for an exam.
- Select an answer to review: you will see the student answer, per-concept matches, highlight spans, and the system score.

How the system scores (brief)
- The system compares the student answer against a list of expected concepts using semantic embeddings (Sentence-BERT).
- Each concept has a configured `marks` value and a `min_similarity` threshold.
- If the similarity between the answer and a concept >= threshold, full marks for that concept are awarded (no partial credit currently).
- The final score is the sum of awarded marks. A confidence value (0–1) and a short summary are provided.

Interpreting the UI
- `Matched` / `Not matched`: shows whether the concept threshold was met.
- `Similarity`: numerical value (0–1) showing closeness between answer and concept.
- `Highlight`: the system attempts to show the sentence window that best matches the concept (keyword overlap heuristic).
- `Confidence`: system-level confidence combining average similarity and unmatched concept penalty.

Reviewer actions
- If you agree with the automated marks: approve to finalize.
- If you disagree: override the marks (adjust per-concept marks or total), add a rationale comment, and save.
- Use the highlight as a suggestion — the matched span may be imperfect for paraphrased answers.

Common grading patterns
- Paraphrase acceptance: embeddings often match paraphrases; trust similarity but check for conceptual correctness.
- Missing details: if an answer mentions a concept superficially but misses critical detail, deduct partial credit manually.
- Multiple concepts: ensure marks are only awarded once per concept unless question intentionally allows repetition.

When to escalate to teachers
- Low confidence (< 0.4) but high marks awarded — review for false positives.
- Student answer is ambiguous or contains conflicting statements.
- OCR-extracted text is garbled (check original upload file).

Troubleshooting
- No highlights or low-quality highlights: run text cleaning or inspect original answer for formatting issues.
- Embeddings failing to load: check backend logs — the embedding model is loaded at startup. Confirm `embedding_model` in `backend/app/core/config.py`.
- spaCy model missing: run `python -m spacy download en_core_web_sm` on the backend environment.

Editing evaluation rules
- Criteria (concepts and thresholds) are stored in the DB model `Criteria`. Use the admin UI or database scripts to adjust `min_similarity` and `marks`.

Contact / Support
- For model/threshold changes or repeated grading errors, contact the engineering team and provide example (question, student answer, expected result).

Notes
- The system currently uses pre-trained Sentence-BERT (`all-MiniLM-L6-v2`) and spaCy (`en_core_web_sm`), without domain fine-tuning. Consider fine-tuning on your dataset for better accuracy.
