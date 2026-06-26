# services/warehouse_service.py
import logging
import json
from datetime import date, datetime
from typing import Optional, List, Dict, Any
from repositories.interfaces import (
    ProductRepository, SupplierRepository,
    StockMovementRepository, ReservationRepository
)


class WarehouseError(Exception):
    pass


class ValidationError(WarehouseError):
    pass


class NotFoundError(WarehouseError):
    pass


class InsufficientStockError(WarehouseError):
    pass


class ReservationError(WarehouseError):
    pass


class EventPublisher:
    def __init__(self, enabled: bool = True):
        self._enabled = enabled
        self._logger = logging.getLogger(__name__)
    
    def publish(self, event_type: str, data: Dict[str, Any]):
        if not self._enabled:
            return
        event = {
            'event_type': event_type,
            'timestamp': datetime.now().isoformat(),
            'data': data
        }
        self._logger.info(f"EVENT: {json.dumps(event, ensure_ascii=False)}")


class WarehouseService:
    def __init__(
        self,
        product_repo: ProductRepository,
        supplier_repo: SupplierRepository,
        movement_repo: StockMovementRepository,
        reservation_repo: ReservationRepository,
        event_publisher: Optional[EventPublisher] = None
    ):
        self._product_repo = product_repo
        self._supplier_repo = supplier_repo
        self._movement_repo = movement_repo
        self._reservation_repo = reservation_repo
        self._event_publisher = event_publisher or EventPublisher()
        self._logger = logging.getLogger(__name__)
    
    def add_product(
        self,
        name: str,
        sku: str,
        category: str,
        price: float,
        quantity: int = 0,
        min_stock: int = 0,
        description: str = ""
    ) -> Dict[str, Any]:
        if not name or not name.strip():
            raise ValidationError("Название товара обязательно")
        if not sku or not sku.strip():
            raise ValidationError("Артикул обязателен")
        if price < 0:
            raise ValidationError("Цена не может быть отрицательной")
        if quantity < 0:
            raise ValidationError("Количество не может быть отрицательным")
        if min_stock < 0:
            raise ValidationError("Минимальный остаток не может быть отрицательным")
        
        existing = self._product_repo.find_by_sku(sku)
        if existing:
            raise ValidationError(f"Товар с артикулом {sku} уже существует")
        
        product_data = {
            'name': name.strip(),
            'sku': sku.strip(),
            'category': category.strip() if category else "",
            'price': price,
            'quantity': quantity,
            'reserved_quantity': 0,
            'min_stock': min_stock,
            'description': description.strip() if description else ""
        }
        
        saved = self._product_repo.save(product_data)
        self._logger.info(f"Добавлен товар: {name} (ID: {saved['id']}, SKU: {sku})")
        self._event_publisher.publish('product_added', {
            'product_id': saved['id'],
            'name': name,
            'sku': sku,
            'category': category
        })
        return saved
    
    def receive_goods(
        self,
        product_id: int,
        quantity: int,
        supplier_id: Optional[int] = None,
        document_number: str = ""
    ) -> Dict[str, Any]:
        if quantity <= 0:
            raise ValidationError("Количество поступления должно быть положительным")
        
        product = self._product_repo.find_by_id(product_id)
        if not product:
            raise NotFoundError(f"Товар с ID {product_id} не найден")
        
        supplier_name = "Неизвестный поставщик"
        if supplier_id:
            supplier = self._supplier_repo.find_by_id(supplier_id)
            if not supplier:
                raise NotFoundError(f"Поставщик с ID {supplier_id} не найден")
            supplier_name = supplier.get('name', 'Неизвестный поставщик')
        
        updated_product = self._product_repo.update_quantity(product_id, quantity)
        if not updated_product:
            raise WarehouseError("Не удалось обновить количество товара")
        
        movement = self._movement_repo.save({
            'product_id': product_id,
            'type': 'receipt',
            'quantity': quantity,
            'date': date.today(),
            'document_number': document_number or f"REC-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            'supplier_id': supplier_id,
            'notes': f"Поступление от {supplier_name}"
        })
        
        self._logger.info(
            f"Поступление товара: {product['name']}, "
            f"количество: {quantity}, документ: {movement['document_number']}"
        )
        
        self._event_publisher.publish('goods_received', {
            'product_id': product_id,
            'product_name': product['name'],
            'quantity': quantity,
            'new_quantity': updated_product['quantity'],
            'document_number': movement['document_number']
        })
        
        return {
            'product': updated_product,
            'movement': movement
        }
    
    def ship_goods(
        self,
        product_id: int,
        quantity: int,
        order_id: str = "",
        document_number: str = ""
    ) -> Dict[str, Any]:
        if quantity <= 0:
            raise ValidationError("Количество отгрузки должно быть положительным")
        
        product = self._product_repo.find_by_id(product_id)
        if not product:
            raise NotFoundError(f"Товар с ID {product_id} не найден")
        
        available = product['quantity'] - product.get('reserved_quantity', 0)
        if available < quantity:
            raise InsufficientStockError(
                f"Недостаточно товара на складе. Доступно: {available}, "
                f"запрошено: {quantity}"
            )
        
        updated_product = self._product_repo.update_quantity(product_id, -quantity)
        if not updated_product:
            raise WarehouseError("Не удалось обновить количество товара")
        
        reserved_to_release = min(
            quantity,
            product.get('reserved_quantity', 0)
        )
        if reserved_to_release > 0:
            self._product_repo.update_reserved(product_id, -reserved_to_release)
            reservations = self._reservation_repo.find_active_by_product(product_id)
            to_release = reserved_to_release
            for reservation in reservations:
                if to_release <= 0:
                    break
                if reservation.get('order_id') == order_id:
                    release_qty = min(reservation['quantity'], to_release)
                    self._reservation_repo.update_status(reservation['id'], 'shipped')
                    to_release -= release_qty
        
        movement = self._movement_repo.save({
            'product_id': product_id,
            'type': 'shipment',
            'quantity': -quantity,
            'date': date.today(),
            'document_number': document_number or f"SHIP-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            'order_id': order_id,
            'notes': f"Отгрузка по заказу {order_id}" if order_id else "Отгрузка"
        })
        
        self._logger.info(
            f"Отгрузка товара: {product['name']}, "
            f"количество: {quantity}, заказ: {order_id or 'без заказа'}"
        )
        
        self._event_publisher.publish('goods_shipped', {
            'product_id': product_id,
            'product_name': product['name'],
            'quantity': quantity,
            'new_quantity': updated_product['quantity'],
            'order_id': order_id,
            'document_number': movement['document_number']
        })
        
        return {
            'product': updated_product,
            'movement': movement
        }
    
    def reserve_product(
        self,
        product_id: int,
        quantity: int,
        order_id: str
    ) -> Dict[str, Any]:
        if quantity <= 0:
            raise ValidationError("Количество резерва должно быть положительным")
        if not order_id or not order_id.strip():
            raise ValidationError("ID заказа обязателен")
        
        product = self._product_repo.find_by_id(product_id)
        if not product:
            raise NotFoundError(f"Товар с ID {product_id} не найден")
        
        available = product['quantity'] - product.get('reserved_quantity', 0)
        if available < quantity:
            raise InsufficientStockError(
                f"Недостаточно товара для резерва. Доступно: {available}, "
                f"запрошено: {quantity}"
            )
        
        updated_product = self._product_repo.update_reserved(product_id, quantity)
        if not updated_product:
            raise ReservationError("Не удалось зарезервировать товар")
        
        reservation = self._reservation_repo.save({
            'product_id': product_id,
            'quantity': quantity,
            'order_id': order_id.strip(),
            'status': 'active',
            'created_at': datetime.now()
        })
        
        self._logger.info(
            f"Зарезервирован товар: {product['name']}, "
            f"количество: {quantity}, заказ: {order_id}"
        )
        
        self._event_publisher.publish('product_reserved', {
            'product_id': product_id,
            'product_name': product['name'],
            'quantity': quantity,
            'reserved_total': updated_product.get('reserved_quantity', 0),
            'order_id': order_id
        })
        
        return {
            'product': updated_product,
            'reservation': reservation
        }
    
    def release_reservation(self, reservation_id: int) -> Dict[str, Any]:
        reservation = self._reservation_repo.find_by_id(reservation_id)
        if not reservation:
            raise NotFoundError(f"Резерв с ID {reservation_id} не найден")
        
        if reservation['status'] != 'active':
            raise ReservationError(f"Резерв уже {reservation['status']}")
        
        product = self._product_repo.find_by_id(reservation['product_id'])
        if product:
            updated_product = self._product_repo.update_reserved(
                reservation['product_id'],
                -reservation['quantity']
            )
        else:
            updated_product = None
        
        updated_reservation = self._reservation_repo.update_status(
            reservation_id,
            'cancelled'
        )
        
        self._logger.info(
            f"Отменён резерв ID {reservation_id}, "
            f"освобождено {reservation['quantity']} шт."
        )
        
        self._event_publisher.publish('reservation_released', {
            'reservation_id': reservation_id,
            'product_id': reservation['product_id'],
            'quantity': reservation['quantity'],
            'order_id': reservation['order_id']
        })
        
        return {
            'product': updated_product,
            'reservation': updated_reservation
        }
    
    def get_product_stock(self, product_id: int) -> Dict[str, Any]:
        product = self._product_repo.find_by_id(product_id)
        if not product:
            raise NotFoundError(f"Товар с ID {product_id} не найден")
        
        available = product['quantity'] - product.get('reserved_quantity', 0)
        is_low_stock = available <= product.get('min_stock', 0)
        
        return {
            'product': product,
            'available': available,
            'total': product['quantity'],
            'reserved': product.get('reserved_quantity', 0),
            'is_low_stock': is_low_stock,
            'need_reorder': available <= 0
        }
    
    def get_low_stock_products(self, threshold: Optional[int] = None) -> List[Dict[str, Any]]:
        if threshold is None:
            threshold = 5
        
        products = self._product_repo.find_low_stock(threshold)
        
        result = []
        for product in products:
            available = product['quantity'] - product.get('reserved_quantity', 0)
            result.append({
                **product,
                'available': available,
                'need_reorder': available <= 0
            })
        return result