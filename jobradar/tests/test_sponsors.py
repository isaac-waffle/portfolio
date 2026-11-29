"""Tests for parsing and matching the IND recognised-sponsor register."""
from jobradar import sponsors

SAMPLE = """
<table><thead><tr><th scope="col">Organisation</th><th scope="col">KVK (Chamber of Commerce) number</th></tr></thead>
<tbody>
<tr><th scope="row">Adyen N.V.</th><td>34259528</td></tr>
<tr><td>Stripe Netherlands B.V.</td><td>1</td></tr>
<tr><td>Fish &amp; Chips B.V.</td><td>2</td></tr>
</tbody></table>
"""


def test_parse_register_skips_header_and_unescapes():
    names = sponsors.parse_register(SAMPLE)
    assert names == ["Adyen N.V.", "Stripe Netherlands B.V.", "Fish & Chips B.V."]


def test_match_exact_name_case_insensitive():
    names = sponsors.parse_register(SAMPLE)
    assert sponsors.match(["stripe netherlands b.v."], names) == "Stripe Netherlands B.V."


def test_match_returns_first_configured_hit():
    names = sponsors.parse_register(SAMPLE)
    assert sponsors.match(["Nope B.V.", "Adyen N.V."], names) == "Adyen N.V."


def test_no_match():
    names = sponsors.parse_register(SAMPLE)
    assert sponsors.match(["Channable B.V."], names) is None
    assert sponsors.match([], names) is None


def test_status_values():
    assert sponsors.status("Adyen N.V.", register_loaded=True) == {"status": "yes", "name": "Adyen N.V."}
    assert sponsors.status(None, register_loaded=True) == {"status": "no", "name": None}
    assert sponsors.status(None, register_loaded=False) == {"status": "unknown", "name": None}
