def test_format_hq(eme_module):
    entries = [
        {"hq": True},
        {"hq": False}
    ]

    eme_module.format_hq(entries)

    assert entries == [
        {"hq": "HQ"},
        {"hq": "NQ"}
    ]
    
def test_format_hq_empty(eme_module):
    entries = []

    eme_module.format_hq(entries)

    assert entries == []