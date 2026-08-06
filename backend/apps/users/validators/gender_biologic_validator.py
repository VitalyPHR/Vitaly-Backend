from django.core.exceptions import ValidationError
from apps.users.models import GenderBiologic

def validate_gender_biologic(value):
        generos_permitidos = [GenderBiologic.MASCULINO, GenderBiologic.FEMININO]
        # Força o valor a ficar em maiúsculo para evitar erros de digitação (m vs M)
        valor_formatado = value.upper()
        
        if valor_formatado not in generos_permitidos:
            raise ValidationError("O gênero deve ser estritamente 'M' ou 'F'.")
        
        return valor_formatado