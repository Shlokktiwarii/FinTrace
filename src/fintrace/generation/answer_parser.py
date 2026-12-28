import json
import re

from fintrace.generation.models import Citation, Evidence, GeneratedAnswer


_CITATION_PATTERN = re.compile(r"\[(E\d+)\]")


class AnswerFormatError(ValueError):
    """A model output violation with a safe, fixed diagnostic code."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


class AnswerParser:
    """Parse structured LLM output and validate evidence references."""

    def parse(
        self,
        question: str,
        response: str,
        evidence: list[Evidence],
    ) -> GeneratedAnswer:
        # Accept only one complete Markdown fence around the entire JSON object.
        fenced = re.fullmatch(
            r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```",
            response.strip(), flags=re.IGNORECASE | re.DOTALL,
        )
        try:
            payload = json.loads(fenced.group(1) if fenced else response)
        except json.JSONDecodeError as exc:
            raise AnswerFormatError(
                "invalid_json",
                "LLM response must be valid JSON"
            ) from exc

        if not isinstance(payload, dict):
            raise AnswerFormatError(
                "invalid_object",
                "LLM response must be a JSON object")

        answer = payload.get("answer")
        citation_ids = payload.get("citation_ids")
        abstained = payload.get("abstained")

        if not isinstance(answer, str) or not answer.strip():
            raise AnswerFormatError(
                "invalid_answer",
                "Answer must be a non-empty string")

        if not isinstance(citation_ids, list):
            raise AnswerFormatError(
                "invalid_citation_list",
                "citation_ids must be a list")

        if not all(
            isinstance(item, str)
            for item in citation_ids
        ):
            raise AnswerFormatError(
                "invalid_citation_type",
                "Every citation ID must be a string")

        if not isinstance(abstained, bool):
            raise AnswerFormatError(
                "invalid_abstention_flag",
                "abstained must be a boolean")

        allowed_ids = {item.evidence_id for item in evidence}

        if len(citation_ids) != len(set(citation_ids)):
            raise AnswerFormatError(
                "duplicate_citations",
                "Duplicate citation IDs are not allowed")

        invalid_ids = set(citation_ids) - allowed_ids

        if invalid_ids:
            raise AnswerFormatError(
                "unknown_citations",
                "Unknown evidence IDs in citation_ids"
            )

        # Every inline citation must refer to supplied evidence.
        inline_ids = set(_CITATION_PATTERN.findall(answer))

        if inline_ids - allowed_ids:
            raise AnswerFormatError(
                "unknown_inline_citations",
                "Answer contains references to unknown evidence IDs"
            )

        # Ensure structured citation metadata covers inline citations.
        if not inline_ids.issubset(set(citation_ids)):
            raise AnswerFormatError(
                "missing_inline_citations",
                "Inline citations are missing from citation_ids"
            )

        if abstained and citation_ids:
            raise AnswerFormatError(
                "abstention_with_citations",
                "Abstained answers must not claim supporting citations"
            )

        return GeneratedAnswer(
            question=question,
            answer=answer.strip(),
            citations=tuple(
                Citation(evidence_id=item)
                for item in citation_ids
            ),
            abstained=abstained,
        )
