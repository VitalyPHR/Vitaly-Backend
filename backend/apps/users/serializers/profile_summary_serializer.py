from rest_framework import serializers
from apps.users.models import Profile

class ProfileSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ['id', 'full_name', 'profile_type', 'gender_biologic', 
                  'date_of_birth', 'view_mode_preference']