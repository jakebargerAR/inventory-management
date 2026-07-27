"""
Tests for restocking API endpoints.
"""
from datetime import datetime

import pytest

import main


@pytest.fixture(autouse=True)
def reset_restock_orders():
    """Clear submitted restocking orders so each test starts from a clean slate."""
    main.submitted_restock_orders.clear()
    yield
    main.submitted_restock_orders.clear()


@pytest.fixture
def sample_restock_request():
    """Sample restocking order request payload."""
    return {
        "budget": 25000,
        "items": [
            {
                "sku": "WDG-001",
                "name": "Industrial Widget Type A",
                "quantity": 100,
                "unit_price": 185.0,
                "lead_time_days": 14,
                "supplier": "Nordic Industrial Supply"
            },
            {
                "sku": "FLT-405",
                "name": "Oil Filter Cartridge",
                "quantity": 50,
                "unit_price": 42.0,
                "lead_time_days": 7,
                "supplier": "Clearflow Filtration"
            }
        ]
    }


class TestDemandForecastRestockingFields:
    """Test suite for the restocking fields added to the demand forecast."""

    def test_demand_forecasts_expose_restocking_fields(self, client):
        """Test that every forecast carries the fields restocking depends on."""
        response = client.get("/api/demand")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        for forecast in data:
            assert "unit_cost" in forecast
            assert "lead_time_days" in forecast
            assert "supplier" in forecast

    def test_demand_forecast_field_types(self, client):
        """Test that restocking fields have proper types and valid ranges."""
        response = client.get("/api/demand")
        data = response.json()

        for forecast in data:
            assert isinstance(forecast["unit_cost"], (int, float))
            assert isinstance(forecast["lead_time_days"], int)
            assert isinstance(forecast["supplier"], str)
            assert forecast["unit_cost"] > 0
            assert forecast["lead_time_days"] > 0
            assert forecast["supplier"] != ""


