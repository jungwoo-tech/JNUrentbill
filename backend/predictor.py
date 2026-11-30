"""검증된 학습 산출물을 읽고 예측과 보증금 곡선을 계산합니다."""
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np

from model_utils import ARTIFACT_DIR, FEATURES, make_input_row

from .schemas import DepositCurve, DepositCurveRequest, DepositPoint, HousingConditions, Prediction

NUMERIC_FIELDS = {
    "deposit": "보증금",
    "area": "전용면적",
    "age": "연식",
    "floor": "방_층",
    "building_floors": "건물_층",
    "distance": "대학교와의_거리",
}


class PredictionError(ValueError):
    """모델이 사용자에게 표시할 수 없는 값을 반환했습니다."""


class RentPredictor:
    def __init__(self, artifact_dir: Path = ARTIFACT_DIR):
        try:
            self.metadata = json.loads((artifact_dir / "metadata.json").read_text(encoding="utf-8"))
            model_file = artifact_dir / "rent_model.joblib"
            with model_file.open("rb") as source:
                if (
                    self.metadata["features"] != FEATURES
                    or hashlib.file_digest(source, "sha256").hexdigest() != self.metadata["model_sha256"]
                ):
                    raise ValueError("모델과 메타데이터가 일치하지 않습니다.")
                source.seek(0)
                # 프로젝트에서 학습하고 배포한 로컬 파일만 역직렬화합니다.
                self.model = joblib.load(source)
        except Exception as exc:
            raise RuntimeError(
                "모델 산출물을 읽을 수 없습니다. artifacts 폴더를 확인하거나 train_model.py를 실행하세요."
            ) from exc
        self.bounds = {field: self.metadata["ranges"][column] for field, column in NUMERIC_FIELDS.items()}

    def model_info(self):
        public_keys = (
            "unit", "target_description", "model_type", "metrics", "importance",
            "sample_count", "train_count", "test_count",
        )
        return {
            **{key: self.metadata[key] for key in public_keys},
            "includes_management_fee": True,
            "input_ranges": self.bounds,
            "defaults": self.metadata["defaults"],
        }

    def validate_conditions(self, conditions: HousingConditions):
        for field, (minimum, maximum) in self.bounds.items():
            if not minimum <= getattr(conditions, field) <= maximum:
                raise ValueError(f"{NUMERIC_FIELDS[field]} 허용 범위는 {minimum:g}~{maximum:g}입니다.")

    def estimate(self, rows):
        values = self.model.predict(rows)
        if not np.isfinite(values).all() or (values < 0).any():
            raise PredictionError("이 조건의 예측값을 계산할 수 없습니다. 조건을 바꿔 주세요.")
        return values

    def predict(self, conditions: HousingConditions) -> Prediction:
        self.validate_conditions(conditions)
        row = make_input_row(**conditions.model_dump())
        return Prediction(predicted_monthly_cost=float(self.estimate(row)[0]))

    def deposit_curve(self, request: DepositCurveRequest) -> DepositCurve:
        self.validate_conditions(request.conditions)
        minimum, maximum = self.bounds["deposit"]
        start = minimum if request.min_deposit is None else request.min_deposit
        end = maximum if request.max_deposit is None else request.max_deposit
        if not minimum <= start <= end <= maximum:
            raise ValueError(f"보증금 그래프 범위는 {minimum:g}~{maximum:g}만 원 안에서 지정해 주세요.")

        deposits = np.linspace(start, end, request.points)
        selected = request.conditions.deposit
        if start <= selected <= end:
            deposits = np.append(deposits, selected)
        deposits = np.unique(deposits)
        row = make_input_row(**request.conditions.model_dump())
        rows = np.repeat(row, len(deposits), axis=0)
        rows[:, FEATURES.index("보증금")] = deposits
        values = self.estimate(rows)
        return DepositCurve(points=[
            DepositPoint(deposit=float(deposit), predicted_monthly_cost=float(value))
            for deposit, value in zip(deposits, values, strict=True)
        ])
