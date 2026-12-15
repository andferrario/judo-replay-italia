from judo_replay_italia.athletes import AthleteRecord
from judo_replay_italia.clubs import UNKNOWN, regions


def rec(name, club, province, region, medal=None):
    return AthleteRecord(name, club, "-57 kg", medal, province, region)


def test_regions_group_and_count():
    out = regions([
        rec("A", "GDF CO", "Como", "Lombardia", "gold"),
        rec("B", "GDF CO", "Como", "Lombardia"),
        rec("C", "LARIO", "Como", "Lombardia", "bronze"),
        rec("D", "MILANO JC", "Milano", "Lombardia"),
        rec("E", "ROMA JC", "Roma", "Lazio", "silver"),
        rec("F", "NOWHERE", "", ""),
    ])
    assert [r.name for r in out] == ["Lazio", "Lombardia", UNKNOWN]
    lom = out[1]
    assert (lom.athletes, lom.medals.gold, lom.medals.bronze) == (4, 1, 1)
    assert [p.name for p in lom.provinces] == ["Como", "Milano"]
    como = lom.provinces[0]
    assert [(c.name, c.athletes) for c in como.clubs] == [("GDF CO", 2), ("LARIO", 1)]  # gold before bronze


def test_club_goes_where_most_of_its_athletes_are():
    out = regions([
        rec("A", "GDF CO", "Como", "Lombardia"),
        rec("B", "GDF CO", "Como", "Lombardia"),
        rec("C", "GDF CO", "Lecco", "Lombardia"),
    ])
    (lom,) = out
    assert [(p.name, [c.name for c in p.clubs]) for p in lom.provinces] == [("Como", ["GDF CO"])]
    assert lom.provinces[0].athletes == 3
