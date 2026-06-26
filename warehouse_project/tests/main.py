# main.py
import logging
from repositories.in_memory import (
    InMemoryProductRepository,
    InMemorySupplierRepository,
    InMemoryStockMovementRepository,
    InMemoryReservationRepository
)
from services.warehouse_service import WarehouseService, EventPublisher


def main():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    print("=" * 60)
    print("СКЛАДСКАЯ СИСТЕМА - ДЕМОНСТРАЦИЯ РАБОТЫ")
    print("=" * 60)

    product_repo = InMemoryProductRepository()
    supplier_repo = InMemorySupplierRepository()
    movement_repo = InMemoryStockMovementRepository()
    reservation_repo = InMemoryReservationRepository()

    service = WarehouseService(
        product_repo=product_repo,
        supplier_repo=supplier_repo,
        movement_repo=movement_repo,
        reservation_repo=reservation_repo,
        event_publisher=EventPublisher(enabled=True)
    )

    print("\n1. ДОБАВЛЕНИЕ ТОВАРА")
    print("-" * 40)
    product = service.add_product(
        name="Ноутбук ASUS ROG",
        sku="NB-ASUS-001",
        category="Электроника",
        price=150000.0,
        quantity=10,
        min_stock=3,
        description="Игровой ноутбук"
    )
    print(f"✓ Добавлен товар: {product['name']} (ID: {product['id']})")
    print(f"  Артикул: {product['sku']}, Цена: {product['price']} руб.")
    print(f"  Количество: {product['quantity']} шт., Мин. остаток: {product['min_stock']}")

    print("\n2. ДОБАВЛЕНИЕ ПОСТАВЩИКА")
    print("-" * 40)
    supplier = supplier_repo.save({
        'name': 'ООО "Компьютерные технологии"',
        'contact_info': 'г. Москва, ул. Техническая, 15'
    })
    print(f"✓ Добавлен поставщик: {supplier['name']} (ID: {supplier['id']})")

    print("\n3. ПОСТУПЛЕНИЕ ТОВАРА")
    print("-" * 40)
    receipt = service.receive_goods(
        product_id=product['id'],
        quantity=20,
        supplier_id=supplier['id'],
        document_number="INV-2026-001"
    )
    print(f"✓ Поступление: {receipt['movement']['document_number']}")
    print(f"  Количество: 20 шт.")
    print(f"  Текущий остаток: {receipt['product']['quantity']} шт.")

    print("\n4. РЕЗЕРВИРОВАНИЕ ТОВАРА")
    print("-" * 40)
    reservation = service.reserve_product(
        product_id=product['id'],
        quantity=5,
        order_id="ORD-2026-001"
    )
    print(f"✓ Зарезервировано: {reservation['reservation']['quantity']} шт.")
    print(f"  Заказ: {reservation['reservation']['order_id']}")
    print(f"  Доступно: {reservation['product']['quantity'] - reservation['product']['reserved_quantity']} шт.")

    print("\n5. ОТГРУЗКА ТОВАРА")
    print("-" * 40)
    shipment = service.ship_goods(
        product_id=product['id'],
        quantity=3,
        order_id="ORD-2026-001"
    )
    print(f"✓ Отгружено: 3 шт.")
    print(f"  Текущий остаток: {shipment['product']['quantity']} шт.")
    print(f"  Резерв: {shipment['product']['reserved_quantity']} шт.")

    print("\n6. ПРОВЕРКА СОСТОЯНИЯ ТОВАРА")
    print("-" * 40)
    stock = service.get_product_stock(product['id'])
    print(f"Товар: {stock['product']['name']}")
    print(f"  Всего: {stock['total']} шт.")
    print(f"  Зарезервировано: {stock['reserved']} шт.")
    print(f"  Доступно: {stock['available']} шт.")
    print(f"  Низкий остаток: {'Да' if stock['is_low_stock'] else 'Нет'}")
    print(f"  Требуется заказ: {'Да' if stock['need_reorder'] else 'Нет'}")

    print("\n" + "=" * 60)
    print("ДЕМОНСТРАЦИЯ ЗАВЕРШЕНА")
    print("=" * 60)


if __name__ == "__main__":
    main()