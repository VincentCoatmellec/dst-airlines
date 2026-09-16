from unittest.mock import patch, Mock

from src.extract.public_holidays import extract_public_holidays


def fake_response(json_data: dict) -> Mock:
    """ Creates a fake response object for mocking requests.get calls.

    Args:
        json_data (dict): The JSON data to be returned by the response's json() method.

    Returns:
        Mock: A fake response object.
    """
    response = Mock()
    response.json.return_value = json_data
    response.raise_for_status.return_value = None
    return response


@patch("src.extract.public_holidays.requests.get")
def test_extract_public_holidays_builds_expected_columns(mock_get):
    mock_get.return_value = fake_response({
        "2024-01-01": "Jour de l'an",
        "2024-05-01": "Fête du Travail",
    })

    df = extract_public_holidays("https://example.test/holidays")

    assert list(df.columns) == ["date", "nom", "is_holiday"]
    assert len(df) == 2
    assert set(df["is_holiday"]) == {1}
    assert df.loc[df["nom"] == "Jour de l'an",
                  "date"].iloc[0].isoformat() == "2024-01-01T00:00:00"


@patch("src.extract.public_holidays.requests.get")
def test_extract_public_holidays_calls_the_given_url(mock_get):
    mock_get.return_value = fake_response({"2024-01-01": "Jour de l'an"})

    extract_public_holidays("https://example.test/holidays")

    mock_get.assert_called_once_with(
        "https://example.test/holidays", timeout=10)
