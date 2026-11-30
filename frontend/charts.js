const { createElement: h, useState } = React;
const whole = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 2 });
const money = new Intl.NumberFormat("ko-KR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const impact = new Intl.NumberFormat("ko-KR", { maximumFractionDigits: 4 });

function ticks(min, max, count) {
  return Array.from({ length: count }, (_, index) => min + (max - min) * index / (count - 1));
}

export function DepositChart({ points, initialDeposit }) {
  const [index, setIndex] = useState(Math.max(0, points.findIndex(point => point.deposit === initialDeposit)));
  const selected = points[index];
  const min = points[0].deposit;
  const max = points[points.length - 1].deposit;
  const amounts = points.map(point => point.predicted_monthly_cost);
  const minimumCost = Math.min(...amounts);
  const maximumCost = Math.max(...amounts);
  const padding = Math.max(0.5, (maximumCost - minimumCost) * 0.12);
  const low = Math.max(0, minimumCost - padding);
  const high = maximumCost + padding;

  // SVG 좌표는 왼쪽 위부터 증가합니다. 금액이 클수록 위쪽에 표시합니다.
  const x = deposit => 48 + (max === min ? 0.5 : (deposit - min) / (max - min)) * 282;
  const y = amount => 145 - (amount - low) / (high - low) * 127;
  const path = points.map((point, i) =>
    (i === 0 ? "M" : "L") + x(point.deposit) + " " + y(point.predicted_monthly_cost),
  ).join(" ");

  return h(React.Fragment, null,
    h("p", { className: "hint" }, "입력한 조건에서 보증금만 바꾼 모델 예측입니다. 실제 보증금–월세 전환율과는 다릅니다."),
    h("div", { className: "slider" },
      h("div", { className: "slider-label" },
        h("label", { htmlFor: "deposit-slider" }, "보증금 선택"),
        h("output", { htmlFor: "deposit-slider" },
          whole.format(selected.deposit) + "만 원 · 예상 " + money.format(selected.predicted_monthly_cost) + "만 원"),
      ),
      h("input", {
        id: "deposit-slider", type: "range", min: 0, max: points.length - 1, value: index,
        disabled: points.length === 1,
        "aria-valuetext": whole.format(selected.deposit) + "만 원",
        onChange: event => setIndex(Number(event.target.value)),
      }),
      h("div", { className: "slider-bounds" }, h("span", null, whole.format(min) + "만 원"), h("span", null, whole.format(max) + "만 원")),
    ),
    h("div", { className: "chart-frame" },
      h("p", { className: "axis-title" }, "예상 월 주거비 (만 원)"),
      h("svg", { className: "curve-svg", viewBox: "0 0 350 175", role: "img", "aria-label": "보증금별 예상 월 주거비 선그래프" },
        ticks(low, high, 5).map((value, i) => h("g", { key: "y" + i },
          h("line", { x1: 48, x2: 330, y1: y(value), y2: y(value), className: "grid-line" }),
          h("text", { x: 41, y: y(value), dy: "0.35em", textAnchor: "end" }, money.format(value)),
        )),
        (min === max ? [min] : ticks(min, max, 5)).map((value, i) =>
          h("text", { key: "x" + i, x: x(value), y: 165, textAnchor: "middle" }, whole.format(value))),
        h("path", { d: path, className: "curve-line" }),
        h("line", { x1: x(selected.deposit), x2: x(selected.deposit), y1: 18, y2: 145, className: "selection-line" }),
        h("circle", { cx: x(selected.deposit), cy: y(selected.predicted_monthly_cost), r: 4.5, className: "selection-point" }),
      ),
      h("p", { className: "axis-title x-axis" }, "보증금 (만 원)"),
    ),
  );
}

export function ImportanceChart({ items }) {
  if (!items.length) return null;
  const ordered = [...items].sort((a, b) => b.mae_increase_mean - a.mae_increase_mean);
  const values = ordered.map(item => item.mae_increase_mean);
  const min = Math.min(0, ...values);
  const max = Math.max(0, ...values);
  const range = max - min || 1;
  const zero = -min / range * 100;
  return h(React.Fragment, null,
    h("p", { className: "hint" }, "테스트 데이터에서 각 변수를 섞었을 때 늘어난 평균 절대 오차(MAE)를 보여 줍니다."),
    h("ul", { className: "importance" }, ordered.map(item => {
      const value = item.mae_increase_mean;
      const width = Math.abs(value) / range * 100;
      return h("li", { key: item.name, className: "bar-row" },
        h("span", null, item.name),
        h("div", { className: "bar-track", "aria-hidden": "true" },
          h("i", { className: "bar-zero", style: { left: zero + "%" } }),
          h("i", { className: value < 0 ? "bar negative" : "bar", style: {
            left: (value < 0 ? zero - width : zero) + "%", width: width + "%",
          } }),
        ),
        h("span", { className: "bar-value" }, impact.format(value)),
      );
    })),
    h("p", { className: "hint" }, "단위는 만 원입니다. 0은 오차 변화가 없음을, 음수는 변수를 섞은 뒤 오차가 줄었음을 뜻합니다. 이 값으로 실제 월세에 대한 인과관계를 판단할 수 없습니다."),
  );
}
