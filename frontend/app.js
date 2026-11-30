import { DepositChart, ImportanceChart } from "./charts.js";

const { createElement: h, useEffect, useState } = React;
const number = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 8 });
const money = new Intl.NumberFormat("ko-KR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

const fields = [
  ["deposit", "보증금", "만 원"],
  ["area", "전용면적", "㎡"],
  ["age", "건물 연식", "년", true],
  ["distance", "대학교까지 거리", "m"],
  ["floor", "거주 층수", "층", true],
  ["building_floors", "건물 전체 층수", "층", true],
];
const directions = ["남향", "남동향", "남서향", "기타 방향"];

async function api(path, body) {
  let response;
  try {
    response = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("서버에 연결할 수 없습니다. 연결을 확인하고 다시 시도해 주세요.");
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(typeof payload.detail === "string" ? payload.detail : "요청을 처리할 수 없습니다.");
  }
  return response.json();
}

function radioGroup(name, label, choices, form, update) {
  return h("fieldset", { className: "choice-group" },
    h("legend", null, label),
    h("div", { className: "choices" }, choices.map(([value, display]) =>
      h("label", { key: display, className: "choice" },
        h("input", {
          type: "radio", name, value: String(value), checked: value === form[name],
          onChange: () => update(name, value),
        }),
        h("span", null, display),
      ))),
  );
}

function validate(form, ranges) {
  const errors = {};
  const conditions = { ...form };
  for (const [name, label, unit, integer] of fields) {
    const value = form[name];
    const [min, max] = ranges[name];
    if (String(value).trim() === "") {
      errors[name] = label + " 값을 입력해 주세요.";
      continue;
    }
    const parsed = Number(value);
    if (!Number.isFinite(parsed) || (integer && !Number.isInteger(parsed))) {
      errors[name] = integer ? "정수를 입력해 주세요." : "숫자를 입력해 주세요.";
    } else if (parsed < min || parsed > max) {
      errors[name] = number.format(min) + "–" + number.format(max) + " " + unit + " 범위로 입력해 주세요.";
    }
    conditions[name] = parsed;
  }
  if (!errors.floor && !errors.building_floors && conditions.floor > conditions.building_floors) {
    errors.floor = "거주 층수는 건물 전체 층수 이하여야 합니다.";
  }
  return { errors, conditions };
}

function HousingForm({ form, ranges, update, errors, submit, loading }) {
  return h("section", { className: "card", "aria-labelledby": "form-title" },
    h("h2", { id: "form-title" }, "주거 조건 입력"),
    h("form", { onSubmit: submit, noValidate: true },
      h("fieldset", { className: "form-body", disabled: loading, "aria-label": "주거 조건" },
        radioGroup("room_type", "주거 형태", [["원룸", "원룸"], ["투룸", "투룸"]], form, update),
        h("div", { className: "field-grid" }, fields.map(([name, label, unit, integer]) =>
          h("div", { className: "field", key: name },
            h("label", { htmlFor: name }, label),
            h("div", { className: "control" },
              h("input", {
                id: name, name, type: "number", inputMode: integer ? "numeric" : "decimal",
                min: ranges[name][0], max: ranges[name][1], step: integer ? 1 : "any",
                required: true, value: form[name], "aria-invalid": Boolean(errors[name]),
                "aria-describedby": name + "-hint", onChange: event => update(name, event.target.value),
              }),
              h("span", { "aria-hidden": "true" }, unit),
            ),
            h("small", { id: name + "-hint", className: errors[name] ? "error" : "hint" },
              errors[name] || (ranges[name].map(number.format).join("–") + " " + unit),
            ),
          ))),
        h("div", { className: "field-grid" },
          h("div", { className: "field" },
            h("label", { htmlFor: "direction" }, "집 방향"),
            h("select", {
              id: "direction", value: form.direction, onChange: event => update("direction", event.target.value),
            }, directions.map(direction => h("option", { key: direction }, direction))),
          ),
          radioGroup("elevator", "엘리베이터", [[true, "있음"], [false, "없음"]], form, update),
        ),
        h("button", { className: "primary", type: "submit" }, loading ? "예측 계산 중..." : "예상 월세 확인하기"),
      ),
    ),
  );
}

function Result({ result, loading, requestError }) {
  return h("section", { className: "card result", "aria-labelledby": "result-title" },
    h("h2", { id: "result-title" }, "예상 월 주거비"),
    h("div", { role: "status", "aria-live": "polite", className: "result-body" },
      loading ? h("p", { className: "empty" }, "입력한 조건으로 월 주거비를 계산하고 있습니다.")
        : result ? h(React.Fragment, null,
          h("div", { className: "amount" },
            h("strong", null, money.format(result.cost)), h("span", null, "만 원")),
          h("p", { className: "fee" }, "월세비용 + 관리비 포함"),
          h("dl", { className: "summary" },
            Object.entries({
              "주거 형태": result.conditions.room_type,
              "보증금": number.format(result.conditions.deposit) + "만 원",
              "전용면적": number.format(result.conditions.area) + "㎡",
              "건물 연식": number.format(result.conditions.age) + "년",
              "거주 층수 / 전체 층수": result.conditions.floor + "층 / " + result.conditions.building_floors + "층",
              "대학교까지 거리": number.format(result.conditions.distance) + "m",
              "집 방향": result.conditions.direction,
              "엘리베이터": result.conditions.elevator ? "있음" : "없음",
            }).map(([label, value]) => h("div", { key: label }, h("dt", null, label), h("dd", null, value))),
          ),
        ) : h("p", { className: "empty" }, "주거 조건을 입력하고 예측을 실행하면 여기에 월 주거비가 표시됩니다."),
    ),
    requestError && h("p", { role: "alert", className: "notice error" }, requestError),
  );
}

function App() {
  const [info, setInfo] = useState(null);
  const [form, setForm] = useState(null);
  const [errors, setErrors] = useState({});
  const [startupError, setStartupError] = useState("");
  const [requestError, setRequestError] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);

  async function start() {
    setStartupError("");
    try {
      const data = await api("/api/model-info");
      setInfo(data);
      setForm(data.defaults);
    } catch (error) {
      setStartupError(error.message);
    }
  }

  useEffect(() => { start(); }, []);

  function update(name, value) {
    setForm(previous => ({ ...previous, [name]: value }));
    setErrors({});
    setRequestError("");
  }

  async function submit(event) {
    event.preventDefault();
    if (loading) return;
    const { conditions, errors: problems } = validate(form, info.input_ranges);
    setErrors(problems);
    setRequestError("");
    const firstInvalid = Object.keys(problems)[0];
    if (firstInvalid) {
      document.getElementById(firstInvalid)?.focus();
      return;
    }
    setLoading(true);
    setResult(null);
    try {
      const prediction = await api("/api/predict", conditions);
      setResult({ conditions, cost: prediction.predicted_monthly_cost, points: null });
      const curve = await api("/api/deposit-curve", { conditions });
      setResult({ conditions, cost: prediction.predicted_monthly_cost, points: curve.points });
    } catch (error) {
      setRequestError(error.message);
    } finally {
      setLoading(false);
    }
  }

  return h(React.Fragment, null,
    h("header", { className: "site-header" },
      h("div", { className: "container" },
        h("h1", null, "대학가 월세 예측"),
        h("p", null, "주거 조건을 입력해 월세와 관리비를 합친 예상 금액을 확인해 보세요."),
      ),
    ),
    h("main", { className: "container content" },
      h("div", { className: "top-grid" },
        form ? h(HousingForm, { form, ranges: info.input_ranges, update, errors, submit, loading })
          : h("section", { className: "card" },
            h("h2", null, "주거 조건 입력"),
            startupError ? h(React.Fragment, null,
              h("p", { role: "alert", className: "notice error" }, startupError),
              h("button", { className: "primary", onClick: start }, "다시 불러오기"),
            ) : h("p", { role: "status" }, "모델 정보를 불러오는 중입니다."),
          ),
        h(Result, { result, loading, requestError }),
      ),
      h("section", { className: "card", "aria-labelledby": "curve-title" },
        h("h2", { id: "curve-title" }, "보증금에 따른 예상 월 주거비 변화"),
        result?.points
          ? h(DepositChart, { points: result.points, initialDeposit: result.conditions.deposit })
          : h("p", { className: "hint" }, "예측을 실행하면 다른 조건을 고정한 상태에서 보증금별 금액을 비교할 수 있습니다."),
      ),
      h("section", { className: "card", "aria-labelledby": "importance-title" },
        h("h2", { id: "importance-title" }, "월세 예측 변수 중요도"),
        info ? h(ImportanceChart, { items: info.importance }) : h("p", { className: "hint" }, "모델 정보를 불러오면 중요도가 표시됩니다."),
      ),
    ),
    h("footer", { className: "container footer" },
      "과거 수집 자료에 기반한 예측입니다. 실제 계약 금액과 현재 시세는 달라질 수 있습니다."),
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(h(App));
