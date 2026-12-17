from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models import MovementType

pytestmark = pytest.mark.integration

URL = "/api/v1/products"


@pytest.fixture
def payload() -> dict[str, Any]:
    return {
        "name": "Notebook Pro 14",
        "description": "14-inch notebook",
        "category": "Electronics",
        "unit_price": 4500.0,
        "quantity": 10,
    }


class TestCreate:
    def test_creates_product_and_computes_stock_value(
        self, client: TestClient, payload: dict[str, Any]
    ) -> None:
        response = client.post(URL, json=payload)

        assert response.status_code == 201
        body = response.json()
        assert body["id"] > 0
        assert body["name"] == "Notebook Pro 14"
        assert body["stock_value"] == 45000.0

    def test_trims_text_fields(self, client: TestClient, payload: dict[str, Any]) -> None:
        payload["name"] = "  Notebook  "
        assert client.post(URL, json=payload).json()["name"] == "Notebook"

    def test_opening_stock_can_be_zero(self, client: TestClient, payload: dict[str, Any]) -> None:
        payload["quantity"] = 0
        assert client.post(URL, json=payload).status_code == 201  # BR-04

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("name", "   "),  # BR-01
            ("category", ""),  # BR-05
            ("unit_price", 0),  # BR-03
            ("unit_price", -1),
            ("unit_price", 10.999),  # more than 2 decimal places
            ("quantity", -1),  # BR-04
            ("quantity", 1.5),
        ],
    )
    def test_rejects_invalid_fields(
        self, client: TestClient, payload: dict[str, Any], field: str, value: object
    ) -> None:
        payload[field] = value
        response = client.post(URL, json=payload)

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"
        assert response.json()["error"]["details"][0]["field"] == field

    def test_rejects_duplicate_name_ignoring_case(
        self, client: TestClient, payload: dict[str, Any]
    ) -> None:
        client.post(URL, json=payload)
        payload["name"] = "NOTEBOOK pro 14"

        response = client.post(URL, json=payload)

        assert response.status_code == 409  # BR-02
        assert "already exists" in response.json()["error"]["message"]


class TestRead:
    def test_get_unknown_product_returns_404(self, client: TestClient) -> None:
        response = client.get(f"{URL}/999999")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"

    def test_list_is_paginated_and_sorted_by_name(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        for name in ["charlie", "Alpha", "bravo"]:
            make_product(name=name)

        response = client.get(URL, params={"limit": 2, "offset": 0})

        body = response.json()
        assert body["total"] == 3
        assert [p["name"] for p in body["items"]] == ["Alpha", "bravo"]
        assert (
            client.get(URL, params={"limit": 2, "offset": 2}).json()["items"][0]["name"]
            == "charlie"
        )

    def test_page_size_is_capped(self, client: TestClient) -> None:
        assert client.get(URL, params={"limit": 10_000}).json()["limit"] == 100

    def test_search_and_category_filters(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        make_product(name="Blue Pen", category="Office")
        make_product(name="Black Pen", category="Office")
        make_product(name="100% Cotton Shirt", category="Apparel")

        assert client.get(URL, params={"search": "pen"}).json()["total"] == 2
        assert client.get(URL, params={"category": "apparel"}).json()["total"] == 1
        # Wildcards typed by the user are matched literally.
        assert client.get(URL, params={"search": "%"}).json()["total"] == 1


class TestUpdate:
    def test_partial_update(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        product = make_product(name="Mouse", unit_price=100)

        response = client.patch(f"{URL}/{product.id}", json={"unit_price": 120.5})

        assert response.status_code == 200
        assert response.json()["unit_price"] == 120.5
        assert response.json()["name"] == "Mouse"

    def test_revalidates_fields(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        product = make_product()
        response = client.patch(f"{URL}/{product.id}", json={"unit_price": 0})
        assert response.status_code == 422  # BR-07

    def test_quantity_cannot_be_edited_directly(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        product = make_product(quantity=5)

        response = client.patch(f"{URL}/{product.id}", json={"quantity": 500})

        assert response.status_code == 422  # BR-09: stock only changes through movements
        assert client.get(f"{URL}/{product.id}").json()["quantity"] == 5

    def test_rename_to_existing_name_conflicts(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        make_product(name="Keyboard")
        product = make_product(name="Mouse")

        response = client.patch(f"{URL}/{product.id}", json={"name": "keyboard"})

        assert response.status_code == 409

    def test_rename_changing_only_case_is_allowed(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        product = make_product(name="mouse")
        response = client.patch(f"{URL}/{product.id}", json={"name": "Mouse"})
        assert response.status_code == 200


class TestDelete:
    def test_requires_confirmation(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        product = make_product()

        response = client.delete(f"{URL}/{product.id}")

        assert response.status_code == 422  # BR-08
        assert client.get(f"{URL}/{product.id}").status_code == 200

    def test_deletes_product_without_movements(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        product = make_product()

        assert client.delete(f"{URL}/{product.id}", params={"confirm": True}).status_code == 204
        assert client.get(f"{URL}/{product.id}").status_code == 404

    def test_cannot_delete_product_with_movements(self, client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
        product = make_product()
        client.post(
            "/api/v1/stock-movements",
            json={"product_id": product.id, "type": MovementType.INBOUND, "quantity": 1},
        )

        response = client.delete(f"{URL}/{product.id}", params={"confirm": True})

        assert response.status_code == 409  # BR-06

    def test_unknown_product_returns_404(self, client: TestClient) -> None:
        assert client.delete(f"{URL}/999999", params={"confirm": True}).status_code == 404
