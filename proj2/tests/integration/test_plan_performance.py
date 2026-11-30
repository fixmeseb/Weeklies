"""Performance regression coverage for generating a full week of meals."""

from datetime import date, timedelta
from time import perf_counter

from proj2.meal_budget import plan_entries
from proj2.seed import CYPRESS_PASSWORD, seed_database


def test_plan_21_meals_within_five_seconds(app, client, monkeypatch, tmp_path):
    database = tmp_path / "meal-plan.db"
    seed_database(database)
    monkeypatch.setitem(app.config, "DATABASE", str(database))
    login = client.post(
        "/login", data={"email": "testuser@example.com", "password": CYPRESS_PASSWORD}
    )
    assert login.status_code in (302, 303)

    # Start after the demo account's preplanned meals and orders.
    first_day = date.today() + timedelta(days=7)
    days = [(first_day + timedelta(days=i)).isoformat() for i in range(7)]
    meals = [1, 2, 3]
    request_data = {"start_date": days[0], "number_of_days": len(days), "meal_numbers": meals}

    started = perf_counter()
    response = client.post("/menu/generate", json=request_data)
    elapsed = perf_counter() - started

    result = response.get_json()
    assert response.status_code == 200, result
    assert result["ok"] is True
    planned_slots = [
        (day, meal) for day, _, meal in plan_entries(result["generated_menu"]) if day >= days[0]
    ]
    assert sorted(planned_slots) == [(day, meal) for day in days for meal in meals]
    timing = f"Planned {len(planned_slots)} meals in {elapsed:.3f}s (limit 5.000s)"
    assert elapsed <= 5.0, timing
    print(timing)
