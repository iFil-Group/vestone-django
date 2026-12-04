from django.db import migrations
from django.db.models.functions import Lower


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0024_surface_color_entry_url"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="salespoint",
            options={
                "ordering": [Lower("sort_name"), Lower("name")],
                "verbose_name": "Punkt sprzedaży",
                "verbose_name_plural": "Punkty sprzedaży",
            },
        ),
    ]
