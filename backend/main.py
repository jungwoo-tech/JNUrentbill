"""FastAPI 진입점. API와 React 정적 파일을 같은 주소에서 제공합니다."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from model_utils import BASE_DIR

from .predictor import RentPredictor
from .schemas import DepositCurve, DepositCurveRequest, HousingConditions, Prediction

FRONTEND = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.predictor = RentPredictor()
    yield


app = FastAPI(title="대학가 월세 예측 API", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    # 원본 입력값을 오류 응답에 넣지 않아 NaN 등도 JSON 오류로 응답합니다.
    errors = [{"field": ".".join(map(str, item["loc"][1:])), "message": item["msg"]}
              for item in exc.errors()]
    return JSONResponse(
        status_code=422,
        content={"detail": "입력값을 확인해 주세요.", "errors": errors},
    )


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(FRONTEND / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/model-info")
def model_info(request: Request):
    return request.app.state.predictor.model_info()


@app.post("/api/predict", response_model=Prediction)
def predict(conditions: HousingConditions, request: Request):
    try:
        return request.app.state.predictor.predict(conditions)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/deposit-curve", response_model=DepositCurve)
def deposit_curve(curve: DepositCurveRequest, request: Request):
    try:
        return request.app.state.predictor.deposit_curve(curve)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
