import json
from pathlib import Path

from django.db import migrations


def populate_form_copy(apps, schema_editor):
    text_model = apps.get_model("core", "InterfaceText")
    source = Path(__file__).resolve().parents[1] / "data" / "form_copy.json"
    for key, item in json.loads(source.read_text(encoding="utf-8")).items():
        text_model.objects.using(schema_editor.connection.alias).get_or_create(
            key=key, defaults=item,
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0051_header_menu_item")]
    operations = [migrations.RunPython(populate_form_copy, migrations.RunPython.noop)]
