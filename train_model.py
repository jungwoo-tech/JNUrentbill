"""rrealdata.xlsx로 신경망 모델을 학습하고 평가/중요도 정보를 저장합니다.

실행: python train_model.py
"""
import hashlib
import json
from datetime import datetime, timezone
from numbers import Real
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import TransformedTargetRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler

from model_utils import ARTIFACT_DIR, BASE_DIR, FEATURES, IMPORTANCE_GROUPS

DATA_PATH = BASE_DIR / "data" / "rrealdata.xlsx"
TARGET = "월세"  # 사용자 설명에 따라 월세비용 + 관리비, 단위: 만 원
SEED = 42


def grouped_permutation_importance(model, X_test, y_test, *, repeats=10):
    """MAE 증가량으로 측정. '방향' 원-핫 3열은 한꺼번에 섞습니다."""
    rng = np.random.default_rng(SEED)
    base_mae = mean_absolute_error(y_test, model.predict(X_test))
    results = []
    for group_name, group_columns in IMPORTANCE_GROUPS.items():
        indices = [FEATURES.index(name) for name in group_columns]
        increases = []
        for _ in range(repeats):
            shuffled = X_test.copy()
            permutation = rng.permutation(len(X_test))
            shuffled[:, indices] = X_test[permutation][:, indices]
            new_mae = mean_absolute_error(y_test, model.predict(shuffled))
            increases.append(float(new_mae - base_mae))
        results.append({
            "name": group_name,
            "mae_increase_mean": round(float(np.mean(increases)), 4),
            "mae_increase_std": round(float(np.std(increases)), 4),
        })
    return sorted(results, key=lambda x: x["mae_increase_mean"], reverse=True)


