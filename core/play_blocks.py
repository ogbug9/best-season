from django.core.exceptions import ValidationError
from wagtail import blocks

from core.detail_blocks import DetailPairListBlock


class BingoBlock(blocks.StructBlock):
    size = blocks.IntegerBlock(min_value=2, max_value=5, label="Сторона поля")
    cells = blocks.ListBlock(blocks.CharBlock(), label="Клетки")
    done = blocks.CharBlock(label="Сообщение о завершении")

    def clean(self, value):
        cleaned = super().clean(value)
        if len(cleaned["cells"]) != cleaned["size"] ** 2:
            raise blocks.StructBlockValidationError(block_errors={
                "cells": ValidationError("Количество клеток должно совпадать с площадью поля."),
            })
        return cleaned


class DiceBlock(blocks.StructBlock):
    button = blocks.CharBlock(required=False, label="Кнопка")
    options = DetailPairListBlock(min_num=1, max_num=6, label="Варианты")


class DeckBlock(blocks.StructBlock):
    button = blocks.CharBlock(required=False, label="Кнопка")
    cards = blocks.ListBlock(blocks.TextBlock(), min_num=1, label="Карточки")


class TriviaQuestionBlock(blocks.StructBlock):
    prompt = blocks.CharBlock(label="Вопрос")
    options = blocks.ListBlock(blocks.CharBlock(), min_num=2, label="Варианты")
    answer = blocks.IntegerBlock(min_value=1, label="Номер правильного варианта")

    def clean(self, value):
        cleaned = super().clean(value)
        if cleaned["answer"] > len(cleaned["options"]):
            raise blocks.StructBlockValidationError(block_errors={
                "answer": ValidationError("Укажите номер существующего варианта."),
            })
        return cleaned


class QuizQuestionBlock(blocks.StructBlock):
    prompt = blocks.CharBlock(label="Вопрос")
    first = blocks.CharBlock(label="Первый вариант")
    second = blocks.CharBlock(label="Второй вариант")


class GameOutcomeBlock(blocks.StructBlock):
    title = blocks.CharBlock(label="Результат")
    text = blocks.TextBlock(label="Пояснение")
    destination = blocks.PageChooserBlock(required=False, label="Страница")


class MixerGroupBlock(blocks.StructBlock):
    label = blocks.CharBlock(label="Группа")
    options = DetailPairListBlock(min_num=1, label="Варианты")


GAME_BLOCKS = [
    ("bingo", BingoBlock(label="Бинго")),
    ("dice", DiceBlock(label="Кубик")),
    ("cards", DeckBlock(label="Колода")),
    ("memory", blocks.ListBlock(blocks.CharBlock(), label="Объекты игры на память")),
    ("trivia", blocks.ListBlock(TriviaQuestionBlock(), label="Викторина")),
    ("quiz", blocks.StructBlock([
        ("questions", blocks.ListBlock(QuizQuestionBlock(), min_num=1, label="Вопросы")),
        ("results", blocks.ListBlock(GameOutcomeBlock(), min_num=2, max_num=2, label="Результаты")),
    ], label="Тест")),
    ("mixer", blocks.StructBlock([
        ("groups", blocks.ListBlock(MixerGroupBlock(), min_num=1, label="Группы")),
        ("button", blocks.CharBlock(required=False, label="Кнопка")),
    ], label="Конструктор")),
    ("score", blocks.ListBlock(blocks.CharBlock(), min_num=2, label="Команды табло")),
    ("breath", blocks.IntegerBlock(min_value=1, max_value=60, label="Длительность паузы в минутах")),
]
