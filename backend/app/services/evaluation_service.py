"""Grade an interview answer with the AI, using the question's rubric."""

from app.models.question import Question
from app.schemas.ai import AnswerEvaluation
from app.services.ai_service import AIProvider
from app.services.prompts import evaluation_system_prompt, evaluation_user_prompt
from app.services.scoring import rubric_score


async def evaluate_answer(
    ai: AIProvider, question: Question, answer: str, is_transcript: bool
) -> tuple[AnswerEvaluation, int]:
    """Return the model's evaluation and the final 0-10 score.

    The final score is computed from rubric coverage (more consistent between runs than
    a single number from the model). If the model didn't grade every rubric point, its
    own score is used instead.
    """
    rubric = [str(p) for p in (question.rubric_points or [])]
    evaluation = await ai.chat_json(
        evaluation_system_prompt(is_transcript),
        evaluation_user_prompt(
            question.text, question.reference_answer, rubric, question.expected_keywords or [], answer
        ),
        AnswerEvaluation,
        temperature=0,
    )
    computed = rubric_score(evaluation.rubric_coverage, rubric, evaluation.incorrect_statements)
    return evaluation, computed if computed is not None else evaluation.score
