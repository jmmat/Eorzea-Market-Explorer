from unittest.mock import patch
from requests.exceptions import Timeout
from runpy import run_path


def test_initialization_timeout(eme_module):
    with patch.object(eme_module.requests, "get",
                      side_effect=Timeout()):

        state = run_path(
            eme_module.__file__,
            run_name="eme_startup_test"
        )

    assert state["marketable_item_ids"] == []
    assert state["random_item_available"] is False
    
# entirely unnecessary, but just to have the satisfaction of 100% test coverage,
# test app.run() to see if it runs!
def test_application_entry_point(eme_module):
    with (
        patch.object(eme_module.requests, "get") as mock_api,
        patch.object(eme_module.Flask, "run", autospec=True) as mock_run
    ):
        mock_api.return_value.json.return_value = [5121]

        state = run_path(
            eme_module.__file__,
            run_name="__main__"
        )

        mock_run.assert_called_once_with(state["app"])