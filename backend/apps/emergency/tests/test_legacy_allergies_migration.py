from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class LegacyAllergiesMigrationTest(TransactionTestCase):
    def test_preserves_unstructured_text_when_upgrading_emergency_profiles(self):
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        other_apps = [node for node in latest if node[0] != 'emergency']
        before = [*other_apps, ('emergency', '0005_expopushtoken')]
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(latest))
        executor.migrate([*other_apps, ('emergency', '0004_sosnotification_error_message_and_more')])
        executor = MigrationExecutor(connection)
        executor.migrate(before)
        apps = executor.loader.project_state(before).apps
        User = apps.get_model('users', 'User')
        Profile = apps.get_model('users', 'Profile')
        EmergencyProfile = apps.get_model('emergency', 'EmergencyProfile')
        user = User.objects.create(email='legacy-allergy@example.invalid')
        profile = Profile.objects.create(
            owner_user_id=user.pk,
            profile_type='TITULAR',
            full_name='Legacy allergy',
            gender_biologic='M',
            date_of_birth='1990-01-01',
        )
        notes = 'Dipirona; Penicilina\n' + 'Relato antigo. ' * 20
        EmergencyProfile.objects.create(
            profile_id=profile.pk, public_token='legacy-allergy-migration', allergies_list=notes,
        )

        executor = MigrationExecutor(connection)
        executor.migrate(latest)
        Allergy = executor.loader.project_state(latest).apps.get_model('records', 'Allergy')
        report = Allergy.objects.get(profile_id=profile.pk)

        self.assertEqual(report.allergen_name, notes[:255])
        self.assertEqual(report.reaction_notes, notes)
        self.assertIsNone(report.allergen_id)
