def build(profile):
    rows = profile.treatments.filter(status='ATIVO').select_related('medication').order_by('id')[:31]
    return [{'name': row.medication.commercial_name if row.medication else row.custom_medication_name,
             'active_principle': row.medication.active_principle if row.medication else None,
             'dosage_instruction': row.dosage_instruction} for row in rows]
