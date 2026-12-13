import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.openai_client import generate_spelling_words, generate_word_problem


class OpenAICompletionTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        client_patch = patch("app.openai_client._get_client", return_value=self.client)
        client_patch.start()
        self.addCleanup(client_patch.stop)

    def mock_completion(self, content: str | None) -> None:
        self.client.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
        )

    def test_word_problem_normalizes_valid_completion(self):
        self.mock_completion(
            '```json\n{"question": " How many? ", "answer": 8, "equation": " 3 + 5 "}\n```'
        )
        self.assertEqual(
            generate_word_problem(3, "easy", "addition"),
            {"question": "How many?", "answer": 8.0, "equation": "3 + 5"},
        )

    def test_word_problem_accepts_missing_equation(self):
        self.mock_completion('{"question": "How many?", "answer": 8}')
        self.assertEqual(
            generate_word_problem(3, "easy", "addition"),
            {"question": "How many?", "answer": 8.0},
        )

    def test_spelling_words_normalize_valid_completion(self):
        self.mock_completion(
            '{"words": [{"word": " Apple ", "hint": " A fruit ", "difficulty": " EASY "},'
            ' {"word": " Banana "}]}'
        )
        self.assertEqual(
            generate_spelling_words(3, 2),
            [
                {"word": "apple", "hint": "A fruit", "difficulty": "easy"},
                {"word": "banana", "hint": "", "difficulty": "medium"},
            ],
        )

    def test_empty_completions_return_none(self):
        for content in (None, ""):
            with self.subTest(content=content):
                self.mock_completion(content)
                self.assertIsNone(generate_word_problem(3, "easy", "addition"))
                self.assertIsNone(generate_spelling_words(3, 1))

    def test_empty_spelling_word_list_returns_none(self):
        self.mock_completion('{"words": []}')
        self.assertIsNone(generate_spelling_words(3, 1))

    def test_word_problem_rejects_malformed_completion(self):
        for content in (
            "not JSON",
            "[]",
            '{"question": 3, "answer": 8}',
            '{"question": "How many?", "answer": "8"}',
            '{"question": "How many?", "answer": true}',
            '{"question": "How many?", "answer": 8, "equation": 8}',
        ):
            with self.subTest(content=content):
                self.mock_completion(content)
                self.assertIsNone(generate_word_problem(3, "easy", "addition"))

    def test_spelling_words_reject_malformed_completion(self):
        for content in (
            "not JSON",
            "[]",
            '{"words": null}',
            '{"words": {"word": "apple"}}',
            '{"words": ["apple"]}',
            '{"words": [{"word": null}]}',
            '{"words": [{"word": "apple", "hint": 3}]}',
            '{"words": [{"word": "apple"}, {"word": "pear", "difficulty": []}]}',
        ):
            with self.subTest(content=content):
                self.mock_completion(content)
                self.assertIsNone(generate_spelling_words(3, 1))
