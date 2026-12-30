from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("forms", "0007_submission_event")]
    operations = [
        migrations.AddField(
            model_name="formsubmission",
            name="request_key",
            field=models.CharField(editable=False, max_length=64, null=True, unique=True),
        ),
    ]
