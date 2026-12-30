from django.db import migrations


def align_capacity(apps, schema_editor):
    services = apps.get_model("services", "Service").objects.using(schema_editor.connection.alias)
    services.filter(
        slug="bolshaya-besedka", includes__in=[
            "русская печь, до 80–100 человек", "русская печь, до 50 гостей",
        ],
    ).update(includes="русская печь, до 80 человек")


class Migration(migrations.Migration):
    dependencies = [("services", "0014_small_gazebo_price")]
    operations = [migrations.RunPython(align_capacity, migrations.RunPython.noop)]
