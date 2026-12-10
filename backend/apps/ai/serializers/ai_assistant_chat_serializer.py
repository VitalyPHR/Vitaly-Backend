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


class ChatResponseSerializer(serializers.Serializer):
    chat_id = serializers.UUIDField(allow_null=True)
    request_id = serializers.UUIDField()
    answer = serializers.CharField()
    provider = serializers.CharField()
    model = serializers.CharField()
    simulated = serializers.BooleanField()
    cached = serializers.BooleanField()


class ChatHistoryMessageSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=['user', 'assistant'])
    content = serializers.CharField()
    at = serializers.DateTimeField()
    request_id = serializers.UUIDField()


class ChatHistoryResponseSerializer(serializers.Serializer):
    chat_id = serializers.UUIDField()
    messages = ChatHistoryMessageSerializer(many=True)
