import re
from datetime import date


def suggest_prescription_fields(text):
    fields = {'medication': '', 'dosage': '', 'document_date': None}
    for field, label, limit in (
        ('medication', 'medicamento', 255),
        ('dosage', r'dosagem|posologia', 500),
    ):
        match = re.search(rf'^\s*(?:{label})[ \t]*:[ \t]*([^\r\n]+)', text, re.I | re.M)
        if match:
            fields[field] = match[1].strip()[:limit]

    match = re.search(r'\b(\d{1,2})/(\d{1,2})/(\d{4})\b', text)
    if match:
        day, month, year = map(int, match.groups())
        try:
            fields['document_date'] = date(year, month, day).isoformat()
        except ValueError:
            pass
    return fields
