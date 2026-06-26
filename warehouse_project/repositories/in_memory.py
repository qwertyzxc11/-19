# repositories/in_memory.py
from typing import Dict, List, Optional, Any
from datetime import date, datetime
import threading
from .interfaces import (
    ProductRepository, SupplierRepository, 
    StockMovementRepository, ReservationRepository
)


class InMemoryProductRepository(ProductRepository):
    def __init__(self):
        self._products: Dict[int, Dict[str, Any]] = {}
        self._counter = 0
        self._lock = threading.Lock()
    
    def save(self, product: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._counter += 1
            product_copy = product.copy()
            product_copy['id'] = self._counter
            product_copy.setdefault('reserved_quantity', 0)
            product_copy.setdefault('min_stock', 0)
            self._products[self._counter] = product_copy
            return product_copy
    
    def find_by_id(self, product_id: int) -> Optional[Dict[str, Any]]:
        return self._products.get(product_id)
    
    def find_by_sku(self, sku: str) -> Optional[Dict[str, Any]]:
        for product in self._products.values():
            if product.get('sku') == sku:
                return product
        return None
    
    def find_all(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        result = list(self._products.values())
        if filters:
            for key, value in filters.items():
                result = [p for p in result if p.get(key) == value]
        return result
    
    def find_low_stock(self, threshold: int) -> List[Dict[str, Any]]:
        return [
            p for p in self._products.values()
            if p.get('quantity', 0) - p.get('reserved_quantity', 0) <= threshold
        ]
    
    def update(self, product_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if product_id not in self._products:
            return None
        with self._lock:
            self._products[product_id].update(data)
            return self._products[product_id]
    
    def update_quantity(self, product_id: int, quantity_change: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            product = self._products.get(product_id)
            if not product:
                return None
            new_quantity = product['quantity'] + quantity_change
            if new_quantity < 0:
                raise ValueError(f"Недостаточно товара. Доступно: {product['quantity']}")
            product['quantity'] = new_quantity
            return product
    
    def update_reserved(self, product_id: int, reserved_change: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            product = self._products.get(product_id)
            if not product:
                return None
            new_reserved = product.get('reserved_quantity', 0) + reserved_change
            if new_reserved < 0:
                raise ValueError("Нельзя снять больше резерва, чем есть")
            if new_reserved > product['quantity']:
                raise ValueError("Резерв не может превышать доступное количество")
            product['reserved_quantity'] = new_reserved
            return product


class InMemorySupplierRepository(SupplierRepository):
    def __init__(self):
        self._suppliers: Dict[int, Dict[str, Any]] = {}
        self._counter = 0
        self._lock = threading.Lock()
    
    def save(self, supplier: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._counter += 1
            supplier_copy = supplier.copy()
            supplier_copy['id'] = self._counter
            self._suppliers[self._counter] = supplier_copy
            return supplier_copy
    
    def find_by_id(self, supplier_id: int) -> Optional[Dict[str, Any]]:
        return self._suppliers.get(supplier_id)
    
    def find_all(self) -> List[Dict[str, Any]]:
        return list(self._suppliers.values())
    
    def update(self, supplier_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if supplier_id not in self._suppliers:
            return None
        with self._lock:
            self._suppliers[supplier_id].update(data)
            return self._suppliers[supplier_id]


class InMemoryStockMovementRepository(StockMovementRepository):
    def __init__(self):
        self._movements: Dict[int, Dict[str, Any]] = {}
        self._counter = 0
        self._lock = threading.Lock()
    
    def save(self, movement: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._counter += 1
            movement_copy = movement.copy()
            movement_copy['id'] = self._counter
            movement_copy['timestamp'] = datetime.now()
            self._movements[self._counter] = movement_copy
            return movement_copy
    
    def find_by_product(self, product_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        result = [
            m for m in self._movements.values()
            if m.get('product_id') == product_id
        ]
        result.sort(key=lambda x: x.get('timestamp', datetime.min), reverse=True)
        return result[:limit]
    
    def find_by_date_range(self, start_date: date, end_date: date) -> List[Dict[str, Any]]:
        return [
            m for m in self._movements.values()
            if start_date <= m.get('timestamp', datetime.now()).date() <= end_date
        ]
    
    def find_all(self) -> List[Dict[str, Any]]:
        return list(self._movements.values())


class InMemoryReservationRepository(ReservationRepository):
    def __init__(self):
        self._reservations: Dict[int, Dict[str, Any]] = {}
        self._counter = 0
        self._lock = threading.Lock()
    
    def save(self, reservation: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._counter += 1
            reservation_copy = reservation.copy()
            reservation_copy['id'] = self._counter
            reservation_copy.setdefault('status', 'active')
            self._reservations[self._counter] = reservation_copy
            return reservation_copy
    
    def find_by_id(self, reservation_id: int) -> Optional[Dict[str, Any]]:
        return self._reservations.get(reservation_id)
    
    def find_by_order(self, order_id: str) -> List[Dict[str, Any]]:
        return [
            r for r in self._reservations.values()
            if r.get('order_id') == order_id
        ]
    
    def find_active_by_product(self, product_id: int) -> List[Dict[str, Any]]:
        return [
            r for r in self._reservations.values()
            if r.get('product_id') == product_id and r.get('status') == 'active'
        ]
    
    def update_status(self, reservation_id: int, status: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            reservation = self._reservations.get(reservation_id)
            if not reservation:
                return None
            reservation['status'] = status
            return reservation
    
    def delete(self, reservation_id: int) -> bool:
        if reservation_id in self._reservations:
            with self._lock:
                del self._reservations[reservation_id]
            return True
        return False