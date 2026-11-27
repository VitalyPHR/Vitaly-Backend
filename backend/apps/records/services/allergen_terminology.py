"""Resolve only catalogue terms. Profile data is never sent to NLM."""
import re

import requests


class TerminologyUnavailable(Exception):
    pass


def _get(url, **params):
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except (requests.RequestException, ValueError):
        # Request exception text can contain the UTS API key in its URL.
        raise TerminologyUnavailable("Falha ao consultar a terminologia da NLM.") from None


def ingredient_classes(term, api_key):
    """Return (UMLS CUI, RxCUI, direct ATC groups), or None for ambiguous terms."""
    cui = rx = None
    if api_key:
        try:
            data = _get('https://uts-ws.nlm.nih.gov/rest/search/current',
                        string=term, searchType='exact', sabs='RXNORM', apiKey=api_key)
        except TerminologyUnavailable:
            data = None  # RxNorm's public exact-match API remains available.
        if data is not None:
            cuis = {row['ui'] for row in data['result']['results']
                    if re.fullmatch(r'C\d+', row['ui'])}
            if len(cuis) > 1:
                return None
            cui = next(iter(cuis), None)
            if cui:
                try:
                    data = _get('https://uts-ws.nlm.nih.gov/rest/search/current',
                                string=cui, sabs='RXNORM', returnIdType='code', apiKey=api_key)
                except TerminologyUnavailable:
                    cui = None  # Keep using RxNorm if the UTS crosswalk is unavailable.
                else:
                    codes = {r['ui'] for r in data['result']['results']
                             if r.get('rootSource') == 'RXNORM' and re.fullmatch(r'\d+', r['ui'])}
                    if len(codes) != 1:
                        return None
                    rx = codes.pop()

    root = 'https://rxnav.nlm.nih.gov/REST'
    if rx is None:
        ids = _get(root + '/rxcui.json', name=term, search=0).get('idGroup', {}).get('rxnormId', [])
        if len(ids) != 1 or not re.fullmatch(r'\d+', ids[0]):
            return None
        rx = ids[0]
    props = _get(f'{root}/rxcui/{rx}/properties.json').get('properties') or {}
    if props.get('tty') not in ('IN', 'PIN'):
        return None
    data = _get(root + '/rxclass/class/byRxcui.json', rxcui=rx, relaSource='ATC')
    groups = {}
    for row in (data.get('rxclassDrugInfoList') or {}).get('rxclassDrugInfo', []):
        item = row['rxclassMinConceptItem']
        if (row.get('relaSource') == 'ATC' and row['minConcept']['rxcui'] == rx
                and item.get('classType') == 'ATC1-4'
                and re.fullmatch(r'[A-Z]\d{2}[A-Z]{2}', item['classId'])):
            groups[item['classId']] = item['className']
    return cui, rx, groups
