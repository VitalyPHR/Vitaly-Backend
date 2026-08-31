from allauth.account.adapter import DefaultAccountAdapter

class NoSessionAccountAdapter(DefaultAccountAdapter):
    """
    Impede que o allauth use a sessão para armazenar/recuperar email verificado.
    Isso evita que a sessão seja modificada durante o registro, 
    impedindo a criação do cookie sessionid nas respostas da API.
    """
    def unstash_verified_email(self, request):
        # Retorna None para não buscar da sessão
        return None

    def stash_verified_email(self, request, email):
        # Não armazena na sessão
        pass