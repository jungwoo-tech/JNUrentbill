"""학습/서비스에서 공통으로 사용하는 입력 변수 정의와 변환 로직."""
from pathlib import Path

import joblib
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
ARTIFACT_DIR = BASE_DIR / "artifacts"

# 업로드된 rrealdata.xlsx의 원본 순서를 유지합니다.
# '월세'는 예측 대상이라 제외하고, '주택종류명일반원룸'은
# 원룸/투룸을 뜻하지 않으므로 이번 서비스에서는 제외합니다.
FEATURES = [
    "방_층",
    "건물_층",
    "보증금",
    "전용면적",
    "방개수",
    "연식",
    "대학교와의_거리",
    "방향남동향",
    "방향남서향",
    "방향남향",
    "엘리베이터_유무1",
]

# 순열 중요도를 사용자가 이해하기 쉬운 9개 입력 항목 기준으로 계산합니다.
IMPORTANCE_GROUPS = {
    "거주 층수": ["방_층"],
    "건물 전체 층수": ["건물_층"],
    "보증금": ["보증금"],
    "전용면적": ["전용면적"],
    "주거 형태(방 개수)": ["방개수"],
    "건물 연식": ["연식"],
    "대학교와의 거리": ["대학교와의_거리"],
    "집 방향": ["방향남동향", "방향남서향", "방향남향"],
    "엘리베이터 유무": ["엘리베이터_유무1"],
}

DIRECTIONS = ("남향", "남동향", "남서향", "기타 방향")


def make_input_row(
    room_type: str,
    deposit: float,
    area: float,
    age: int,
    floor: int,
    building_floors: int,
    distance: float,
    direction: str,
    elevator: bool,
) -> np.ndarray:
    """서비스 입력 9개를 학습 데이터와 동일한 순서의 (1, 11) 배열로 변환."""
    if room_type not in ("원룸", "투룸"):
        raise ValueError("주거 형태는 원룸 또는 투룸이어야 합니다.")
    if direction not in DIRECTIONS:
        raise ValueError("지원하지 않는 방향입니다.")
    if not 1 <= floor <= building_floors:
        raise ValueError("거주 층수는 1층 이상, 건물 전체 층수 이하여야 합니다.")
    if deposit < 0 or area <= 0 or age < 0 or distance < 0:
        raise ValueError("보증금·면적·연식·거리 입력값을 확인해 주세요.")

    values = {
        "방_층": floor,
        "건물_층": building_floors,
        "보증금": deposit,
        "전용면적": area,
        "방개수": 1 if room_type == "원룸" else 2,
        "연식": age,
        "대학교와의_거리": distance,
        "방향남동향": int(direction == "남동향"),
        "방향남서향": int(direction == "남서향"),
        "방향남향": int(direction == "남향"),
        "엘리베이터_유무1": int(elevator),
    }
    return np.array([[values[k] for k in FEATURES]], dtype=float)


def predict_monthly_cost(model, **user_inputs) -> float:
    """월세비용+관리비 (단위: 만 원)."""
    row = make_input_row(**user_inputs)
    return float(model.predict(row)[0])


def load_model():
    """프로젝트에서 직접 학습해 저장한 모델만 읽어야 합니다."""
    model_file = ARTIFACT_DIR / "rent_model.joblib"
    if not model_file.exists():
        raise FileNotFoundError("모델 파일이 없습니다. python train_model.py를 먼저 실행해 주세요.")
    return joblib.load(model_file)
