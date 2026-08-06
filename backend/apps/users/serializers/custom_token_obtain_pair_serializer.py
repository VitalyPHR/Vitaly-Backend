from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = self.user
        # O fingerprint_hash deve ser passado via contexto (definido na view)
        fingerprint_hash = self.context.get('fingerprint_hash')
        if fingerprint_hash:
            access_token = self.get_token(self.user, fingerprint_hash)
            refresh_token = self.get_token(self.user)
            data['access'] = str(access_token)
            data['refresh'] = str(refresh_token)
        else:
            # Se não houver fingerprint, pode gerar um erro ou ignorar
            # Para segurança, exigimos que sempre haja
            raise serializers.ValidationError('Fingerprint não fornecido')
        return data

    @classmethod
    def get_token(cls, user, fingerprint_hash=None):
        token = super().get_token(user)
        if fingerprint_hash:
            token['fingerprint_hash'] = fingerprint_hash
        return token