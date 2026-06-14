export function computeMetrics({ cac, arpu, churn, margin }) {
  const cc = churn / 100;
  const mm = margin / 100;

  // Core formulas
  const ltv         = cc > 0 ? (arpu * mm) / cc : 0;
  const ltvCacRatio = cac > 0 ? ltv / cac : 0;
  const payback     = arpu * mm > 0 ? cac / (arpu * mm) : 0;

  // Health status
  const health = {
    ltv:     ltv >= cac * 3 ? "green" : ltv >= cac ? "yellow" : "red",
    ratio:   ltvCacRatio >= 3 ? "green" : ltvCacRatio >= 1 ? "yellow" : "red",
    payback: payback <= 12 ? "green" : payback <= 18 ? "yellow" : "red",
  };

  // 18 month projection
  const projection = Array.from({ length: 18 }, (_, i) => {
    const month = i + 1;
    const surviving = Math.pow(1 - cc, month);
    const cumRevenue = cc > 0
      ? +(arpu * mm * ((1 - surviving) / cc)).toFixed(0)
      : arpu * mm * month;
    return { month: `M${month}`, revenue: cumRevenue, cac };
  });

  const breakEvenMonth = projection.findIndex(p => p.revenue >= cac) + 1;

  return { ltv, ltvCacRatio, payback, breakEvenMonth, projection, health };
}
