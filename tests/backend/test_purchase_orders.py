"""
Tests for purchase order API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def reset_purchase_orders():
    """Clear purchase orders so each test starts from a clean slate."""
    main.purchase_orders.clear()
    yield
    main.purchase_orders.clear()


@pytest.fixture
def backlog_item_id(client):
    """The id of a real backlog item to raise purchase orders against."""
    backlog = client.get("/api/backlog").json()
    assert len(backlog) > 0
    return backlog[0]["id"]


@pytest.fixture
def sample_purchase_order(backlog_item_id):
    """Sample purchase order creation payload."""
    return {
        "backlog_item_id": backlog_item_id,
        "supplier_name": "Clearflow Filtration",
        "quantity": 350,
        "unit_cost": 42.0,
        "expected_delivery_date": "2025-11-14",
        "notes": "Expedite to cover the backlog shortfall"
    }


class TestPurchaseOrdersEndpoints:
    """Test suite for purchase order creation and retrieval."""

    def test_create_purchase_order(self, client, sample_purchase_order):
        """Test raising a purchase order against a backlog item."""
        response = client.post("/api/purchase-orders", json=sample_purchase_order)
        assert response.status_code == 201

        po = response.json()
        assert "id" in po
        assert "created_date" in po
        assert po["backlog_item_id"] == sample_purchase_order["backlog_item_id"]
        assert po["supplier_name"] == sample_purchase_order["supplier_name"]
        assert po["quantity"] == sample_purchase_order["quantity"]
        assert po["unit_cost"] == sample_purchase_order["unit_cost"]
        assert po["expected_delivery_date"] == sample_purchase_order["expected_delivery_date"]
        assert po["notes"] == sample_purchase_order["notes"]
        assert po["status"] == "Pending"

    def test_create_purchase_order_without_notes(self, client, sample_purchase_order):
        """Test that notes are optional."""
        del sample_purchase_order["notes"]

        response = client.post("/api/purchase-orders", json=sample_purchase_order)
        assert response.status_code == 201
        assert response.json()["notes"] is None

    def test_get_purchase_order_by_backlog_item(self, client, sample_purchase_order, backlog_item_id):
        """Test retrieving a purchase order by its backlog item."""
        created = client.post("/api/purchase-orders", json=sample_purchase_order).json()

        response = client.get(f"/api/purchase-orders/{backlog_item_id}")
        assert response.status_code == 200

        po = response.json()
        assert po["id"] == created["id"]
        assert po["backlog_item_id"] == backlog_item_id

    def test_get_nonexistent_purchase_order(self, client, backlog_item_id):
        """Test retrieving a purchase order for a backlog item that has none."""
        response = client.get(f"/api/purchase-orders/{backlog_item_id}")
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "no purchase order" in data["detail"].lower()

    def test_backlog_flag_is_false_before_purchase_order(self, client, backlog_item_id):
        """Test that has_purchase_order starts false."""
        backlog = client.get("/api/backlog").json()
        item = next(i for i in backlog if i["id"] == backlog_item_id)

        assert item["has_purchase_order"] is False

    def test_backlog_flag_flips_after_purchase_order(self, client, sample_purchase_order, backlog_item_id):
        """Test that raising a purchase order sets has_purchase_order on the backlog item."""
        client.post("/api/purchase-orders", json=sample_purchase_order)

        backlog = client.get("/api/backlog").json()
        item = next(i for i in backlog if i["id"] == backlog_item_id)

        assert item["has_purchase_order"] is True

    def test_purchase_order_does_not_flag_other_backlog_items(self, client, sample_purchase_order, backlog_item_id):
        """Test that only the targeted backlog item is flagged."""
        client.post("/api/purchase-orders", json=sample_purchase_order)

        backlog = client.get("/api/backlog").json()
        others = [i for i in backlog if i["id"] != backlog_item_id]

        assert len(others) > 0
        for item in others:
            assert item["has_purchase_order"] is False


class TestPurchaseOrderValidation:
    """Test suite for purchase order validation rules."""

    def test_create_for_nonexistent_backlog_item(self, client, sample_purchase_order):
        """Test that an unknown backlog item is rejected."""
        sample_purchase_order["backlog_item_id"] = "nonexistent-999"

        response = client.post("/api/purchase-orders", json=sample_purchase_order)
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_duplicate_purchase_order_rejected(self, client, sample_purchase_order):
        """Test that a backlog item can only carry one purchase order."""
        client.post("/api/purchase-orders", json=sample_purchase_order)

        response = client.post("/api/purchase-orders", json=sample_purchase_order)
        assert response.status_code == 400
        assert "already has" in response.json()["detail"].lower()

    def test_create_with_blank_supplier(self, client, sample_purchase_order):
        """Test that a blank supplier name is rejected."""
        sample_purchase_order["supplier_name"] = "   "

        response = client.post("/api/purchase-orders", json=sample_purchase_order)
        assert response.status_code == 400
        assert "supplier" in response.json()["detail"].lower()

    def test_create_with_zero_quantity(self, client, sample_purchase_order):
        """Test that a non-positive quantity is rejected."""
        sample_purchase_order["quantity"] = 0

        response = client.post("/api/purchase-orders", json=sample_purchase_order)
        assert response.status_code == 400
        assert "quantity" in response.json()["detail"].lower()

    def test_create_with_negative_unit_cost(self, client, sample_purchase_order):
        """Test that a non-positive unit cost is rejected."""
        sample_purchase_order["unit_cost"] = -5.0

        response = client.post("/api/purchase-orders", json=sample_purchase_order)
        assert response.status_code == 400
        assert "unit cost" in response.json()["detail"].lower()

    def test_create_with_invalid_delivery_date(self, client, sample_purchase_order):
        """Test that a malformed delivery date is rejected."""
        sample_purchase_order["expected_delivery_date"] = "14/11/2025"

        response = client.post("/api/purchase-orders", json=sample_purchase_order)
        assert response.status_code == 400
        assert "yyyy-mm-dd" in response.json()["detail"].lower()

    def test_create_missing_required_field(self, client, backlog_item_id):
        """Test that an incomplete payload fails validation."""
        response = client.post("/api/purchase-orders", json={
            "backlog_item_id": backlog_item_id,
            "supplier_name": "Clearflow Filtration"
        })
        assert response.status_code == 422

    def test_rejected_purchase_order_is_not_stored(self, client, sample_purchase_order, backlog_item_id):
        """Test that a rejected submission leaves no purchase order behind."""
        sample_purchase_order["quantity"] = 0
        client.post("/api/purchase-orders", json=sample_purchase_order)

        response = client.get(f"/api/purchase-orders/{backlog_item_id}")
        assert response.status_code == 404
