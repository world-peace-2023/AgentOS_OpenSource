import * as echarts from "echarts";

export function formatText2SqlRows(rawResult) {
  if (!rawResult || typeof rawResult !== "object") return [];
  if (Array.isArray(rawResult)) return rawResult;
  const columns = rawResult.columns || [];
  const rows = rawResult.rows || [];
  if (!Array.isArray(columns) || !Array.isArray(rows)) return [];
  return rows.map((row) => {
    if (row && typeof row === "object" && !Array.isArray(row)) return row;
    const record = {};
    columns.forEach((column, index) => {
      record[column] = Array.isArray(row) ? row[index] : row;
    });
    return record;
  });
}

export function getText2SqlColumns(rawResult) {
  if (!rawResult || typeof rawResult !== "object") return [];
  if (Array.isArray(rawResult)) return rawResult.length ? Object.keys(rawResult[0] || {}) : [];
  if (Array.isArray(rawResult.columns) && rawResult.columns.length) return rawResult.columns;
  const rows = formatText2SqlRows(rawResult);
  return rows.length ? Object.keys(rows[0] || {}) : [];
}

export function getText2SqlRowCount(rawResult) {
  if (!rawResult || typeof rawResult !== "object") return 0;
  if (typeof rawResult.row_count === "number") return rawResult.row_count;
  return formatText2SqlRows(rawResult).length;
}

export function hasText2SqlChartData(rawResult) {
  return Boolean(extractText2SqlChartData(rawResult));
}

export function extractText2SqlChartData(rawResult) {
  if (!rawResult || !Array.isArray(rawResult.columns) || !Array.isArray(rawResult.rows) || rawResult.rows.length === 0) {
    return null;
  }

  const columns = rawResult.columns;
  const rows = rawResult.rows;
  const numericIndices = [];
  columns.forEach((_, index) => {
    const isNumeric = rows.every((row) => {
      const value = Array.isArray(row) ? row[index] : row?.[columns[index]];
      return value === null || value === undefined || value === "" || typeof value === "number" || !Number.isNaN(Number(value));
    });
    if (isNumeric) numericIndices.push(index);
  });

  const excludedCategoryKeys = new Set(["id", "create_by", "update_by", "create_time", "update_time", "sys_org_code"]);
  const preferredCategoryKeys = [
    "product_name",
    "category",
    "customer_name",
    "region",
    "sales_channel",
    "name",
    "title",
    "month",
    "date",
  ];
  const preferredValueKeys = [
    "sales_amount",
    "total_amount",
    "gross_profit",
    "quantity",
    "sold_qty",
    "count",
    "amount",
    "price",
    "stock_quantity",
  ];

  const categoryIndices = columns
    .map((_, index) => index)
    .filter((index) => !numericIndices.includes(index) && !excludedCategoryKeys.has(String(columns[index]).toLowerCase()));
  if (!numericIndices.length || !categoryIndices.length) return null;

  const findPreferred = (keys, fallbackIndices) => {
    for (const key of keys) {
      const index = columns.findIndex((column) => String(column).toLowerCase() === key);
      if (index >= 0 && fallbackIndices.includes(index)) return index;
    }
    return fallbackIndices[0];
  };
  const categoryIndex = findPreferred(preferredCategoryKeys, categoryIndices);
  const valueIndex =
    findPreferred(preferredValueKeys, numericIndices.filter((index) => !String(columns[index]).toLowerCase().endsWith("id"))) ??
    numericIndices[0];

  return {
    names: rows.map((row) => String((Array.isArray(row) ? row[categoryIndex] : row?.[columns[categoryIndex]]) ?? "未知")),
    values: rows.map((row) => Number(Array.isArray(row) ? row[valueIndex] : row?.[columns[valueIndex]]) || 0),
    categoryName: columns[categoryIndex],
    valueName: columns[valueIndex],
  };
}

export function buildText2SqlChartOption(rawResult, chartType = "auto") {
  const data = extractText2SqlChartData(rawResult);
  if (!data) return null;
  const effectiveType = chartType === "auto" ? "bar" : chartType;
  const tooltipFormatter = (params) => {
    const item = Array.isArray(params) ? params[0] : params;
    return `${item.name}<br/>${data.valueName}: <strong>${item.value}</strong>`;
  };

  if (effectiveType === "pie") {
    return {
      tooltip: { trigger: "item", formatter: tooltipFormatter },
      series: [
        {
          name: data.valueName,
          type: "pie",
          radius: ["38%", "64%"],
          data: data.names.map((name, index) => ({ name, value: data.values[index] })),
        },
      ],
    };
  }

  const commonAxis = {
    tooltip: { trigger: "axis", formatter: tooltipFormatter },
    grid: { left: 18, right: 20, top: 28, bottom: 18, containLabel: true },
    xAxis: {
      type: "category",
      data: data.names,
      axisLabel: { interval: 0, rotate: data.names.length > 8 ? 28 : 0 },
    },
    yAxis: { type: "value", name: data.valueName },
  };

  if (effectiveType === "line") {
    return {
      ...commonAxis,
      series: [
        {
          name: data.valueName,
          data: data.values,
          type: "line",
          smooth: true,
          symbolSize: 7,
          itemStyle: { color: "#10a37f" },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "rgba(16, 163, 127, 0.24)" },
              { offset: 1, color: "rgba(16, 163, 127, 0.03)" },
            ]),
          },
        },
      ],
    };
  }

  return {
    ...commonAxis,
    series: [
      {
        name: data.valueName,
        data: data.values,
        type: "bar",
        barMaxWidth: 42,
        itemStyle: { borderRadius: [7, 7, 0, 0], color: "#10a37f" },
      },
    ],
  };
}
