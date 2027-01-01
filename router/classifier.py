# router/classifier.py

import re
from dataclasses import dataclass


@dataclass
class Classification:
    task: str
    reasoning_level: str


def _words(pattern: str) -> re.Pattern:
    """Match whole words, optionally plural. Digits and ``_`` also end a word."""
    return re.compile(rf"(?<![^\W\d_])(?:{pattern})s?(?![^\W\d_])", re.IGNORECASE)


# Checked in order; the first match decides.
RULES = (
    (_words("image|photo|photograph|photography|picture|ocr|diagram"), Classification("vision", "medium")),
    (_words("python|javascript|java|code|coding|bug|debug|debugging|function|(?:my|postgre|no)?sql|sqlite|api"), Classification("coding", "high")),
    (_words("translat(?:e|ed|ing|ion|or)|french|spanish|german"), Classification("translation", "low")),
    (_words("summari[sz](?:e|ed|ing)|summary|summaries|shorten(?:ed|ing)?"), Classification("summarization", "low")),
)


class PromptClassifier:

    def classify(self, prompt: str) -> Classification:
        for pattern, classification in RULES:
            if pattern.search(prompt):
                return classification
        return Classification("general", "medium")
