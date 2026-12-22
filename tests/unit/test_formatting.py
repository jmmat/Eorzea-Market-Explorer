from datetime import datetime, timezone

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
    
def test_format_time(eme_module):
    entries = [
        {
            "timestamp": datetime(
                2026, 1, 15, 18, 30, tzinfo=timezone.utc
            ).timestamp()
        },
        {
            "timestamp": datetime(
                2026, 7, 15, 18, 30, tzinfo=timezone.utc
            ).timestamp()
        }
    ]

    eme_module.format_time(entries)

    assert entries == [
        {"timestamp": "01/15/2026  01:30 PM"},
        {"timestamp": "07/15/2026  02:30 PM"}
    ]

def test_format_time_empty(eme_module):
    entries = []
    
    eme_module.format_time(entries)
    
    assert entries == []