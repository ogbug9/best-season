import json
from pathlib import Path

from django.core.exceptions import ValidationError
from wagtail import blocks

from core.editorial_seed import initialize_page_stream


QUIZ_DEFAULT = {
    "kicker": "ВИКТОРИНА",
    "title": "Хорошо ли вы знаете «Лучший сезон»?",
    **json.loads((Path(__file__).parent / "data" / "about_quiz.json").read_text(encoding="utf-8")),
}


class QuizOptionBlock(blocks.StructBlock):
    label = blocks.CharBlock(label="Вариант ответа")
    correct = blocks.BooleanBlock(required=False, label="Правильный")


class QuizQuestionBlock(blocks.StructBlock):
    prompt = blocks.CharBlock(label="Вопрос")
    options = blocks.ListBlock(QuizOptionBlock(), min_num=2, label="Ответы")
    explanation = blocks.TextBlock(label="Пояснение после ошибки")

    def clean(self, value):
        cleaned = super().clean(value)
        if sum(option["correct"] for option in cleaned["options"]) != 1:
            raise blocks.StructBlockValidationError(block_errors={
                "options": ValidationError("Отметьте один правильный ответ."),
            })
        return cleaned


class AboutQuizBlock(blocks.StructBlock):
    show = blocks.BooleanBlock(required=False, default=True, label="Показывать")
    kicker = blocks.CharBlock(label="Надзаголовок")
    title = blocks.CharBlock(label="Заголовок")
    questions = blocks.ListBlock(QuizQuestionBlock(), min_num=1, label="Вопросы")
    praise = blocks.ListBlock(blocks.CharBlock(), min_num=1, label="Реакции на правильный ответ")
    perfect = blocks.CharBlock(label="Заголовок при всех правильных ответах")
    result_title = blocks.CharBlock(label="Заголовок при другом результате")
    result_text = blocks.TextBlock(label="Подпись результата")
    book = blocks.CharBlock(label="Кнопка бронирования")
    reset = blocks.CharBlock(label="Кнопка перезапуска")
    finish = blocks.CharBlock(label="Кнопка последнего вопроса")
    next = blocks.CharBlock(label="Кнопка следующего вопроса")


def about_quiz_payload(quiz):
    return {
        **{key: quiz[key] for key in ("perfect", "result_title", "result_text", "book", "reset", "finish", "next")},
        "praise": list(quiz["praise"]),
        "questions": [
            [
                question["prompt"], [option["label"] for option in question["options"]],
                next(index for index, option in enumerate(question["options"]) if option["correct"]),
                question["explanation"],
            ]
            for question in quiz["questions"]
            if any(option["correct"] for option in question["options"])
        ],
    }


def initialize_about_quiz(page_model, revision_model, content_type_model, using):
    initialize_page_stream(
        page_model.objects.using(using).filter(slug="o-nas"),
        "about_quiz", "quiz", QUIZ_DEFAULT, revision_model, content_type_model,
    )
