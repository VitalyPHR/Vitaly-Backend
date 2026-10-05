from rest_framework import serializers


class ChatInputSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000, trim_whitespace=True)
    chat_id = serializers.UUIDField(required=False)


class ConsentInputSerializer(serializers.Serializer):
    granted = serializers.BooleanField()
    terms_version = serializers.CharField(max_length=50)
