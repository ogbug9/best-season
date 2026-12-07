from django.db import migrations


NOTE_KEY = "copy-ploshchadka-63989116ac6e"
OLD_SEASON = "Батут работает с мая по сентябрь."
NEW_SEASON = "Батут работает с марта по октябрь."


def extend_months(field, value):
    details = field.get_prep_value(field.to_python(value))
    for block in details:
        if block["type"] == "details":
            months = {int(month) for month in block["value"].get("months", [])}
            block["value"]["months"] = [str(month) for month in sorted(months | {3, 4, 10})]
    return field.to_python(details)


def update_playground_season(apps, schema_editor):
    db = schema_editor.connection.alias
    pages = apps.get_model("core", "ContentPage").objects.using(db)
    revisions = apps.get_model("wagtailcore", "Revision").objects.using(db)
    texts = apps.get_model("core", "InterfaceText").objects.using(db)
    field = pages.model._meta.get_field("detail_editorial")

    for page in pages.filter(slug="ploshchadka").iterator():
        page.detail_editorial = extend_months(field, page.detail_editorial)
        pages.filter(pk=page.pk).update(detail_editorial=page.detail_editorial)
        if page.latest_revision_id and page.has_unpublished_changes:
            revision = revisions.get(pk=page.latest_revision_id)
            editorial = revision.content.get("detail_editorial")
            if editorial:
                page.detail_editorial = extend_months(field, editorial)
                revision.content["detail_editorial"] = field.value_to_string(page)
                revisions.filter(pk=revision.pk).update(content=revision.content)

    for note in texts.filter(key=NOTE_KEY, text__startswith=OLD_SEASON):
        texts.filter(pk=note.pk).update(text=note.text.replace(OLD_SEASON, NEW_SEASON, 1))


class Migration(migrations.Migration):
    dependencies = [("core", "0070_company_outing_story")]
    operations = [migrations.RunPython(update_playground_season, migrations.RunPython.noop)]
