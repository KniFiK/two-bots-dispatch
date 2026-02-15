from dataclasses import dataclass

from core.config import get_settings


@dataclass(slots=True)
class TariffResult:
    min_rate: int
    service_fee_per_hour: int
    worker_rate: int
    total_client_price: int


def is_small_order(people_count: int, hours: int) -> bool:
    return people_count in {1, 2} and hours in {2, 3}


def calculate_rates(people_count: int, hours: int, client_rate: int) -> TariffResult:
    settings = get_settings()
    small = is_small_order(people_count, hours)
    min_rate = settings.min_rate_small if small else settings.min_rate_large
    fee = settings.service_fee_small if small else settings.service_fee_large
    if client_rate < min_rate:
        raise ValueError(f"Минимальная ставка для этой заявки: {min_rate} ₽")
    worker_rate = client_rate - fee
    if worker_rate <= 0:
        raise ValueError("Ошибка тарифа: ставка исполнителю должна быть положительной")
    return TariffResult(
        min_rate=min_rate,
        service_fee_per_hour=fee,
        worker_rate=worker_rate,
        total_client_price=client_rate * hours * people_count,
    )
