"""재학습한 산출물과 FastAPI 공개 경로를 테스트합니다."""
import json
import shutil

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.predictor import RentPredictor
from model_utils import ARTIFACT_DIR, make_input_row

CONDITIONS = {
    "room_type": "원룸", "deposit": 200, "area": 22, "age": 13,
    "floor": 2, "building_floors": 4, "distance": 1200, "direction": "남향",
    "elevator": False,
}


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as running:
        yield running


@pytest.mark.parametrize("room_type,rooms,elevator", [("원룸", 1, False), ("투룸", 2, True)])
@pytest.mark.parametrize("direction,bits", [
    ("남향", [0, 0, 1]), ("남동향", [1, 0, 0]), ("남서향", [0, 1, 0]),
    ("기타 방향", [0, 0, 0]),
])
def test_feature_encoding(room_type, rooms, elevator, direction, bits):
    conditions = {**CONDITIONS, "room_type": room_type, "elevator": elevator, "direction": direction}
    expected = [[2, 4, 200, 22, rooms, 13, 1200, *bits, int(elevator)]]
    np.testing.assert_array_equal(make_input_row(**conditions), expected)


def test_model_info_and_prediction(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert '<html lang="ko">' in client.get("/").text
    assert client.get("/assets/vendor/react.production.min.js").status_code == 200

    info = client.get("/api/model-info").json()
    assert info["unit"] == "만원"
    assert info["includes_management_fee"] is True
    assert info["sample_count"] == info["train_count"] + info["test_count"]
    assert len(info["importance"]) == 9
    ranking = [item["mae_increase_mean"] for item in info["importance"]]
    assert ranking == sorted(ranking, reverse=True)
    assert client.post("/api/predict", json=info["defaults"]).status_code == 200

    response = client.post("/api/predict", json=CONDITIONS)
    assert response.status_code == 200
    result = response.json()
    assert result["unit"] == "만원"
    assert result["includes_management_fee"] is True

    # 입력 및 타깃 스케일러를 직접 적용한 값이 API의 만 원 예측값과 같아야 합니다.
    model = main.app.state.predictor.model
    pipeline = model.regressor_
    scaled = pipeline["scale_inputs"].transform(make_input_row(**CONDITIONS))
    target = pipeline["neural_network"].predict(scaled)
    cost = model.transformer_.inverse_transform(target.reshape(-1, 1))[0, 0]
    assert result["predicted_monthly_cost"] == pytest.approx(cost)
    assert result["predicted_monthly_cost"] > 0


def test_deposit_curve_holds_every_other_feature_constant(client):
    bounds = client.get("/api/model-info").json()["input_ranges"]["deposit"]
    response = client.post("/api/deposit-curve", json={"conditions": CONDITIONS, "points": 7})
    assert response.status_code == 200
    points = response.json()["points"]
    assert [points[0]["deposit"], points[-1]["deposit"]] == bounds
    assert CONDITIONS["deposit"] in [point["deposit"] for point in points]

    for point in points:
        conditions = {**CONDITIONS, "deposit": point["deposit"]}
        expected = client.post("/api/predict", json=conditions).json()["predicted_monthly_cost"]
        assert point["predicted_monthly_cost"] == pytest.approx(expected)

    requested = {"conditions": CONDITIONS, "min_deposit": 100, "max_deposit": 300, "points": 3}
    limited = client.post("/api/deposit-curve", json=requested)
    assert [point["deposit"] for point in limited.json()["points"]] == [100, 200, 300]
    assert client.post("/api/deposit-curve", json={**requested, "max_deposit": bounds[1] + 1}).status_code == 422
    assert client.post("/api/deposit-curve", json={**requested, "min_deposit": 400}).status_code == 422
    assert client.post("/api/deposit-curve", json={**requested, "points": 202}).status_code == 422


@pytest.mark.parametrize("changes", [
    {"floor": 5}, {"floor": 1.5}, {"area": -1}, {"area": ""}, {"area": 1000},
    {"age": None}, {"direction": "동향"}, {"room_type": "쓰리룸"},
    {"elevator": "false"}, {"monthly_cost": 30}, {"deposit": 1001}, {"deposit": True},
])
def test_invalid_request(client, changes):
    response = client.post("/api/predict", json={**CONDITIONS, **changes})
    assert response.status_code == 422
    assert response.json()["detail"]


def test_missing_field_and_nonfinite_json(client):
    conditions = dict(CONDITIONS)
    conditions.pop("area")
    assert client.post("/api/predict", json=conditions).status_code == 422
    content = json.dumps({**CONDITIONS, "area": float("nan")})
    response = client.post("/api/predict", content=content, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "area"


@pytest.mark.parametrize("bad_value", [-10.0, float("inf")])
def test_bad_prediction_returns_error(client, monkeypatch, bad_value):
    monkeypatch.setattr(main.app.state.predictor.model, "predict", lambda rows: np.full(len(rows), bad_value))
    response = client.post("/api/predict", json=CONDITIONS)
    assert response.status_code == 422
    assert "계산할 수 없습니다" in response.json()["detail"]


def test_serving_and_restart_without_excel(tmp_path, monkeypatch):
    for name in ["rent_model.joblib", "metadata.json"]:
        shutil.copyfile(ARTIFACT_DIR / name, tmp_path / name)
    monkeypatch.setattr(main, "RentPredictor", lambda: RentPredictor(tmp_path))

    before = {file.name: file.stat().st_mtime_ns for file in tmp_path.iterdir()}
    results = []
    for _ in range(2):
        with TestClient(main.app) as server:
            results.append(server.post("/api/predict", json=CONDITIONS).json())
            assert server.get("/api/health").status_code == 200
    assert results[0]["predicted_monthly_cost"] == results[1]["predicted_monthly_cost"]
    assert {file.name: file.stat().st_mtime_ns for file in tmp_path.iterdir()} == before


def test_missing_and_mismatched_artifacts(tmp_path):
    with pytest.raises(RuntimeError, match="모델 산출물"):
        RentPredictor(tmp_path)

    shutil.copyfile(ARTIFACT_DIR / "metadata.json", tmp_path / "metadata.json")
    (tmp_path / "rent_model.joblib").write_bytes(b"invalid")
    with pytest.raises(RuntimeError, match="모델 산출물"):
        RentPredictor(tmp_path)
