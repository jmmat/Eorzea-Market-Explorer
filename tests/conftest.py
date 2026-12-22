import pytest
from unittest.mock import patch


@pytest.fixture(scope="session")
def eme_module():
    with patch("requests.get") as mock_get:
        mock_get.return_value.json.return_value = [5121]

        import eme

    return eme

@pytest.fixture
def client(eme_module):
    eme_module.app.config["TESTING"] = True

    return eme_module.app.test_client()