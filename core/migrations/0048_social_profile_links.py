from django.db import migrations


def update_profiles(apps, schema_editor):
    settings = apps.get_model("core", "SiteSettings")
    settings.objects.using(schema_editor.connection.alias).update(
        instagram_url="https://www.instagram.com/bestseasonnov?igsh=NjNjenpvNXEzdzZr&utm_source=qr",
        vk_url="https://vk.ru/glamping_bestseason",
        tiktok_url="https://www.tiktok.com/@bestseason_nov?_r=1&_t=ZN-99X94ZUYOeM",
        telegram_url="https://t.me/best_season_bs",
    )


class Migration(migrations.Migration):
    dependencies = [("core", "0047_gallery_locations")]

    operations = [migrations.RunPython(update_profiles, migrations.RunPython.noop)]
