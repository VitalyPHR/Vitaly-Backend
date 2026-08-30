from rest_framework import serializers

def validar_cpf(valor):
    # Mantém apenas os caracteres numéricos percorrendo a string
    cpf = "".join(char for char in str(valor) if char.isdigit())

    # Verifica se possui exatamente 11 dígitos
    if len(cpf) != 11:
        raise serializers.ValidationError("O CPF deve conter exatamente 11 dígitos numéricos.")

    # Rejeita CPFs com todos os dígitos iguais (ex: 111.111.111-11)
    if cpf == cpf[0] * 11:
        raise serializers.ValidationError("CPF inválido.")

    # Validação do primeiro dígito verificador
    soma_1 = 0
    for i in range(9):
        soma_1 += int(cpf[i]) * (10 - i)
    resto_1 = soma_1 % 11
    digito_1 = 0 if resto_1 < 2 else 11 - resto_1

    if int(cpf[9]) != digito_1:
        raise serializers.ValidationError("CPF inválido.")

    # Validação do segundo dígito verificador
    soma_2 = 0
    for i in range(10):
        soma_2 += int(cpf[i]) * (11 - i)
    resto_2 = soma_2 % 11
    digito_2 = 0 if resto_2 < 2 else 11 - resto_2

    if int(cpf[10]) != digito_2:
        raise serializers.ValidationError("CPF inválido.")