def build(profile):
    return list(profile.allergies.order_by('id').values('allergen_name', 'severity', 'reaction_notes')[:30])
