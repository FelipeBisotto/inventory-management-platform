import csv
from datetime import datetime
from decimal import Decimal
from io import StringIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import MovementType
from tests.integration.helpers import TZ, add_movement

pytestmark = pytest.mark.integration


@pytest.fixture
def history(session: Session, make_product):  # type: ignore[no-untyped-def]
    """Two products with movements in March/April 2025, including day-boundary edge cases."""
    notebook = make_product(name="Notebook", unit_price=Decimal("4000.00"), quantity=8)
    mouse = make_product(name="Mouse", unit_price=Decimal("100.00"), quantity=50)

    add_movement(session, notebook, MovementType.INBOUND, 10, datetime(2025, 3, 1, 9, tzinfo=TZ))
    # Sold at an older price: revenue must use 3500, not the current 4000 (BR-17).
    add_movement(
        session,
        notebook,
        MovementType.OUTBOUND,
        2,
        datetime(2025, 3, 5, 10, tzinfo=TZ),
        unit_price=Decimal("3500.00"),
    )
    # 23:30 local on Mar 31 is still March in Sao Paulo, though it is already April in UTC.
    add_movement(session, mouse, MovementType.OUTBOUND, 5, datetime(2025, 3, 31, 23, 30, tzinfo=TZ))
    add_movement(session, mouse, MovementType.OUTBOUND, 3, datetime(2025, 4, 1, 0, 30, tzinfo=TZ))
    add_movement(session, mouse, MovementType.INBOUND, 20, datetime(2025, 4, 10, tzinfo=TZ))
    return notebook, mouse


def test_dashboard_kpis_for_march(client: TestClient, history) -> None:  # type: ignore[no-untyped-def]
    body = client.get(
        "/api/v1/dashboard", params={"start": "2025-03-01", "end": "2025-03-31"}
    ).json()

    assert body["kpis"]["revenue"] == 2 * 3500 + 5 * 100  # BR-20
    assert body["kpis"]["items_sold"] == 7
    assert body["kpis"]["movements"] == 3
    # Stock value is real time, independent of the period (BR-21).
    assert body["kpis"]["stock_value"] == 8 * 4000 + 50 * 100
    assert body["kpis"]["items_in_stock"] == 58


def test_dashboard_monthly_sales_and_zero_months(client: TestClient, history) -> None:  # type: ignore[no-untyped-def]
    body = client.get(
        "/api/v1/dashboard", params={"start": "2025-02-01", "end": "2025-04-30"}
    ).json()

    assert body["monthly_sales"] == [
        {"month": "2025-02-01", "revenue": 0.0, "items_sold": 0},
        {"month": "2025-03-01", "revenue": 7500.0, "items_sold": 7},
        {"month": "2025-04-01", "revenue": 300.0, "items_sold": 3},
    ]


def test_top_products_only_count_the_period(client: TestClient, history) -> None:  # type: ignore[no-untyped-def]
    body = client.get(
        "/api/v1/dashboard", params={"start": "2025-04-01", "end": "2025-04-30"}
    ).json()

    assert body["top_products"] == [
        {
            "product_id": history[1].id,
            "name": "Mouse",
            "movement_count": 2,
            "inbound_quantity": 20,
            "outbound_quantity": 3,
        }
    ]


def test_dashboard_rejects_inverted_period(client: TestClient) -> None:
    response = client.get("/api/v1/dashboard", params={"start": "2025-05-01", "end": "2025-04-01"})
    assert response.status_code == 422


def test_dashboard_default_period_is_last_12_months(client: TestClient) -> None:
    period = client.get("/api/v1/dashboard").json()["period"]
    start, end = (datetime.fromisoformat(period[k]) for k in ("start", "end"))
    assert (end - start).days == 365


def test_stock_report_formats(client: TestClient, history) -> None:  # type: ignore[no-untyped-def]
    as_json = client.get("/api/v1/reports/stock").json()
    assert {p["name"]: p["stock_value"] for p in as_json} == {"Mouse": 5000.0, "Notebook": 32000.0}

    as_csv = client.get("/api/v1/reports/stock", params={"format": "csv"})
    assert as_csv.headers["content-type"].startswith("text/csv")
    assert "attachment" in as_csv.headers["content-disposition"]
    assert len(list(csv.reader(StringIO(as_csv.text)))) == 3

    as_pdf = client.get("/api/v1/reports/stock", params={"format": "pdf"})
    assert as_pdf.headers["content-type"] == "application/pdf"
    assert as_pdf.content.startswith(b"%PDF")


def test_movements_report(client: TestClient, history) -> None:  # type: ignore[no-untyped-def]
    params = {"start": "2025-03-31", "end": "2025-04-01"}
    rows = client.get("/api/v1/reports/movements", params=params).json()
    assert [(r["product_name"], r["quantity"]) for r in rows] == [("Mouse", 5), ("Mouse", 3)]

    as_csv = client.get("/api/v1/reports/movements", params={**params, "format": "csv"})
    assert 'filename="movements-20250331-20250401.csv"' in as_csv.headers["content-disposition"]


class TestAssistant:
    URL = "/api/v1/assistant/commands"

    def test_registers_movement_by_name_ignoring_case_and_accents(
        self,
        client: TestClient,
        make_product,  # type: ignore[no-untyped-def]
    ) -> None:
        product = make_product(name="Café Especial", quantity=10)

        response = client.post(self.URL, json={"command": "sell 4 CAFE especial"})

        assert response.status_code == 200
        body = response.json()
        assert body["action"] == "register_movement"
        assert body["stock_after"] == 6
        assert body["product_name"] == "Café Especial"
        assert client.get(f"/api/v1/products/{product.id}").json()["quantity"] == 6

    def test_follows_the_same_stock_rules_as_the_api(
        self,
        client: TestClient,
        make_product,  # type: ignore[no-untyped-def]
    ) -> None:
        make_product(name="Chair", quantity=1)
        response = client.post(self.URL, json={"command": "sell 2 chair"})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "insufficient_stock"

    def test_unknown_product(self, client: TestClient) -> None:
        response = client.post(self.URL, json={"command": "restock 5 unicorn"})
        assert response.status_code == 404

    def test_sales_query(self, client: TestClient, history) -> None:  # type: ignore[no-untyped-def]
        response = client.post(self.URL, json={"command": "sales in March 2025"})

        body = response.json()
        assert body["revenue"] == 7500.0
        assert body["items_sold"] == 7
        assert body["message"] == "7 item(s) sold in March 2025, totaling BRL 7,500.00."

    def test_command_not_understood(self, client: TestClient) -> None:
        response = client.post(self.URL, json={"command": "hello there"})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "command_not_understood"


def test_health(client: TestClient) -> None:
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ok", "database": "up"}


def test_responses_carry_a_request_id(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"
    assert client.get("/health/live").headers["X-Request-ID"]
