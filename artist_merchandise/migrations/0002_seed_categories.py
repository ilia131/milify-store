from django.db import migrations


CATEGORIES = {
    "CLOTHING": "لباس", "BAGS": "کیف و کوله", "SHOES": "کفش",
    "JEWELRY": "زیورآلات", "WATCHES": "ساعت", "EYEWEAR": "عینک",
    "ARTWORK": "آثار هنری", "POSTERS": "پوستر", "DVD_CD": "DVD و CD",
    "COLLECTIBLES": "کلکسیونی", "OTHER": "سایر محصولات",
}


def seed(apps, editor):
    category = apps.get_model("artist_merchandise", "Category")
    for code, name in CATEGORIES.items():
        category.objects.using(editor.connection.alias).get_or_create(code=code, defaults={"name": name})


class Migration(migrations.Migration):
    dependencies = [("artist_merchandise", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
