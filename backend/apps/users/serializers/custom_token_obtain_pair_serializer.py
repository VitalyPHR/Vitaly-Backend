from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import AccessToken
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

        # 3. Injeta o fingerprint no access token (já gerado pelo pai)
        access_token = AccessToken(data['access'])
        access_token['fingerprint_hash'] = fingerprint_hash
        data['access'] = str(access_token)

        # (Opcional) Podes também injetar no refresh token, mas não é necessário para a autenticação.
        # Se quiseres que o refresh também contenha o fingerprint, descomenta as linhas abaixo:
        # refresh_token = RefreshToken(data['refresh'])
        # refresh_token['fingerprint_hash'] = fingerprint_hash
        # data['refresh'] = str(refresh_token)

        return data

    @classmethod
    def get_token(cls, user, fingerprint_hash=None):
        token = super().get_token(user)
        if fingerprint_hash:
            token['fingerprint_hash'] = fingerprint_hash
        return token