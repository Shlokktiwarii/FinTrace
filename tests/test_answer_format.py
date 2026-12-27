import json
import unittest

from fintrace.generation.answer_parser import AnswerFormatError, AnswerParser
from fintrace.generation.models import Evidence
from fintrace.generation.prompt_builder import EvidencePromptBuilder


class AnswerFormatTests(unittest.TestCase):
    evidence = [Evidence("E1", "chunk", "doc", "company", "url", 1, None, "passage")]
    valid = '{"answer":"Fact [E1]","citation_ids":["E1"],"abstained":false}'

    def test_plain_and_fenced(self):
        parser = AnswerParser()
        fence = "```"
        plain = parser.parse("test", self.valid, self.evidence)
        wrapped = f"{fence}json\n{self.valid}\n{fence}"
        self.assertEqual(parser.parse("test", wrapped, self.evidence), plain)

    def test_abstention(self):
        prompt = EvidencePromptBuilder().build_prompt("test", self.evidence)
        self.assertIn('"citation_ids": [], "abstained": true', prompt)
        raw = '{"answer":"Insufficient evidence","citation_ids":[],"abstained":true}'
        self.assertTrue(AnswerParser().parse("test", raw, self.evidence).abstained)

    def test_bad_citations_are_rejected(self):
        for changes, code in [
            ({"citation_ids": ["E1", "E1"]}, "duplicate_citations"),
            ({"citation_ids": ["private"]}, "unknown_citations"),
            ({"abstained": True}, "abstention_with_citations"),
            ({"citation_ids": []}, "missing_inline_citations"),
            ({"answer": "Fact [E2]"}, "unknown_inline_citations"),
        ]:
            with self.subTest(code=code), self.assertRaises(AnswerFormatError) as caught:
                raw = json.dumps({**json.loads(self.valid), **changes})
                AnswerParser().parse("test", raw, self.evidence)
            self.assertEqual(caught.exception.code, code)
            self.assertNotIn("private", str(caught.exception))

    def test_comments_outside_json_rejected(self):
        with self.assertRaises(AnswerFormatError) as caught:
            AnswerParser().parse("test", "Explanation " + self.valid, self.evidence)
        self.assertEqual(caught.exception.code, "invalid_json")
