import json
import logging
from typing import Any, Dict, List

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def parse_question_paper(pdf_bytes: bytes) -> List[Dict[str, Any]]:
    """
    Parses a PDF question paper and returns a structured list of questions
    and their evaluation criteria using Gemini 2.5 Flash.
    """
    api_key = get_settings().google_api_key.strip()
    if not api_key or api_key == "your-google-api-key-here":
        raise ValueError("Google API key is not configured.")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)

        prompt = """
You are an expert academic assistant.
Your task is to parse the uploaded question paper (and marking scheme, if present) and extract ALL individual questions.

CRITICAL INSTRUCTIONS:
1. Extract EVERY SINGLE QUESTION present on the paper. Do not skip questions even if they are optional (e.g. "Attempt any 5").
2. If the paper is divided into sections (e.g., Section A, Section B) or has specific attempt instructions (e.g., "Attempt any 6 out of 8"), you MUST prepend this context directly into the `question_text` so the teacher knows the context.
   Example: "[Section A - Attempt 6 of 8] Q1. What is..."
3. For each question, formulate a "model_answer" and a list of evaluation "criteria".
4. Make sure the total marks of criteria for a question sum up to the question's total_marks.
5. Return the output strictly as a JSON list of question objects, with NO other text or markdown block backticks.

Output schema format:
[
  {
    "question_text": "[Section A] Q1. The full text of the question",
    "model_answer": "A detailed model answer suitable for checking against",
    "total_marks": 10,
    "criteria": [
      {
        "concept": "The core concept to look for",
        "marks": 5,
        "min_similarity": 0.6,
        "keywords": ["keyword1", "keyword2"]
      }
    ]
  }
]
"""

        content_parts = [
            types.Part.from_text(text=prompt),
            types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf")
        ]

        # Use gemini-2.5-flash as the primary, fallback to lite if needed.
        for model_name in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=content_parts,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                    )
                )
                text = response.text.strip() if response.text else ""
                if text:
                    # Parse the JSON directly
                    questions = json.loads(text)
                    return questions
            except Exception as model_err:
                logger.warning(f"parse_question_paper Model {model_name} failed: {model_err}")
                continue

        raise RuntimeError("All Gemini models failed to parse the paper.")

    except Exception as e:
        logger.error(f"Failed to parse question paper: {e}", exc_info=True)
        raise

def split_student_answer_sheet(full_text: str, questions: List[Dict[str, Any]]) -> Dict[str, str]:
    """
    Parses a full student answer sheet's extracted text and splits the answers by question.
    Returns a dictionary mapping question_id (as string) to the student's answer text.
    """
    api_key = get_settings().google_api_key.strip()
    if not api_key or api_key == "your-google-api-key-here":
        raise ValueError("Google API key is not configured.")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)

        questions_context = json.dumps([
            {"question_id": str(q["id"]), "question_text": q["question_text"]} 
            for q in questions
        ], indent=2)

        prompt = f"""
You are an expert grading assistant.
I have extracted the text of a student's full exam answer sheet.
The exam contains the following questions:
{questions_context}

Here is the extracted text of the student's answer sheet:
<student_answer>
{full_text}
</student_answer>

Your task is to read the extracted text and segment the specific text written by the student that answers each question.
Map the extracted text to the corresponding question_id.
If the student did not answer a specific question, return an empty string for that question_id.

Return strictly a JSON object mapping the question_id (as string) to the extracted answer text.
Do NOT include markdown block backticks or any other text.
Example format:
{{
  "1": "The answer to question 1...",
  "2": "The answer to question 2...",
  "3": ""
}}
"""

        content_parts = [
            types.Part.from_text(text=prompt)
        ]

        for model_name in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=content_parts,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                    )
                )
                text = response.text.strip() if response.text else ""
                if text:
                    result = json.loads(text)
                    return result
            except Exception as model_err:
                logger.warning(f"split_student_answer_sheet Model {model_name} failed: {model_err}")
                continue

        raise RuntimeError("All Gemini models failed to split the answer sheet.")

    except Exception as e:
        logger.error(f"Failed to split answer sheet: {e}", exc_info=True)
        raise
