"""Auto-routing looks at whole words, not letters inside other words."""

import pytest

from router.classifier import PromptClassifier


@pytest.mark.parametrize("prompt, task", [
    ("Explain democracy", "general"),
    ("A mediocre film", "general"),
    ("What is the capital of Peru?", "general"),
    ("Is Germany in the EU?", "general"),
    ("Therapist or psychologist?", "general"),
    ("Run OCR on this", "vision"),
    ("Describe these images.", "vision"),
    ("Tips for photography", "vision"),
    ("Fix the bugs, please", "coding"),
    ("Help me debug this", "coding"),
    ("Is python3 faster?", "coding"),
    ("what does my_function do", "coding"),
    ("Tune a PostgreSQL query", "coding"),
    ("Design REST APIs", "coding"),
    ("JavaScript closures", "coding"),
    ("Say hello in French", "translation"),
    ("I need this translated", "translation"),
    ("Summarize this", "summarization"),
    ("a shortened version", "summarization"),
])
def test_task(prompt, task):
    assert PromptClassifier().classify(prompt).task == task
