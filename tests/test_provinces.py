from judo_replay_italia.provinces import province_from_club_code
from judo_replay_italia.tournament import athlete


def test_province_from_club_code():
    assert province_from_club_code("03CO2853-CIRCOLO GDF") == "Como"
    assert province_from_club_code("16BA3642 T.IACOVAZZI") == "Bari"  # space instead of dash
    assert province_from_club_code("12rm2863-ARASHI") == "Roma"  # lower case
    assert province_from_club_code("JUDO CLUB") == ""
    assert province_from_club_code("03XX2853-UNKNOWN") == ""
    assert province_from_club_code("") == ""


def test_athlete_carries_province_and_region():
    a = athlete({
        "givenName": "MATILDE", "familyName": "Rocca",
        "club": {"name": "03CO2853-CIRCOLO GDF", "intName": "CIRCOLO GDF CO"},
        "region": {"name": "LOM", "nameOfficial": "Lombardia"},
    })
    assert (a.name, a.club, a.province, a.region) == ("Matilde ROCCA", "CIRCOLO GDF CO", "Como", "Lombardia")


def test_every_province_has_a_region():
    from judo_replay_italia.provinces import PROVINCES, REGIONS, region_of_province
    assert set(REGIONS) == set(PROVINCES.values())
    assert region_of_province("Como") == "Lombardia" and region_of_province("Roma") == "Lazio"
    assert region_of_province("") == ""
