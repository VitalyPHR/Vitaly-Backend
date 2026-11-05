from rest_framework import serializers


class ChatInputSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    chat_id = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if 'mode' in self.initial_data or 'web_acknowledged' in self.initial_data:
            raise serializers.ValidationError({'mode': 'Pesquisa externa não está disponível.'})
        return attrs


class ConsentInputSerializer(serializers.Serializer):
    granted = serializers.BooleanField()
    terms_version = serializers.CharField(max_length=50)
