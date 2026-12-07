from django.db import migrations


def set_hourly_price(apps, schema_editor):
    using = schema_editor.connection.alias
    service = apps.get_model("services", "Service")
    service.objects.using(using).filter(
        slug="malaya-besedka", price__isnull=True,
    ).update(price=1500, price_unit="hour")

    supplement = apps.get_model("core", "PageSupplement")
    rows = supplement.objects.using(using)
    field = supplement._meta.get_field("top_sections")
    old = "Страница дополняется: скоро здесь появятся фото, цена и вместимость. А пока — спросите нас, ответим быстро."
    for row in rows.filter(scope_key="malaya-besedka"):
        sections = field.get_prep_value(row.top_sections)
        for section in sections:
            if section["type"] == "hook" and section["value"].get("text") == old:
                section["value"]["text"] = "Свободное время и вместимость уточняйте в Telegram."
                rows.filter(pk=row.pk).update(top_sections=field.to_python(sections))
                break


class Migration(migrations.Migration):
    dependencies = [("services", "0013_gazebo_capacity")]
    operations = [migrations.RunPython(set_hourly_price, migrations.RunPython.noop)]
