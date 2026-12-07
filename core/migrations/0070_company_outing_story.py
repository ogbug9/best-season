from django.db import migrations


OLD_PARAGRAPH = (
    "Музыка — пожалуйста. Просим только после 23:00 у домиков быть потише, "
    "а громкую часть вечера перенести в беседку: она стоит в стороне и никому не мешает."
)
NEW_PARAGRAPH = (
    "Беседка «Корабль» стоит у озера, в стороне от домиков, "
    "поэтому там можно праздновать так, как хочется вам, не мешая остальным."
)


def update_story(apps, schema_editor):
    supplement = apps.get_model("core", "PageSupplement")
    rows = supplement.objects.using(schema_editor.connection.alias)
    field = supplement._meta.get_field("stories")
    for row in rows.filter(scope_key="vyezdy-kompaniy"):
        stories = field.get_prep_value(row.stories)
        for story in stories:
            for paragraph in story["value"]["paras"]:
                text = paragraph["value"]
                paragraph["value"] = (
                    NEW_PARAGRAPH if text == OLD_PARAGRAPH else
                    text.replace("в беседке помещается до 50:", "в беседке помещается до 80–100 человек:")
                )
            for fact in story["value"]["facts"]:
                value = fact["value"]
                if value == {"title": "50", "text": "гостей в беседке днём"}:
                    value.update(title="до 80–100 человек", text="в беседке днём")
                elif value == {"title": "23:00", "text": "после — тише у домиков"}:
                    value.update(title="Малая беседка с мангалом", text="")
        rows.filter(pk=row.pk).update(stories=field.to_python(stories))


class Migration(migrations.Migration):
    dependencies = [("core", "0069_about_card_links")]
    operations = [migrations.RunPython(update_story, migrations.RunPython.noop)]
