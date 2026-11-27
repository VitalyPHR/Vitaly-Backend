import json
from .context_sections import allergies, medications

# Novas seções são adicionadas ao registro; a view não conhece detalhes clínicos.
SECTIONS = {'allergies': allergies.build, 'medications': medications.build}


def build_context(profile):
    # Não enviar nome, CPF, e-mail ou datas identificadoras.
    context = {name: builder(profile) for name, builder in SECTIONS.items()}
    # Um registro adicional permite detectar omissões sem contar todos os dados.
    for name in SECTIONS:
        if len(context[name]) > 30:
            context[name] = context[name][:30]
            context['truncated'] = True
    # Limitar o contexto completo e informar quando houve omissão de dados.
    while len(json.dumps(context)) > 15000:
        populated = [name for name in SECTIONS if context[name]]
        if not populated:
            break
        name = max(populated, key=lambda name: len(json.dumps(context[name])))
        context[name].pop()
        context['truncated'] = True
    return context
