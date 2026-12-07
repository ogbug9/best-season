import json

from django.db import migrations


def update_capacity(apps, schema_editor):
    using = schema_editor.connection.alias
    service = apps.get_model("services", "Service")
    service.objects.using(using).filter(
        slug="bolshaya-besedka", includes__in=["", "русская печь, до 50 гостей"],
    ).update(includes="русская печь, до 80–100 человек")

    supplement = apps.get_model("core", "PageSupplement")
    for row in supplement.objects.using(using).filter(scope_key="services"):
        changes = {}
        for name in ("top_sections", "stories", "after_sections"):
            field = supplement._meta.get_field(name)
            raw = json.dumps(field.get_prep_value(getattr(row, name)), ensure_ascii=False)
            updated = raw.replace("вмещает до 50 гостей", "вмещает до 80–100 человек")
            if updated != raw:
                changes[name] = field.to_python(updated)
        if changes:
            supplement.objects.using(using).filter(pk=row.pk).update(**changes)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0069_about_card_links"),
        ("services", "0012_service_detail_page"),
    ]

    operations = [migrations.RunPython(update_capacity, migrations.RunPython.noop)]
