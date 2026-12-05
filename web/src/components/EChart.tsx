/**
 * Minimal ECharts wrapper: one instance per mount, resized with its container, re-created when the
 * theme changes. Only the chart types the console uses are registered (tree-shaken), and this module
 * is imported only by lazily loaded screens, so ECharts never lands in the main bundle.
 */
import { BarChart, HeatmapChart, LineChart, ScatterChart } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import { useStore } from "../state/store";

echarts.use([
  LineChart,
  BarChart,
  ScatterChart,
  HeatmapChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  MarkLineComponent,
  MarkAreaComponent,
  VisualMapComponent,
  CanvasRenderer,
]);

export type EChartOption = echarts.EChartsCoreOption;

export interface ChartPalette {
  dark: boolean;
  text: string;
  muted: string;
  line: string;
  grid: string;
  surface: string;
  tooltip: Record<string, unknown>;
}

export function chartPalette(dark: boolean): ChartPalette {
  return {
    dark,
    text: dark ? "#e6e9ef" : "#0f172a",
    muted: dark ? "#a3adbd" : "#475569",
    line: dark ? "#34425c" : "#c5ced9",
    grid: dark ? "#1f2a40" : "#e6ebf1",
    surface: dark ? "#111827" : "#ffffff",
    tooltip: {
      backgroundColor: dark ? "#172033" : "#ffffff",
      borderColor: dark ? "#34425c" : "#dde3ea",
      textStyle: { color: dark ? "#e6e9ef" : "#0f172a", fontSize: 12 },
      extraCssText: "box-shadow: 0 8px 24px rgba(15,23,42,0.18); border-radius: 8px;",
    },
  };
}

/** Axis styling shared by every cartesian chart. */
export function axisStyle(p: ChartPalette, extra: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    axisLine: { lineStyle: { color: p.line } },
    axisTick: { show: false },
    axisLabel: { color: p.muted, fontSize: 11 },
    splitLine: { lineStyle: { color: p.grid } },
    nameTextStyle: { color: p.muted, fontSize: 11 },
    ...extra,
  };
}

export function usePalette(): ChartPalette {
  const theme = useStore((s) => s.theme);
  return chartPalette(theme === "dark");
}

export function EChart({
  option,
  height = 220,
  ariaLabel,
  onClick,
}: {
  option: EChartOption;
  height?: number;
  ariaLabel: string;
  onClick?: (params: { dataIndex: number; seriesIndex?: number; data: unknown }) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const theme = useStore((s) => s.theme);
  const clickRef = useRef(onClick);
  clickRef.current = onClick;

  useEffect(() => {
    if (!ref.current) return;
    const instance = echarts.init(ref.current, theme === "dark" ? "dark" : undefined, { renderer: "canvas" });
    instance.on("click", (params) => {
      const p = params as unknown as { dataIndex: number; seriesIndex?: number; data: unknown };
      clickRef.current?.(p);
    });
    chart.current = instance;
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(ref.current);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, [theme]);

  useEffect(() => {
    chart.current?.setOption({ backgroundColor: "transparent", animationDuration: 400, ...option }, { notMerge: true, lazyUpdate: true });
  }, [option, theme]);

  return <div ref={ref} role="img" aria-label={ariaLabel} style={{ width: "100%", height }} />;
}
