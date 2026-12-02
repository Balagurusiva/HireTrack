from django.db import migrations


def number_existing_cards(apps, schema_editor):
    # Use the "historical" model: Application as it looked at this migration,
    # not the current models.py (which may change in the future).
    Application = apps.get_model("applications", "Application")

    next_position = {}  # (user_id, status) -> next free position

    # Oldest first, so the oldest card ends up at the top of its column.
    cards = Application.objects.order_by("user_id", "status", "created_at")

    for card in cards:
        key = (card.user_id, card.status)
        card.position = next_position.get(key, 0)
        next_position[key] = card.position + 1
        card.save(update_fields=["position"])


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0002_application_position_and_more"),
    ]

    operations = [
        migrations.RunPython(number_existing_cards, migrations.RunPython.noop),
    ]