def main():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"데이터 파일이 없습니다: {DATA_PATH}")

    df = pd.read_excel(DATA_PATH, dtype=object)
    columns = [
        TARGET, *FEATURES[:7], "주택종류명일반원룸", *FEATURES[7:],
    ]
    if df.columns.tolist() != columns:
        raise ValueError(f"원본 열 이름과 순서를 확인해 주세요. 실제 열: {df.columns.tolist()}")

    original_rows = len(df)
    missing_by_column = {col: int(df[col].isna().sum()) for col in columns}
    # 문자열로 저장된 숫자와 Excel의 논리값도 자료형 오류로 처리합니다.
    invalid_types = [
        col for col in columns
        if not df[col].dropna().map(
            lambda value: isinstance(value, Real) and not isinstance(value, (bool, np.bool_))
        ).all()
    ]
    if invalid_types:
        raise ValueError(f"숫자 자료형이어야 하는 열에 다른 값이 있습니다: {invalid_types}")

    duplicate_rows = int(df.duplicated().sum())
    df = df.drop_duplicates().copy()
    missing_rows = int(df.isna().any(axis=1).sum())
    df = df.dropna().infer_objects().reset_index(drop=True)

    integer_columns = ["방_층", "건물_층", "연식"]
    directions = FEATURES[7:10]
    binary_columns = ["주택종류명일반원룸", *FEATURES[7:]]
    invalid = (
        ~np.isfinite(df.to_numpy(dtype=float)).all(axis=1)
        | (df[TARGET] <= 0)
        | (df["방_층"] < 1)
        | (df["방_층"] > df["건물_층"])
        | (df[["보증금", "연식", "대학교와의_거리"]] < 0).any(axis=1)
        | (df["전용면적"] <= 0)
        | (df[integer_columns] % 1 != 0).any(axis=1)
        | ~df["방개수"].isin([1, 2])
        | ~df[binary_columns].isin([0, 1]).all(axis=1)
        | (df[directions].sum(axis=1) > 1)
    )
    invalid_rows = int(invalid.sum())
    if invalid_rows:
        raise ValueError(f"비정상값이 있는 행 {invalid_rows}개를 발견했습니다. 원본을 확인해 주세요.")

    audit = {
        "original_rows": original_rows,
        "duplicate_rows_removed": duplicate_rows,
        "missing_rows_removed_after_deduplication": missing_rows,
        "missing_cells_by_column": missing_by_column,
        "invalid_rows": invalid_rows,
        "observed_ranges": {col: [float(df[col].min()), float(df[col].max())] for col in columns},
    }
    dropped = original_rows - len(df)

    if len(df) < 30:
        raise ValueError("학습 가능한 데이터가 너무 적습니다.")

    X = df[FEATURES].to_numpy(dtype=float)
    y = df[TARGET].to_numpy(dtype=float)

    # 학습/평가 분할을 먼저 진행하고 정규화는 학습 데이터로만 fit합니다.
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=SEED
    )

    # R의 신경망과 같은 MLP 계열의 Python 구현. 은닉층 1개, 노드 6개.
    # 학습용 데이터 크기가 작은 편이라 lbfgs 최적화기를 사용합니다.
    neural_network = MLPRegressor(
        hidden_layer_sizes=(6,),
        activation="relu",
        solver="lbfgs",
        alpha=0.1,
        max_iter=1500,
        random_state=SEED,
    )
    model = TransformedTargetRegressor(
        regressor=Pipeline([
            ("scale_inputs", MinMaxScaler()),
            ("neural_network", neural_network),
        ]),
        transformer=MinMaxScaler(),  # 결과도 학습용 월세 기준으로 정규화/역변환
    )
    model.fit(X_train, y_train)
    predicted = model.predict(X_test)

    metrics = {
        "MAE": round(float(mean_absolute_error(y_test, predicted)), 3),
        "RMSE": round(float(np.sqrt(mean_squared_error(y_test, predicted))), 3),
        "R2": round(float(r2_score(y_test, predicted)), 3),
    }
    importance = grouped_permutation_importance(model, X_test, y_test)

    train = pd.DataFrame(X_train, columns=FEATURES)
    medians = train.median()
    # 함께 사용할 예시 조건은 관측값에 가깝고 층수 규칙을 만족하도록 만듭니다.
    defaults = {
        "room_type": "원룸" if medians["방개수"] < 1.5 else "투룸",
        "deposit": float(medians["보증금"]),
        "area": float(medians["전용면적"]),
        "age": int(medians["연식"]),
        "floor": int(medians["방_층"]),
        "building_floors": int(medians["건물_층"]),
        "distance": float(medians["대학교와의_거리"]),
        "direction": "남향",
        "elevator": bool(medians["엘리베이터_유무1"] >= 0.5),
    }
    meta = {
        "source_file": DATA_PATH.name,
        "target": TARGET,
        "target_description": "월세비용 + 관리비",
        "unit": "만원",
        "sample_count": int(len(df)),
        "removed_rows": int(dropped),
        "train_count": int(len(X_train)),
        "test_count": int(len(X_test)),
        "model_type": "MLPRegressor (1 hidden layer, 6 units)",
        "features": FEATURES,
        "ranges": {
            col: [float(train[col].min()), float(train[col].max())] for col in FEATURES
        },
        "defaults": defaults,
        "data_audit": audit,
        "scikit_learn_version": sklearn.__version__,
        "metrics": metrics,
        "importance": importance,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=ARTIFACT_DIR) as temporary_dir:
        staging = Path(temporary_dir)
        model_path = staging / "rent_model.joblib"
        metadata_path = staging / "metadata.json"
        joblib.dump(model, model_path)
        meta["model_sha256"] = hashlib.sha256(model_path.read_bytes()).hexdigest()
        metadata_path.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        model_path.replace(ARTIFACT_DIR / model_path.name)
        metadata_path.replace(ARTIFACT_DIR / metadata_path.name)

    print("=" * 54)
    print("신경망 월세 예측 모델 학습 완료")
    print(f"원본 데이터: {original_rows}행 → 사용: {len(df)}행 (제외 {dropped}행)")
    print(f"완전 중복 제거: {duplicate_rows}행, 결측 제거: {missing_rows}행, 비정상값: {invalid_rows}행")
    print(f"타깃: {TARGET} (월세비용 + 관리비, 만 원)")
    print("정제 후 열별 범위:", json.dumps(audit["observed_ranges"], ensure_ascii=False))
    print(f"학습/평가: {len(X_train)} / {len(X_test)}행")
    print("평가 데이터 기준:")
    print(f" MAE = {metrics['MAE']:.3f}만원")
    print(f" RMSE = {metrics['RMSE']:.3f}만원")
    print(f" R² = {metrics['R2']:.3f}")
    print(f"모델: {ARTIFACT_DIR / 'rent_model.joblib'}")
    print(f"분석: {ARTIFACT_DIR / 'metadata.json'}")
    print("=" * 54)


if __name__ == "__main__":
    main()
