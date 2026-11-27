from django.db import migrations


def preserve_legacy_allergies(apps, schema_editor):
    EmergencyProfile = apps.get_model('emergency', 'EmergencyProfile')
    Allergy = apps.get_model('records', 'Allergy')
    alias = schema_editor.connection.alias
    max_length = Allergy._meta.get_field('allergen_name').max_length
    reports = Allergy._base_manager.using(alias)
    legacy = (
        EmergencyProfile._base_manager.using(alias)
        .exclude(allergies_list__isnull=True)
        .exclude(allergies_list='')
        .values_list('profile_id', 'allergies_list', 'deleted_at')
    )
    for profile_id, text, deleted_at in legacy.iterator():
        if not text.strip():
            continue
        report = {
            'profile_id': profile_id,
            'allergen_name': text[:max_length],
            'reaction_notes': text if len(text) > max_length else None,
            'deleted_at': deleted_at,
        }
        if not reports.filter(**report).exists():
            reports.create(**report)


class Migration(migrations.Migration):
    dependencies = [
        ('emergency', '0004_sosnotification_error_message_and_more'),
        ('records', '0004_alter_caregiverlink_unique_together_and_more'),
    ]
    operations = [
        migrations.RunPython(preserve_legacy_allergies, migrations.RunPython.noop),
        migrations.RemoveField(model_name='emergencyprofile', name='allergies_list'),
    ]
