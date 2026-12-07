from django.core.exceptions import ValidationError
from wagtail import blocks


class EventCalendarMonthBlock(blocks.StructBlock):
    number = blocks.IntegerBlock(min_value=1, max_value=12, label="Номер месяца")
    title = blocks.CharBlock(label="Подпись месяца")
    highlights = blocks.ListBlock(blocks.CharBlock(), required=False, label="Поводы и события")
    activities = blocks.ListBlock(blocks.CharBlock(), required=False, label="Что работает")
    holiday = blocks.CharBlock(required=False, label="Название праздника")


class EventQuestionBlock(blocks.StructBlock):
    question = blocks.CharBlock(label="Вопрос")
    answer = blocks.TextBlock(label="Ответ")


class EventsEditorialBlock(blocks.StructBlock):
    calendar_title = blocks.CharBlock(label="Заголовок календаря")
    calendar_lead = blocks.TextBlock(label="Вступление к календарю")
    calendar_note = blocks.TextBlock(label="Примечание календаря")
    calendar = blocks.ListBlock(EventCalendarMonthBlock(), required=False, label="Месяцы")
    archive_title = blocks.CharBlock(label="Заголовок галереи событий")
    archive_lead = blocks.TextBlock(label="Вступление к галерее событий")
    faq_title = blocks.CharBlock(label="Заголовок вопросов")
    faq = blocks.ListBlock(EventQuestionBlock(), required=False, label="Вопросы")

    def clean(self, value):
        cleaned = super().clean(value)
        numbers = [month["number"] for month in cleaned["calendar"]]
        if len(numbers) != len(set(numbers)):
            raise blocks.StructBlockValidationError(block_errors={
                "calendar": ValidationError("Каждый месяц может встречаться только один раз."),
            })
        return cleaned
