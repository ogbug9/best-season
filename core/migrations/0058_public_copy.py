import json
from pathlib import Path

from django.db import migrations


def populate_public_copy(apps, schema_editor):
    texts = apps.get_model("core", "InterfaceText").objects.using(schema_editor.connection.alias)
    source = Path(__file__).resolve().parents[1] / "data" / "public_copy.json"
    defaults = json.loads(source.read_text(encoding="utf-8"))
    texts.bulk_create(
        [texts.model(key=key, **item) for key, item in defaults.items()],
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):
    dependencies = [("core", "0057_events_editorial")]
    operations = [migrations.RunPython(populate_public_copy, migrations.RunPython.noop)]
