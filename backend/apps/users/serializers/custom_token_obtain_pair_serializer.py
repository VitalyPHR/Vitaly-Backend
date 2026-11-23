from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework import serializers

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        # 1. Valida credenciais e gera tokens originais (access + refresh)
        data = super().validate(attrs)
        data['user'] = self.user

        # 2. Obtém o fingerprint do contexto
        fingerprint_hash = self.context.get('fingerprint_hash')
        if not fingerprint_hash:
            raise serializers.ValidationError('Fingerprint não fornecido')

        # Vincula ambos os tokens à mesma sessão/fingerprint.
        refresh_token = RefreshToken(data['refresh'])
        refresh_token['fingerprint_hash'] = fingerprint_hash
        data['refresh'] = str(refresh_token)
        data['access'] = str(refresh_token.access_token)

        return data

    @classmethod
    def get_token(cls, user, fingerprint_hash=None):
        token = super().get_token(user)
        if fingerprint_hash:
            token['fingerprint_hash'] = fingerprint_hash
        return token