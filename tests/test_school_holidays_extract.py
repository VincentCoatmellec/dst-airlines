from unittest.mock import patch, Mock

from src.extract.school_holidays import extract_school_holidays


def fake_page(records, total_count):
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {
        "total_count": total_count,
        "records": [{"record": {"fields": record}} for record in records],
    }
    return response


@patch("src.extract.school_holidays.requests.get")
def test_extract_school_holidays_single_page(mock_get):
    mock_get.return_value = fake_page(
        [{"description": "Vacances de Noël"}, {"description": "Vacances d'été"}],
        total_count=2,
    )

    df = extract_school_holidays("https://example.test/holidays?base=x")

    assert mock_get.call_count == 1
    assert len(df) == 2
    assert set(df["description"]) == {"Vacances de Noël", "Vacances d'été"}


@patch("src.extract.school_holidays.requests.get")
def test_extract_school_holidays_follows_pagination_until_total_count(mock_get):
    mock_get.side_effect = [
        fake_page([{"description": f"row-{i}"} for i in range(100)], total_count=150),
        fake_page([{"description": f"row-{i}"} for i in range(100, 150)], total_count=150),
    ]

    df = extract_school_holidays("https://example.test/holidays?base=x")

    assert mock_get.call_count == 2
    assert len(df) == 150

    first_call_url = mock_get.call_args_list[0].args[0]
    second_call_url = mock_get.call_args_list[1].args[0]
    assert "offset=0" in first_call_url
    assert "offset=100" in second_call_url
