from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('emergency', '0004_sosnotification_error_message_and_more')]
    operations = [migrations.RemoveField(model_name='emergencyprofile', name='allergies_list')]
