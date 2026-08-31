from datetime import date
from rest_framework import serializers

def validar_date_of_birth(value):
    if value:
        today = date.today()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
        
        if age < 16:
            # Passando apenas a string da mensagem
            raise serializers.ValidationError('Usuário deve ter pelo menos 16 anos para se registrar.')
            
    return value