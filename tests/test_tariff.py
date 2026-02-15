from core.services.tariff import calculate_rates


def test_small_order_tariff_min():
    t = calculate_rates(1, 2, 500)
    assert t.service_fee_per_hour == 100
    assert t.worker_rate == 400
    assert t.total_client_price == 1000


def test_large_order_tariff_min():
    t = calculate_rates(5, 6, 400)
    assert t.service_fee_per_hour == 80
    assert t.worker_rate == 320
    assert t.total_client_price == 12000