class TestRestockOrdersEndpoints:
    """Test suite for restocking order submission and retrieval."""

    def test_get_restock_orders_empty(self, client):
        """Test that no restocking orders exist before any are submitted."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 0

    def test_create_restock_order(self, client, sample_restock_request):
        """Test submitting a restocking order."""
        response = client.post("/api/restock-orders", json=sample_restock_request)
        assert response.status_code == 201

        order = response.json()
        assert "id" in order
        assert "order_number" in order
        assert "items" in order
        assert "status" in order
        assert "order_date" in order
        assert "expected_delivery" in order
        assert "total_value" in order
        assert "budget" in order
        assert "lead_time_days" in order

        assert order["status"] == "Submitted"
        assert order["budget"] == sample_restock_request["budget"]
        assert len(order["items"]) == 2

    def test_restock_order_items_structure(self, client, sample_restock_request):
        """Test that submitted items round-trip with the fields the UI needs."""
        response = client.post("/api/restock-orders", json=sample_restock_request)
        order = response.json()

        for item in order["items"]:
            assert "sku" in item
            assert "name" in item
            assert "quantity" in item
            assert "unit_price" in item
            assert "lead_time_days" in item
            assert "supplier" in item
            assert isinstance(item["quantity"], int)
            assert isinstance(item["unit_price"], (int, float))
            assert isinstance(item["lead_time_days"], int)

    def test_restock_order_total_value_calculation(self, client, sample_restock_request):
        """Test that the order total is the sum of its line items."""
        response = client.post("/api/restock-orders", json=sample_restock_request)
        order = response.json()

        calculated_total = sum(
            item["quantity"] * item["unit_price"]
            for item in sample_restock_request["items"]
        )
        assert abs(order["total_value"] - calculated_total) < 0.01

    def test_restock_order_lead_time_is_slowest_item(self, client, sample_restock_request):
        """Test that order lead time comes from the slowest line item."""
        response = client.post("/api/restock-orders", json=sample_restock_request)
        order = response.json()

        expected_lead_time = max(
            item["lead_time_days"] for item in sample_restock_request["items"]
        )
        assert order["lead_time_days"] == expected_lead_time

    def test_restock_order_expected_delivery_matches_lead_time(self, client, sample_restock_request):
        """Test that expected delivery is the order date plus the lead time."""
        response = client.post("/api/restock-orders", json=sample_restock_request)
        order = response.json()

        order_date = datetime.fromisoformat(order["order_date"])
        expected_delivery = datetime.fromisoformat(order["expected_delivery"])

        assert (expected_delivery - order_date).days == order["lead_time_days"]

    def test_restock_order_number_format_and_sequence(self, client, sample_restock_request):
        """Test that order numbers are prefixed and increment per submission."""
        first = client.post("/api/restock-orders", json=sample_restock_request).json()
        second = client.post("/api/restock-orders", json=sample_restock_request).json()

        assert first["order_number"].startswith("RST-")
        assert second["order_number"].startswith("RST-")
        assert first["order_number"].endswith("0001")
        assert second["order_number"].endswith("0002")
        assert first["id"] != second["id"]

    def test_get_restock_orders_returns_newest_first(self, client, sample_restock_request):
        """Test that submitted orders are listed newest first."""
        first = client.post("/api/restock-orders", json=sample_restock_request).json()
        second = client.post("/api/restock-orders", json=sample_restock_request).json()

        response = client.get("/api/restock-orders")
        assert response.status_code == 200

        data = response.json()
        assert len(data) == 2
        assert data[0]["order_number"] == second["order_number"]
        assert data[1]["order_number"] == first["order_number"]

    def test_submitted_order_appears_in_listing(self, client, sample_restock_request):
        """Test that a submitted order is retrievable for the Orders tab."""
        created = client.post("/api/restock-orders", json=sample_restock_request).json()

        data = client.get("/api/restock-orders").json()
        match = next((o for o in data if o["id"] == created["id"]), None)

        assert match is not None
        assert match["order_number"] == created["order_number"]
        assert match["total_value"] == created["total_value"]
        assert match["expected_delivery"] == created["expected_delivery"]


class TestRestockOrderValidation:
    """Test suite for restocking order validation rules."""

    def test_create_restock_order_with_no_items(self, client):
        """Test that an order with no items is rejected."""
        response = client.post("/api/restock-orders", json={"budget": 1000, "items": []})
        assert response.status_code == 400

        data = response.json()
        assert "detail" in data
        assert "at least one item" in data["detail"].lower()

    def test_create_restock_order_exceeding_budget(self, client, sample_restock_request):
        """Test that an order costing more than the budget is rejected."""
        sample_restock_request["budget"] = 100

        response = client.post("/api/restock-orders", json=sample_restock_request)
        assert response.status_code == 400

        data = response.json()
        assert "detail" in data
        assert "exceeds" in data["detail"].lower()

    def test_create_restock_order_with_zero_quantity(self, client, sample_restock_request):
        """Test that a zero-quantity line item is rejected."""
        sample_restock_request["items"][0]["quantity"] = 0

        response = client.post("/api/restock-orders", json=sample_restock_request)
        assert response.status_code == 400

        data = response.json()
        assert "detail" in data
        assert "greater than zero" in data["detail"].lower()

    def test_create_restock_order_with_negative_quantity(self, client, sample_restock_request):
        """Test that a negative-quantity line item is rejected."""
        sample_restock_request["items"][0]["quantity"] = -5

        response = client.post("/api/restock-orders", json=sample_restock_request)
        assert response.status_code == 400

        data = response.json()
        assert "greater than zero" in data["detail"].lower()

    def test_create_restock_order_with_zero_budget(self, client, sample_restock_request):
        """Test that a non-positive budget is rejected."""
        sample_restock_request["budget"] = 0

        response = client.post("/api/restock-orders", json=sample_restock_request)
        assert response.status_code == 400

        data = response.json()
        assert "budget" in data["detail"].lower()

    def test_create_restock_order_missing_required_field(self, client):
        """Test that a malformed payload fails validation."""
        response = client.post("/api/restock-orders", json={
            "budget": 1000,
            "items": [{"sku": "WDG-001", "quantity": 1}]
        })
        assert response.status_code == 422

    def test_rejected_order_is_not_stored(self, client, sample_restock_request):
        """Test that a rejected submission leaves no order behind."""
        sample_restock_request["budget"] = 100
        client.post("/api/restock-orders", json=sample_restock_request)

        data = client.get("/api/restock-orders").json()
        assert len(data) == 0
