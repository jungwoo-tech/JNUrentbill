"""HTTP 요청과 응답에서 사용하는 입력 및 출력 형식."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StrictBool, StrictInt, model_validator


class HousingConditions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    room_type: Literal["원룸", "투룸"]
    deposit: FiniteFloat = Field(ge=0)
    area: FiniteFloat = Field(gt=0)
    age: StrictInt = Field(ge=0)
    floor: StrictInt = Field(ge=1)
    building_floors: StrictInt = Field(ge=1)
    distance: FiniteFloat = Field(ge=0)
    direction: Literal["남향", "남동향", "남서향", "기타 방향"]
    elevator: StrictBool

    @model_validator(mode="after")
    def check_floors(self):
        if self.floor > self.building_floors:
            raise ValueError("거주 층수는 건물 전체 층수 이하여야 합니다.")
        return self


class DepositCurveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    conditions: HousingConditions
    min_deposit: FiniteFloat | None = Field(default=None, ge=0)
    max_deposit: FiniteFloat | None = Field(default=None, ge=0)
    points: StrictInt = Field(default=101, ge=2, le=201)


class Prediction(BaseModel):
    predicted_monthly_cost: float
    unit: Literal["만원"] = "만원"
    includes_management_fee: Literal[True] = True


class DepositPoint(Prediction):
    deposit: float


class DepositCurve(BaseModel):
    points: list[DepositPoint]
