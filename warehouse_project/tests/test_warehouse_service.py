# tests/test_warehouse_service.py
import pytest
from unittest.mock import Mock
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.warehouse_service import (
    WarehouseService, EventPublisher,
    ValidationError, NotFoundError,
    InsufficientStockError
)


@pytest.fixture
def mock_repos():
    product_repo = Mock()
    supplier_repo = Mock()
    movement_repo = Mock()
    reservation_repo = Mock()
    return product_repo, supplier_repo, movement_repo, reservation_repo


@pytest.fixture
def service(mock_repos):
    product_repo, supplier_repo, movement_repo, reservation_repo = mock_repos
    event_publisher = EventPublisher(enabled=False)
    return WarehouseService(
        product_repo, supplier_repo, movement_repo,
        reservation_repo, event_publisher
    )


class TestWarehouseService:

    def test_add_product_success(self, service, mock_repos):
        product_repo, _, _, _ = mock_repos
        product_repo.find_by_sku.return_value = None
        product_repo.save.return_value = {
            'id': 1, 'name': 'Test Product', 'sku': 'TEST001',
            'category': 'Electronics', 'price': 100.0,
            'quantity': 10, 'reserved_quantity': 0, 'min_stock': 5
        }
        result = service.add_product(
            name='Test Product', sku='TEST001', category='Electronics',
            price=100.0, quantity=10, min_stock=5
        )
        assert result['id'] == 1
        assert result['name'] == 'Test Product'
        product_repo.save.assert_called_once()

    def test_add_product_duplicate_sku(self, service, mock_repos):
        product_repo, _, _, _ = mock_repos
        product_repo.find_by_sku.return_value = {'id': 1, 'sku': 'TEST001'}
        with pytest.raises(ValidationError, match="уже существует"):
            service.add_product(
                name='Test Product', sku='TEST001', category='Electronics',
                price=100.0, quantity=10
            )

    def test_add_product_invalid_price(self, service, mock_repos):
        product_repo, _, _, _ = mock_repos
        product_repo.find_by_sku.return_value = None
        with pytest.raises(ValidationError, match="не может быть отрицательной"):
            service.add_product(
                name='Test Product', sku='TEST001', category='Electronics',
                price=-10.0, quantity=10
            )

    def test_receive_goods_success(self, service, mock_repos):
        product_repo, supplier_repo, movement_repo, _ = mock_repos
        product_repo.find_by_id.return_value = {
            'id': 1, 'name': 'Test Product', 'quantity': 10,
            'reserved_quantity': 0
        }
        supplier_repo.find_by_id.return_value = {'id': 1, 'name': 'Test Supplier'}
        product_repo.update_quantity.return_value = {
            'id': 1, 'name': 'Test Product', 'quantity': 20
        }
        movement_repo.save.return_value = {
            'id': 1, 'product_id': 1, 'type': 'receipt',
            'quantity': 10, 'document_number': 'REC-001'
        }
        result = service.receive_goods(product_id=1, quantity=10, supplier_id=1)
        assert result['product']['quantity'] == 20
        assert result['movement']['type'] == 'receipt'
        product_repo.update_quantity.assert_called_with(1, 10)

    def test_receive_goods_product_not_found(self, service, mock_repos):
        product_repo, _, _, _ = mock_repos
        product_repo.find_by_id.return_value = None
        with pytest.raises(NotFoundError, match="не найден"):
            service.receive_goods(product_id=999, quantity=10)

    def test_ship_goods_success(self, service, mock_repos):
        product_repo, _, movement_repo, reservation_repo = mock_repos
        product_repo.find_by_id.return_value = {
            'id': 1, 'name': 'Test Product', 'quantity': 20,
            'reserved_quantity': 5
        }
        product_repo.update_quantity.return_value = {
            'id': 1, 'name': 'Test Product', 'quantity': 15,
            'reserved_quantity': 5
        }
        product_repo.update_reserved.return_value = {
            'id': 1, 'name': 'Test Product', 'quantity': 15,
            'reserved_quantity': 0
        }
        movement_repo.save.return_value = {
            'id': 1, 'product_id': 1, 'type': 'shipment',
            'quantity': -5, 'document_number': 'SHIP-001'
        }
        reservation_repo.find_active_by_product.return_value = [
            {'id': 1, 'product_id': 1, 'order_id': 'ORD-001', 'quantity': 5, 'status': 'active'}
        ]
        reservation_repo.update_status.return_value = {'id': 1, 'status': 'shipped'}
        result = service.ship_goods(product_id=1, quantity=5, order_id='ORD-001')
        assert result['product']['quantity'] == 15
        assert result['movement']['type'] == 'shipment'
        product_repo.update_quantity.assert_called_with(1, -5)

    def test_ship_goods_insufficient_stock(self, service, mock_repos):
        product_repo, _, _, _ = mock_repos
        product_repo.find_by_id.return_value = {
            'id': 1, 'quantity': 10, 'reserved_quantity': 8
        }
        with pytest.raises(InsufficientStockError, match="Недостаточно товара"):
            service.ship_goods(product_id=1, quantity=5)

    def test_reserve_product_success(self, service, mock_repos):
        product_repo, _, _, reservation_repo = mock_repos
        product_repo.find_by_id.return_value = {
            'id': 1, 'name': 'Test Product', 'quantity': 20,
            'reserved_quantity': 5
        }
        product_repo.update_reserved.return_value = {
            'id': 1, 'quantity': 20, 'reserved_quantity': 10
        }
        reservation_repo.save.return_value = {
            'id': 1, 'product_id': 1, 'order_id': 'ORD-001',
            'quantity': 5, 'status': 'active'
        }
        result = service.reserve_product(product_id=1, quantity=5, order_id='ORD-001')
        assert result['product']['reserved_quantity'] == 10
        assert result['reservation']['status'] == 'active'

    def test_release_reservation_success(self, service, mock_repos):
        product_repo, _, _, reservation_repo = mock_repos
        reservation_repo.find_by_id.return_value = {
            'id': 1, 'product_id': 1, 'order_id': 'ORD-001',
            'quantity': 5, 'status': 'active'
        }
        product_repo.find_by_id.return_value = {
            'id': 1, 'quantity': 20, 'reserved_quantity': 10
        }
        product_repo.update_reserved.return_value = {
            'id': 1, 'quantity': 20, 'reserved_quantity': 5
        }
        reservation_repo.update_status.return_value = {
            'id': 1, 'status': 'cancelled'
        }
        result = service.release_reservation(reservation_id=1)
        assert result['product']['reserved_quantity'] == 5
        assert result['reservation']['status'] == 'cancelled'

    def test_get_product_stock(self, service, mock_repos):
        product_repo, _, _, _ = mock_repos
        product_repo.find_by_id.return_value = {
            'id': 1, 'name': 'Test Product', 'quantity': 20,
            'reserved_quantity': 5, 'min_stock': 10
        }
        result = service.get_product_stock(product_id=1)
        assert result['available'] == 15
        assert result['is_low_stock'] == False
        assert result['need_reorder'] == False