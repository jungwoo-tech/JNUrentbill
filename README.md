# 대학가 월세 예측

과거 대학가 매물 자료로 학습한 MLP가 **월세비용과 관리비의 합계**를 만 원 단위로 예측합니다. 9가지 주거 조건을 입력하면 월 주거비, 보증금별 예측 변화, 테스트 데이터 기준 변수 중요도를 볼 수 있습니다.

React 18.3.1과 FastAPI를 사용합니다. FastAPI 한 곳에서 화면, React 파일, API를 제공하므로 Python 환경만으로 실행할 수 있습니다. 화면이 실행 중에 요청하는 파일은 모두 이 프로젝트에 있습니다.

## Windows와 VS Code에서 실행

1. VS Code에서 이 README가 있는 폴더를 엽니다.
2. Python 3.13이 설치되어 있는지 PowerShell에서 확인합니다. 이 프로젝트는 Python 3.13.5에서 검증했습니다. `py -0p`에서 3.13이 보이지 않으면 [Python 공식 Windows 다운로드](https://www.python.org/downloads/windows/)에서 3.13을 설치하세요.

```powershell
py -0p
py -3.13 --version
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

3. VS Code에서 `Ctrl+Shift+P`를 누르고 **Python: Select Interpreter**에서 프로젝트의 `.venv\Scripts\python.exe`를 선택합니다.
4. 설치가 끝나면 아래 명령으로 서버를 실행하고 브라우저에서 [http://127.0.0.1:8000](http://127.0.0.1:8000)을 엽니다. 터미널에서 `Ctrl+C`로 종료합니다. 다음에 실행할 때는 아래 서버 명령만 사용하면 됩니다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

서버 상태는 [헬스 체크](http://127.0.0.1:8000/api/health), API 입력·응답 형식은 [API 문서](http://127.0.0.1:8000/docs)에서 확인합니다.

## 다시 학습하고 테스트하기

원본을 `data/rrealdata.xlsx`에 둡니다. 학습 스크립트는 원본 열 이름·순서, 숫자 자료형, 결측·중복, 값의 논리 규칙을 검사한 뒤 모델과 메타데이터를 다시 저장합니다. 서버가 떠 있다면 학습을 마친 뒤 재시작하세요.

```powershell
.\.venv\Scripts\python.exe -X utf8 train_model.py
.\.venv\Scripts\python.exe -m pytest -q
```

Chrome 화면 테스트는 서버를 실행한 상태에서 다른 터미널에서 실행합니다. Windows에 설치된 Google Chrome을 사용합니다.

```powershell
.\.venv\Scripts\python.exe -X utf8 tests/browser_smoke.py --url http://127.0.0.1:8000
```

### 이 프로젝트에서 측정한 결과

| 항목 | 결과 |
| --- | ---: |
| 원본 | 550행, 13열 |
| 완전 중복 제거 | 41행 |
| 결측 제거 / 비정상값 | 0행 / 0행 |
| 사용 / 학습 / 테스트 | 509행 / 407행 / 102행 |
| 테스트 MAE | 3.164만 원 |
| 테스트 RMSE | 4.424만 원 |
| 테스트 R² | 0.770 |

관측된 월 주거비는 18~70만 원, 보증금은 0~1,000만 원입니다. 전체 열의 관측 범위와 결측 집계는 `artifacts/metadata.json`의 `data_audit`에 있습니다. API는 학습에 사용한 행의 최솟값과 최댓값으로 입력을 검증합니다. 학습 시 완전 중복 제거 후 남은 결측 행은 제거하고, 비숫자 자료형이나 범주·층수 규칙에 어긋나는 값이 발견되면 메시지와 함께 학습을 중단합니다.

Python에서 새로 학습한 모델은 은닉층 1개, 노드 6개의 `MLPRegressor`입니다. 80:20으로 나눈 뒤 학습 데이터만으로 입력과 타깃의 Min-Max 정규화를 맞춥니다. `월세`는 월세비용과 관리비의 합계이며, 예측에서 타깃을 원래 만 원 단위로 역변환합니다. 주거 형태는 `방개수` 1/2로 표현하며 원본의 `주택종류명일반원룸`은 학습 특징에서 제외했습니다.

Windows에서 API 및 모델 테스트 27개를 통과했습니다. Chrome에서 데스크톱·모바일 배치, 예측, 보증금 슬라이더, 중요도, 빈 입력과 서버 오류 UI를 확인했습니다. Excel을 제외한 임시 배포 폴더에서 Uvicorn을 두 번 시작했고, 기본 조건은 모두 33.6만 원으로 예측됐습니다.

## 파일과 요청 흐름

| 파일 | 역할 |
| --- | --- |
| `backend/main.py` | FastAPI 엔트리, API 연결, React 정적 파일 제공 |
| `backend/schemas.py` | 숫자·범주·층수 관계 등 요청 검증과 응답 형식 |
| `backend/predictor.py` | 시작 시 모델 로드, 학습 범위 검증, 예측과 보증금 곡선 |
| `model_utils.py` | 공통 11개 특징 순서와 주거 조건 변환 |
| `train_model.py` | Excel 검증, MLP 학습, 평가, 그룹 순열 중요도, 모델 저장 |
| `frontend/index.html`, `app.js`, `styles.css` | React 로딩, 입력·결과 화면과 반응형 스타일 |
| `frontend/charts.js` | 슬라이더와 선그래프, 양수·0·음수를 포함한 가로 중요도 그래프 |
| `frontend/vendor/` | 고정 버전 React와 React DOM 배포 파일 및 라이선스 |
| `artifacts/` | 학습된 모델, 성능, 변수 중요도, 입력 범위 |
| `tests/` | 모델 인코딩, API, 재시작 검증, Chrome 화면 확인 |
| `app.py` | 이전 Streamlit 시제품 참고용 소스 |

React가 `GET /api/model-info`에서 기본값과 범위·중요도를 가져옵니다. 제출하면 `POST /api/predict`가 9개 조건을 11개 수치 특징으로 바꿔 예상 월 주거비를 반환합니다. 이어서 `POST /api/deposit-curve`가 보증금만 바꾼 행들을 계산합니다. 슬라이더는 서버가 실제 예측한 지점 중 하나를 골라 표시합니다.

순열 중요도는 테스트 데이터의 한 변수 또는 한 변수 그룹을 섞고 기준 MAE와 비교한 결과입니다. 집 방향을 구성하는 3개 열은 같은 행 순서로 함께 섞습니다. 보증금 곡선과 중요도는 학습한 모델의 동작을 나타내며, 실거래 전환율이나 인과효과를 추정하는 데에는 사용할 수 없습니다.

## GitHub와 웹 배포

공개 저장소에는 소스와 직접 학습한 `artifacts/rent_model.joblib`, `artifacts/metadata.json`을 함께 올립니다. `data/`와 Excel 원본은 Git과 Docker 빌드 컨텍스트에서 제외됩니다. 외부에서 받은 joblib 파일은 실행 환경에 넣지 마세요. 서버가 확인하는 SHA-256 값은 모델과 메타데이터가 같은 학습 실행에서 나왔는지 확인하는 데 쓰입니다.

새 GitHub 저장소를 생성한 경우 프로젝트 루트에서 아래와 같이 올릴 수 있습니다. `<계정명>`을 자기 GitHub 계정명으로 바꿉니다. `git` 명령을 찾지 못하면 [Git for Windows](https://git-scm.com/download/win)를 설치하고 VS Code를 다시 엽니다.

```powershell
git init -b main
git check-ignore data/rrealdata.xlsx
git add backend frontend artifacts tests model_utils.py train_model.py requirements.txt requirements-dev.txt README.md Dockerfile render.yaml .dockerignore .gitignore
git diff --cached --name-only
git commit -m "Implement university rent predictor"
git remote add origin 'https://github.com/<계정명>/university-rent-predictor.git'
git push -u origin main
```

Render 계정에서 GitHub 저장소에 접근 권한을 부여하고 [Render Blueprint](https://render.com/docs/blueprint-spec)로 연결합니다. 이 저장소의 `render.yaml`을 읽어 Docker 웹 서비스를 만들고, `/api/health`가 성공한 뒤 생성된 공개 주소를 열어 보세요. 가입 및 저장소 연결은 계정 권한이 필요합니다. 서비스는 모델 산출물만 사용해 시작합니다.

Docker가 설치된 환경에서는 아래 명령으로 배포 이미지도 확인할 수 있습니다. 로컬 Uvicorn이 8000번 포트를 쓰고 있다면 먼저 종료합니다.

```powershell
docker build -t university-rent-predictor .
docker run --rm -p 127.0.0.1:8000:8000 university-rent-predictor
```

## 실행 오류 해결

- `python --version`이 3.7을 가리키면 `py -3.13`으로 가상환경을 만들고 이후에는 `.venv\Scripts\python.exe`를 직접 실행합니다. PowerShell 실행 정책 변경이나 가상환경 활성화는 필요하지 않습니다.
- 패키지 설치가 누락되면 `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`를 실행합니다.
- 산출물이 없거나 서로 불일치하면 신뢰할 수 있는 같은 실행의 파일 두 개를 복구하거나, Excel 원본으로 `train_model.py`를 다시 실행합니다.
- 8000번 포트가 사용 중이면 서버 명령에서 `--port 8001`로 바꾸고 브라우저에서도 8001을 사용합니다.
