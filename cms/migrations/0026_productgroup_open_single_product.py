from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0025_salespoint_ci_ordering"),
    ]

    operations = [
        migrations.AddField(
            model_name="productgroup",
            name="open_single_product",
            field=models.BooleanField(
                default=True,
                help_text=(
                    "Zaznacz, jeśli kategoria ma działać jak Piasek fugowy: po kliknięciu "
                    "zdjęcia kategorii otwiera się karta produktu (gdy w kategorii jest "
                    "dokładnie jeden aktywny produkt)."
                ),
                verbose_name="Otwieraj od razu kartę produktu",
            ),
        ),
    ]
