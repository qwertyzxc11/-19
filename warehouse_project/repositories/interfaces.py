# repositories/interfaces.py
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from datetime import date


class ProductRepository(ABC):
    @abstractmethod
    def save(self, product: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def find_by_id(self, product_id: int) -> Optional[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def find_by_sku(self, sku: str) -> Optional[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def find_all(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def find_low_stock(self, threshold: int) -> List[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def update(self, product_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def update_quantity(self, product_id: int, quantity_change: int) -> Optional[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def update_reserved(self, product_id: int, reserved_change: int) -> Optional[Dict[str, Any]]:
        pass


class SupplierRepository(ABC):
    @abstractmethod
    def save(self, supplier: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def find_by_id(self, supplier_id: int) -> Optional[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def find_all(self) -> List[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def update(self, supplier_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        pass


class StockMovementRepository(ABC):
    @abstractmethod
    def save(self, movement: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def find_by_product(self, product_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def find_by_date_range(self, start_date: date, end_date: date) -> List[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def find_all(self) -> List[Dict[str, Any]]:
        pass


class ReservationRepository(ABC):
    @abstractmethod
    def save(self, reservation: Dict[str, Any]) -> Dict[str, Any]:
        pass
    
    @abstractmethod
    def find_by_id(self, reservation_id: int) -> Optional[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def find_by_order(self, order_id: str) -> List[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def find_active_by_product(self, product_id: int) -> List[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def update_status(self, reservation_id: int, status: str) -> Optional[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def delete(self, reservation_id: int) -> bool:
        pass