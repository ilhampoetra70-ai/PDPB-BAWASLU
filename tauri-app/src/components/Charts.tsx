import { useEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from 'react';
import { fmtDec1, fmtInt, fmtSigned } from '../utils/format';

interface TooltipState {
  x: number;
  y: number;
  content: ReactNode;
}

function FloatingTip({ tip }: { tip: TooltipState | null }) {
  if (!tip) return null;
  return (
    <div
      className="chart-tooltip"
      style={{
        left: Math.min(window.innerWidth - 310, tip.x + 14),
        top: Math.min(window.innerHeight - 110, tip.y + 14),
      }}
    >
      {tip.content}
    </div>
  );
}

function useContainerWidth(ref: RefObject<HTMLDivElement | null>, fallback = 640): number {
  const [width, setWidth] = useState(fallback);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => {
      const next = Math.round(el.getBoundingClientRect().width);
      if (next >= 220) {
        setWidth((prev) => (Math.abs(prev - next) >= 4 ? next : prev));
      }
    };
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const obs = new ResizeObserver(() => measure());
    obs.observe(el);
    return () => obs.disconnect();
  }, [ref]);

  return width;
}

function niceStep(range: number, targetTicks = 4): number {
  const rough = Math.max(1e-6, range / Math.max(1, targetTicks));
  const pow = Math.pow(10, Math.floor(Math.log10(rough)));
  const norm = rough / pow;
  const mult = norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10;
  return mult * pow;
}

function niceZeroMax(rawMax: number, tickCount = 4): { max: number; ticks: number[] } {
  const safeMax = rawMax > 0 ? rawMax : 1;
  const step = niceStep(safeMax * 1.05, tickCount);
  const top = Math.max(step, Math.ceil((safeMax * 1.04) / step) * step);
  const ticks: number[] = [];
  for (let v = 0; v <= top + step * 0.001; v += step) {
    ticks.push(Number(v.toFixed(6)));
  }
  if (ticks.length > 6) {
    const keep: number[] = [];
    for (let i = 0; i < ticks.length; i += 2) keep.push(ticks[i]);
    if (keep[keep.length - 1] !== ticks[ticks.length - 1]) {
      keep.push(ticks[ticks.length - 1]);
    }
    return { max: ticks[ticks.length - 1], ticks: keep };
  }
  return { max: top, ticks };
}

function niceRange(minRaw: number, maxRaw: number, tickCount = 4): { min: number; max: number; ticks: number[] } {
  const span = Math.max(1e-4, maxRaw - minRaw);
  const step = niceStep(span, tickCount);
  const min = Math.floor(minRaw / step) * step;
  const max = Math.ceil(maxRaw / step) * step;
  const ticks: number[] = [];
  for (let v = min; v <= max + step * 0.001; v += step) {
    ticks.push(Number(v.toFixed(6)));
  }
  return { min, max: max > min ? max : min + step, ticks };
}

function defaultTickLabel(v: number, unit = ''): string {
  const formatted = Math.abs(v) >= 10 || Number.isInteger(v) ? fmtInt(Math.round(v)) : fmtDec1(v);
  return unit ? `${formatted}${unit}` : formatted;
}

export interface PairedBarDatum {
  key: string;
  label: string;
  a: number;
  b: number;
  net?: number;
  tooltip?: string;
}

export function PairedHBarChart({
  data,
  labelA,
  labelB,
  colorA = 'var(--emerald)',
  colorB = 'var(--crimson)',
  formatValue = (v: number) => fmtInt(v),
  showNet = false,
  unit = '',
  xTickFormat,
  onSelect,
}: {
  data: PairedBarDatum[];
  labelA: string;
  labelB: string;
  colorA?: string;
  colorB?: string;
  formatValue?: (v: number) => string;
  showNet?: boolean;
  unit?: string;
  xTickFormat?: (v: number) => string;
  onSelect?: (key: string) => void;
}) {
  const [tip, setTip] = useState<TooltipState | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const rawMax = Math.max(...data.flatMap((d) => [d.a, d.b]), 0);
  const { max: axisMax, ticks } = useMemo(() => niceZeroMax(rawMax, 4), [rawMax]);
  const fmtTick = xTickFormat || ((v: number) => defaultTickLabel(v, unit));

  return (
    <div>
      <div className="chart-legend">
        <span><i className="legend-dot" style={{ background: colorA }} />{labelA}</span>
        <span><i className="legend-dot" style={{ background: colorB }} />{labelB}</span>
        <span style={{ marginLeft: 'auto' }}>
          {labelA} / {labelB}{showNet ? ' · Bersih' : ''}
        </span>
      </div>

      <div className={`hbar-grid-table${showNet ? ' has-net' : ''}`}>
        {data.map((d) => {
          const wA = Math.max(0, Math.min(100, (d.a / axisMax) * 100));
          const wB = Math.max(0, Math.min(100, (d.b / axisMax) * 100));
          const dimmed = hovered !== null && hovered !== d.key;
          const netColor =
            (d.net ?? 0) > 0 ? 'var(--emerald)' : (d.net ?? 0) < 0 ? 'var(--crimson)' : 'var(--ink-muted)';

          return (
            <button
              key={d.key}
              type="button"
              className="hbar-row"
              style={{
                opacity: dimmed ? 0.52 : 1,
                cursor: onSelect ? 'pointer' : 'default',
              }}
              onClick={() => onSelect?.(d.key)}
              onMouseEnter={() => setHovered(d.key)}
              onMouseMove={(ev) =>
                setTip({
                  x: ev.clientX,
                  y: ev.clientY,
                  content: d.tooltip || `${d.label} · ${labelA}: ${formatValue(d.a)} · ${labelB}: ${formatValue(d.b)}`,
                })
              }
              onMouseLeave={() => {
                setHovered(null);
                setTip(null);
              }}
            >
              <span className="hbar-label" title={d.label}>{d.label}</span>
              <span className="hbar-plot">
                {ticks.slice(1).map((t) => (
                  <span key={t} className="hbar-gridline" style={{ left: `${(t / axisMax) * 100}%` }} />
                ))}
                <span className="hbar-bar-pair">
                  <span
                    className="hbar-bar"
                    style={{ width: d.a > 0 ? `max(3px, ${wA.toFixed(2)}%)` : '0%', background: colorA }}
                  />
                  <span
                    className="hbar-bar"
                    style={{ width: d.b > 0 ? `max(3px, ${wB.toFixed(2)}%)` : '0%', background: colorB }}
                  />
                </span>
              </span>
              <span className="hbar-val num">
                <span style={{ color: colorA }}>{formatValue(d.a)}</span>
                <span style={{ color: 'var(--ink-muted)', fontWeight: 500 }}>/</span>
                <span style={{ color: colorB }}>{formatValue(d.b)}</span>
              </span>
              {showNet ? (
                <span className="hbar-val num" style={{ color: netColor, minWidth: 54 }}>
                  {fmtSigned(d.net)}
                </span>
              ) : null}
            </button>
          );
        })}

        <div className="hbar-axis-row" aria-hidden="true">
          {ticks.map((t, idx) => {
            const pct = (t / axisMax) * 100;
            const cls = idx === 0 ? 'hbar-tick is-start' : idx === ticks.length - 1 ? 'hbar-tick is-end' : 'hbar-tick';
            return (
              <span key={t} className={cls} style={{ left: `${pct}%` }}>
                {fmtTick(t)}
              </span>
            );
          })}
        </div>
      </div>
      <FloatingTip tip={tip} />
    </div>
  );
}

export interface SimpleBarDatum {
  key: string;
  label: string;
  value: number;
  valueLabel?: string;
  badge?: string;
  color?: string;
  tooltip?: string;
}

export function SimpleHBarChart({
  data,
  defaultColor = 'var(--blue)',
  maxDomain,
  unit = '',
  xTickFormat,
  referenceLines = [],
  showCompositionStrip = false,
  onSelect,
}: {
  data: SimpleBarDatum[];
  defaultColor?: string;
  maxDomain?: number;
  unit?: string;
  xTickFormat?: (v: number) => string;
  referenceLines?: Array<{ value: number; label: string; color: string }>;
  showCompositionStrip?: boolean;
  onSelect?: (key: string) => void;
}) {
  const [tip, setTip] = useState<TooltipState | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const totalVal = useMemo(() => data.reduce((acc, d) => acc + Math.max(0, d.value), 0), [data]);
  const rawMax = Math.max(
    maxDomain ?? 0,
    ...data.map((d) => d.value),
    ...referenceLines.map((r) => r.value),
    0,
  );
  const { max: axisMax, ticks } = useMemo(
    () => (maxDomain ? { max: rawMax || 1, ticks: niceZeroMax(rawMax, 4).ticks } : niceZeroMax(rawMax, 4)),
    [rawMax, maxDomain],
  );
  const finalMax = Math.max(axisMax, ...referenceLines.map((r) => r.value), 0.001);
  const fmtTick = xTickFormat || ((v: number) => defaultTickLabel(v, unit));

  return (
    <div>
      {showCompositionStrip && totalVal > 0 ? (
        <div className="comp-strip" role="group" aria-label="Pita proporsi 100%">
          {data
            .filter((d) => d.value > 0)
            .map((d) => {
              const col = d.color || defaultColor;
              const dimmed = hovered !== null && hovered !== d.key;
              return (
                <button
                  key={d.key}
                  type="button"
                  className="comp-seg"
                  aria-label={`${d.label}: ${d.valueLabel || fmtInt(d.value)}`}
                  style={{
                    flexGrow: d.value,
                    flexBasis: 0,
                    minWidth: '4px',
                    background: col,
                    opacity: dimmed ? 0.35 : 1,
                    cursor: onSelect ? 'pointer' : 'default',
                  }}
                  onClick={() => onSelect?.(d.key)}
                  onMouseEnter={() => setHovered(d.key)}
                  onMouseMove={(ev) =>
                    setTip({
                      x: ev.clientX,
                      y: ev.clientY,
                      content: d.tooltip || `${d.label}: ${d.valueLabel || fmtInt(d.value)}`,
                    })
                  }
                  onMouseLeave={() => {
                    setHovered(null);
                    setTip(null);
                  }}
                />
              );
            })}
        </div>
      ) : null}

      {referenceLines.length > 0 ? (
        <div className="chart-legend" style={{ marginBottom: 8 }}>
          {referenceLines.map((r) => (
            <span key={r.label}>
              <i className="legend-dot" style={{ background: r.color }} />
              {r.label}
            </span>
          ))}
        </div>
      ) : null}

      <div className="hbar-grid-table">
        {referenceLines.length > 0 ? (
          <div className="hbar-ref-head" aria-hidden="true">
            {referenceLines.map((r) => (
              <span
                key={r.label}
                className="hbar-ref-pill"
                style={{ left: `${Math.min(96, Math.max(4, (r.value / finalMax) * 100))}%`, color: r.color }}
              >
                {r.label}
              </span>
            ))}
          </div>
        ) : null}

        {data.map((d) => {
          const w = Math.max(0, Math.min(100, (d.value / finalMax) * 100));
          const col = d.color || defaultColor;
          const dimmed = hovered !== null && hovered !== d.key;

          return (
            <button
              key={d.key}
              type="button"
              className="hbar-row"
              style={{
                opacity: dimmed ? 0.52 : 1,
                cursor: onSelect ? 'pointer' : 'default',
              }}
              onClick={() => onSelect?.(d.key)}
              onMouseEnter={() => setHovered(d.key)}
              onMouseMove={(ev) =>
                setTip({
                  x: ev.clientX,
                  y: ev.clientY,
                  content: d.tooltip || `${d.label}: ${d.valueLabel || fmtInt(d.value)}`,
                })
              }
              onMouseLeave={() => {
                setHovered(null);
                setTip(null);
              }}
            >
              <span className="hbar-label" title={d.label}>{d.label}</span>
              <span className="hbar-plot">
                {ticks.slice(1).map((t) => (
                  <span key={t} className="hbar-gridline" style={{ left: `${(t / finalMax) * 100}%` }} />
                ))}
                {referenceLines.map((r) => (
                  <span
                    key={r.label}
                    className="hbar-refline"
                    style={{
                      left: `${Math.min(100, (r.value / finalMax) * 100)}%`,
                      borderLeft: `1.5px dashed ${r.color}`,
                    }}
                  />
                ))}
                <span
                  className="hbar-bar"
                  style={{ width: d.value > 0 ? `max(3px, ${w.toFixed(2)}%)` : '0%', background: col }}
                />
              </span>
              <span className="hbar-val num" style={{ color: col }}>
                <span>{d.valueLabel ?? fmtInt(d.value)}</span>
                {d.badge ? <span className="hbar-badge">{d.badge}</span> : null}
              </span>
            </button>
          );
        })}

        <div className="hbar-axis-row" aria-hidden="true">
          {ticks.filter((t) => t <= finalMax * 1.001).map((t, idx, arr) => {
            const pct = (t / finalMax) * 100;
            const cls = idx === 0 ? 'hbar-tick is-start' : idx === arr.length - 1 ? 'hbar-tick is-end' : 'hbar-tick';
            return (
              <span key={t} className={cls} style={{ left: `${pct}%` }}>
                {fmtTick(t)}
              </span>
            );
          })}
        </div>
      </div>
      <FloatingTip tip={tip} />
    </div>
  );
}

export interface StackedSegment {
  key: string;
  label: string;
  value: number;
  rawCount: number;
  color: string;
}

export interface StackedBarDatum {
  key: string;
  label: string;
  total: number;
  totalLabel: string;
  segments: StackedSegment[];
  extraTooltip?: string;
}

export function StackedHBarChart({
  data,
  legend,
  unit = '',
  xTickFormat,
  onSelect,
}: {
  data: StackedBarDatum[];
  legend: Array<{ key: string; label: string; color: string }>;
  unit?: string;
  xTickFormat?: (v: number) => string;
  onSelect?: (key: string) => void;
}) {
  const [tip, setTip] = useState<TooltipState | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const rawMax = Math.max(...data.map((d) => d.total), 0);
  const { max: axisMax, ticks } = useMemo(() => niceZeroMax(rawMax, 4), [rawMax]);
  const fmtTick = xTickFormat || ((v: number) => defaultTickLabel(v, unit));

  return (
    <div>
      {legend.length > 0 ? (
        <div className="chart-legend" style={{ flexWrap: 'wrap', gap: '8px 14px' }}>
          {legend.map((item) => (
            <span key={item.key}>
              <i className="legend-dot" style={{ background: item.color }} />
              {item.label}
            </span>
          ))}
        </div>
      ) : null}

      <div className="hbar-grid-table">
        {data.map((d) => {
          const wTotal = Math.max(0, Math.min(100, (d.total / axisMax) * 100));
          const dimmed = hovered !== null && hovered !== d.key;

          return (
            <button
              key={d.key}
              type="button"
              className="hbar-row"
              style={{
                opacity: dimmed ? 0.54 : 1,
                cursor: onSelect ? 'pointer' : 'default',
              }}
              onClick={() => onSelect?.(d.key)}
              onMouseEnter={() => setHovered(d.key)}
              onMouseMove={(ev) => {
                if (!tip) {
                  setTip({
                    x: ev.clientX,
                    y: ev.clientY,
                    content: `${d.label} · Total: ${d.totalLabel}${d.extraTooltip ? ` · ${d.extraTooltip}` : ''}`,
                  });
                }
              }}
              onMouseLeave={() => {
                setHovered(null);
                setTip(null);
              }}
            >
              <span className="hbar-label" title={d.label}>{d.label}</span>
              <span className="hbar-plot">
                {ticks.slice(1).map((t) => (
                  <span key={t} className="hbar-gridline" style={{ left: `${(t / axisMax) * 100}%` }} />
                ))}
                {d.total > 0 ? (
                  <span className="hbar-stacked" style={{ width: `max(4px, ${wTotal.toFixed(2)}%)` }}>
                    {d.segments
                      .filter((s) => s.value > 0)
                      .map((seg) => (
                        <span
                          key={seg.key}
                          className="hbar-seg"
                          style={{
                            width: `${((seg.value / d.total) * 100).toFixed(2)}%`,
                            background: seg.color,
                          }}
                          onMouseMove={(ev) => {
                            ev.stopPropagation();
                            setTip({
                              x: ev.clientX,
                              y: ev.clientY,
                              content: `${d.label} · ${seg.label}: ${fmtInt(seg.rawCount)} pemilih · Total: ${d.totalLabel}${d.extraTooltip ? ` · ${d.extraTooltip}` : ''}`,
                            });
                          }}
                        />
                      ))}
                  </span>
                ) : (
                  <span className="hbar-bar" style={{ width: '0%' }} />
                )}
              </span>
              <span className="hbar-val num" style={{ color: 'var(--ink)' }}>
                {d.totalLabel}
              </span>
            </button>
          );
        })}

        <div className="hbar-axis-row" aria-hidden="true">
          {ticks.map((t, idx) => {
            const pct = (t / axisMax) * 100;
            const cls = idx === 0 ? 'hbar-tick is-start' : idx === ticks.length - 1 ? 'hbar-tick is-end' : 'hbar-tick';
            return (
              <span key={t} className={cls} style={{ left: `${pct}%` }}>
                {fmtTick(t)}
              </span>
            );
          })}
        </div>
      </div>
      <FloatingTip tip={tip} />
    </div>
  );
}

export interface DivergingDatum {
  key: string;
  label: string;
  value: number;
  valueLabel?: string;
  color?: string;
  tooltip?: string;
}

export function DivergingHBarChart({
  data,
  center = 0,
  band,
  refLine,
  posColor = 'var(--emerald)',
  negColor = 'var(--crimson)',
  xTickFormat,
  onSelect,
}: {
  data: DivergingDatum[];
  center?: number;
  band?: { min: number; max: number; label?: string };
  refLine?: { value: number; label: string; color: string };
  posColor?: string;
  negColor?: string;
  xTickFormat?: (v: number) => string;
  onSelect?: (key: string) => void;
}) {
  const [tip, setTip] = useState<TooltipState | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);

  const maxSpan = Math.max(
    1,
    ...data.map((d) => Math.abs(d.value - center)),
    band ? Math.max(Math.abs(band.min - center), Math.abs(band.max - center)) : 0,
    refLine ? Math.abs(refLine.value - center) : 0,
  );
  const niceHalf = niceZeroMax(maxSpan, 2).max;
  const minDomain = center - niceHalf;
  const maxDomain = center + niceHalf;
  const toPct = (val: number) => Math.max(0, Math.min(100, ((val - minDomain) / (maxDomain - minDomain)) * 100));
  const ticks = [minDomain, center - niceHalf / 2, center, center + niceHalf / 2, maxDomain];
  const fmtTick = xTickFormat || ((v: number) => (center === 0 ? fmtSigned(Math.round(v)) : fmtInt(Math.round(v))));

  return (
    <div>
      {band || refLine ? (
        <div className="chart-legend" style={{ marginBottom: 8, flexWrap: 'wrap' }}>
          <span>Pusat: {center}</span>
          {band?.label ? <span>Zona wajar: {band.label}</span> : null}
          {refLine ? (
            <span>
              <i className="legend-dot" style={{ background: refLine.color }} />
              {refLine.label}
            </span>
          ) : null}
        </div>
      ) : null}

      <div className="hbar-grid-table">
        {data.map((d) => {
          const pctVal = toPct(d.value);
          const pctCenter = toPct(center);
          const leftPct = Math.min(pctCenter, pctVal);
          const widthPct = Math.abs(pctVal - pctCenter);
          const isNeg = d.value < center;
          const col = d.color || (d.value >= center ? posColor : negColor);
          const dimmed = hovered !== null && hovered !== d.key;

          return (
            <button
              key={d.key}
              type="button"
              className="hbar-row"
              style={{
                opacity: dimmed ? 0.54 : 1,
                cursor: onSelect ? 'pointer' : 'default',
              }}
              onClick={() => onSelect?.(d.key)}
              onMouseEnter={() => setHovered(d.key)}
              onMouseMove={(ev) =>
                setTip({
                  x: ev.clientX,
                  y: ev.clientY,
                  content: d.tooltip || `${d.label}: ${d.valueLabel || fmtDec1(d.value)}`,
                })
              }
              onMouseLeave={() => {
                setHovered(null);
                setTip(null);
              }}
            >
              <span className="hbar-label" title={d.label}>{d.label}</span>
              <span className="hbar-plot" style={{ borderLeft: 'none' }}>
                {ticks.map((t) => (
                  <span key={t} className="hbar-gridline" style={{ left: `${toPct(t)}%` }} />
                ))}
                {band ? (
                  <span
                    className="hbar-band"
                    style={{
                      left: `${toPct(band.min)}%`,
                      width: `${Math.max(1, toPct(band.max) - toPct(band.min))}%`,
                    }}
                  />
                ) : null}
                <span className="hbar-centerline" style={{ left: `${pctCenter}%` }} />
                {refLine ? (
                  <span
                    className="hbar-refline"
                    style={{ left: `${toPct(refLine.value)}%`, borderLeft: `1.5px dashed ${refLine.color}` }}
                  />
                ) : null}
                <span
                  className="hbar-div-bar"
                  style={{
                    left: `${leftPct}%`,
                    width: widthPct > 0 ? `max(3px, ${widthPct.toFixed(2)}%)` : '2px',
                    background: col,
                    borderRadius: isNeg ? '5px 0 0 5px' : '0 5px 5px 0',
                  }}
                />
              </span>
              <span className="hbar-val num" style={{ color: col }}>
                {d.valueLabel ?? fmtSigned(d.value)}
              </span>
            </button>
          );
        })}

        <div className="hbar-axis-row" aria-hidden="true">
          {ticks.map((t, idx) => {
            const pct = toPct(t);
            const cls = idx === 0 ? 'hbar-tick is-start' : idx === ticks.length - 1 ? 'hbar-tick is-end' : 'hbar-tick';
            return (
              <span key={t} className={cls} style={{ left: `${pct}%` }}>
                {fmtTick(t)}
              </span>
            );
          })}
        </div>
      </div>
      <FloatingTip tip={tip} />
    </div>
  );
}

export function StackedPercentHBarChart({
  data,
  labelA = 'Laki-laki',
  labelB = 'Perempuan',
  colorA = 'var(--blue)',
  colorB = 'light-dark(#DB2777, #F472B6)',
  onSelect,
}: {
  data: Array<{ key: string; label: string; a: number; b: number }>;
  labelA?: string;
  labelB?: string;
  colorA?: string;
  colorB?: string;
  onSelect?: (key: string) => void;
}) {
  const [tip, setTip] = useState<TooltipState | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const ticks = [0, 25, 50, 75, 100];

  return (
    <div>
      <div className="chart-legend" style={{ marginBottom: 8 }}>
        <span><i className="legend-dot" style={{ background: colorA }} />{labelA}</span>
        <span><i className="legend-dot" style={{ background: colorB }} />{labelB}</span>
        <span style={{ marginLeft: 'auto' }}>Garis tengah = 50%</span>
      </div>

      <div className="hbar-grid-table">
        {data.map((d) => {
          const total = d.a + d.b;
          const pctA = total > 0 ? (d.a / total) * 100 : 50;
          const pctB = total > 0 ? (d.b / total) * 100 : 50;
          const dimmed = hovered !== null && hovered !== d.key;

          return (
            <button
              key={d.key}
              type="button"
              className="hbar-row"
              style={{
                opacity: dimmed ? 0.54 : 1,
                cursor: onSelect ? 'pointer' : 'default',
              }}
              onClick={() => onSelect?.(d.key)}
              onMouseEnter={() => setHovered(d.key)}
              onMouseMove={(ev) =>
                setTip({
                  x: ev.clientX,
                  y: ev.clientY,
                  content: `${d.label} · ${labelA}: ${fmtInt(d.a)} (${fmtDec1(pctA)}%) · ${labelB}: ${fmtInt(d.b)} (${fmtDec1(pctB)}%)`,
                })
              }
              onMouseLeave={() => {
                setHovered(null);
                setTip(null);
              }}
            >
              <span className="hbar-label" title={d.label}>{d.label}</span>
              <span className="hbar-plot" style={{ borderLeft: 'none' }}>
                {total > 0 ? (
                  <span className="hbar-stacked" style={{ width: '100%', borderRadius: 5 }}>
                    <span className="hbar-seg" style={{ width: `${pctA.toFixed(2)}%`, background: colorA }} />
                    <span className="hbar-seg" style={{ width: `${pctB.toFixed(2)}%`, background: colorB }} />
                  </span>
                ) : (
                  <span className="hbar-stacked" style={{ width: '100%', borderRadius: 5 }} />
                )}
                <span className="hbar-centerline" style={{ left: '50%', borderLeft: '1.5px dashed var(--bg-card)', background: 'transparent' }} />
              </span>
              <span className="hbar-val num" style={{ color: 'var(--ink-soft)', fontSize: '0.75rem' }}>
                {total > 0 ? `${fmtDec1(pctA)}% / ${fmtDec1(pctB)}%` : '—'}
              </span>
            </button>
          );
        })}

        <div className="hbar-axis-row" aria-hidden="true">
          {ticks.map((t, idx) => {
            const cls = idx === 0 ? 'hbar-tick is-start' : idx === ticks.length - 1 ? 'hbar-tick is-end' : 'hbar-tick';
            return (
              <span key={t} className={cls} style={{ left: `${t}%` }}>
                {t}%
              </span>
            );
          })}
        </div>
      </div>
      <FloatingTip tip={tip} />
    </div>
  );
}

export function DonutChart({
  title,
  segments,
}: {
  title?: string;
  segments: Array<{ label: string; value: number; color: string }>;
}) {
  const visible = segments.filter((s) => s.value > 0);
  const total = visible.reduce((acc, s) => acc + s.value, 0);
  const radius = 56;
  const circum = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 12 }}>
      {title ? <strong style={{ fontSize: '0.86rem', alignSelf: 'flex-start' }}>{title}</strong> : null}
      <svg viewBox="0 0 160 160" width="180" height="180">
        <circle cx="80" cy="80" r={radius} fill="none" stroke="var(--bg-subtle)" strokeWidth="22" />
        {total > 0
          ? visible.map((seg) => {
              const frac = seg.value / total;
              const dash = frac * circum;
              const el = (
                <circle
                  key={seg.label}
                  cx="80"
                  cy="80"
                  r={radius}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth="22"
                  strokeDasharray={`${dash.toFixed(2)} ${(circum - dash).toFixed(2)}`}
                  strokeDashoffset={(-offset).toFixed(2)}
                  transform="rotate(-90 80 80)"
                />
              );
              offset += dash;
              return el;
            })
          : null}
        <text x="80" y="76" textAnchor="middle" fontSize="15" fontWeight="800" fill="var(--ink)" className="num">
          {fmtInt(total)}
        </text>
        <text x="80" y="94" textAnchor="middle" fontSize="10" fill="var(--ink-soft)">
          Total
        </text>
      </svg>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, width: '100%' }}>
        {visible.map((s) => (
          <div key={s.label} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.84rem' }}>
            <span>
              <i className="legend-dot" style={{ background: s.color }} />
              {s.label}
            </span>
            <span className="num">
              <strong>{fmtInt(s.value)}</strong> ({fmtDec1((s.value / Math.max(1, total)) * 100)}%)
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function TrendProjectionChart({
  points,
  projection,
  compact = false,
}: {
  points: Array<{ label: string; value: number }>;
  projection?: {
    lower_1: number;
    moderate_1: number;
    upper_1: number;
    lower_2: number;
    moderate_2: number;
    upper_2: number;
  } | null;
  compact?: boolean;
}) {
  const [tip, setTip] = useState<TooltipState | null>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const W = useContainerWidth(boxRef, compact ? 430 : 760);
  const H = compact ? 225 : 295;

  if (points.length === 0) return null;

  const allLabels = [...points.map((p) => p.label), ...(projection ? ['T+1', 'T+2'] : [])];
  const allVals = [
    ...points.map((p) => p.value),
    ...(projection
      ? [projection.lower_1, projection.upper_1, projection.lower_2, projection.upper_2]
      : []),
  ];
  const rawMin = Math.min(...allVals);
  const rawMax = Math.max(...allVals);
  const padSpan = Math.max(10, (rawMax - rawMin) * 0.22 || rawMax * 0.012);
  const { min: minV, max: maxV, ticks: yTicks } = niceRange(
    Math.max(0, rawMin - padSpan),
    rawMax + padSpan,
    compact ? 3 : 4,
  );

  const longestTick = Math.max(...yTicks.map((v) => fmtInt(Math.round(v)).length), 4);
  const padL = Math.max(54, longestTick * 6.8 + 16);
  const padR = compact ? 28 : 42;
  const padT = 22;
  const padB = 32;

  const n = allLabels.length;
  const xPos = (i: number) =>
    n <= 1 ? (padL + W - padR) / 2 : padL + (i / (n - 1)) * (W - padL - padR);
  const yPos = (v: number) => padT + (1 - (v - minV) / Math.max(1e-4, maxV - minV)) * (H - padT - padB);

  const actualPath = points
    .map((p, i) => `${i === 0 ? 'M' : 'L'}${xPos(i).toFixed(1)},${yPos(p.value).toFixed(1)}`)
    .join(' ');
  const lastIdx = points.length - 1;
  const lastVal = points[lastIdx].value;
  const areaPath =
    points.length >= 2
      ? `${actualPath} L${xPos(lastIdx).toFixed(1)},${(H - padB).toFixed(1)} L${xPos(0).toFixed(1)},${(H - padB).toFixed(1)} Z`
      : '';
  const showPointLabels = !compact && n <= 8 && W >= 480;

  return (
    <div
      ref={boxRef}
      className="chart-frame"
      style={{ maxWidth: compact ? '100%' : 880, margin: compact ? 0 : '0 auto' }}
    >
      {projection ? (
        <div className="chart-legend" style={{ marginBottom: 6, flexWrap: 'wrap' }}>
          <span><i className="legend-dot" style={{ background: 'var(--blue)' }} />Realisasi Aktual</span>
          <span><i className="legend-dot" style={{ background: 'var(--violet)' }} />Proyeksi Moderat</span>
          <span><i className="legend-dot" style={{ background: 'var(--emerald)' }} />Batas Atas</span>
          <span><i className="legend-dot" style={{ background: 'var(--crimson)' }} />Batas Bawah</span>
        </div>
      ) : null}
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ display: 'block', overflow: 'visible' }}>
        <defs>
          <linearGradient id="trendAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--blue)" stopOpacity="0.18" />
            <stop offset="100%" stopColor="var(--blue)" stopOpacity="0.01" />
          </linearGradient>
        </defs>

        {yTicks.map((v, idx) => (
          <g key={idx}>
            <line
              x1={padL}
              y1={yPos(v)}
              x2={W - padR}
              y2={yPos(v)}
              stroke="var(--border)"
              strokeDasharray="3 3"
            />
            <text x={padL - 8} y={yPos(v) + 3.5} textAnchor="end" fontSize="10.5" fill="var(--ink-muted)" className="num">
              {fmtInt(Math.round(v))}
            </text>
          </g>
        ))}

        <line x1={padL} y1={padT} x2={padL} y2={H - padB} stroke="var(--border-strong)" />
        <line x1={padL} y1={H - padB} x2={W - padR} y2={H - padB} stroke="var(--border-strong)" />

        {areaPath ? <path d={areaPath} fill="url(#trendAreaGrad)" /> : null}

        {projection ? (
          <>
            <polygon
              points={[
                `${xPos(lastIdx)},${yPos(lastVal)}`,
                `${xPos(lastIdx + 1)},${yPos(projection.upper_1)}`,
                `${xPos(lastIdx + 2)},${yPos(projection.upper_2)}`,
                `${xPos(lastIdx + 2)},${yPos(projection.lower_2)}`,
                `${xPos(lastIdx + 1)},${yPos(projection.lower_1)}`,
              ].join(' ')}
              fill="var(--violet)"
              opacity="0.14"
            />
            <path
              d={`M${xPos(lastIdx)},${yPos(lastVal)} L${xPos(lastIdx + 1)},${yPos(projection.moderate_1)} L${xPos(lastIdx + 2)},${yPos(projection.moderate_2)}`}
              fill="none"
              stroke="var(--violet)"
              strokeWidth="2.3"
              strokeDasharray="6 4"
            />
            <path
              d={`M${xPos(lastIdx)},${yPos(lastVal)} L${xPos(lastIdx + 1)},${yPos(projection.upper_1)} L${xPos(lastIdx + 2)},${yPos(projection.upper_2)}`}
              fill="none"
              stroke="var(--emerald)"
              strokeWidth="1.5"
              strokeDasharray="3 3"
            />
            <path
              d={`M${xPos(lastIdx)},${yPos(lastVal)} L${xPos(lastIdx + 1)},${yPos(projection.lower_1)} L${xPos(lastIdx + 2)},${yPos(projection.lower_2)}`}
              fill="none"
              stroke="var(--crimson)"
              strokeWidth="1.5"
              strokeDasharray="3 3"
            />
          </>
        ) : null}

        <path d={actualPath} fill="none" stroke="var(--blue)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />

        {points.map((p, i) => {
          const cx = xPos(i);
          const cy = yPos(p.value);
          return (
            <g key={p.label}>
              <circle
                cx={cx}
                cy={cy}
                r="4.5"
                fill="var(--blue)"
                stroke="var(--bg-card)"
                strokeWidth="2"
                style={{ cursor: 'pointer' }}
                onMouseMove={(ev) => setTip({ x: ev.clientX, y: ev.clientY, content: `${p.label}: ${fmtInt(p.value)} pemilih` })}
                onMouseLeave={() => setTip(null)}
              />
              {showPointLabels ? (
                <text
                  x={cx}
                  y={cy - 10}
                  textAnchor="middle"
                  fontSize="10.5"
                  fontWeight="700"
                  fill="var(--ink)"
                  className="num"
                  style={{ paintOrder: 'stroke', stroke: 'var(--bg-card)', strokeWidth: 3.5 }}
                >
                  {fmtInt(p.value)}
                </text>
              ) : null}
              <text x={cx} y={H - 10} textAnchor="middle" fontSize="10.5" fill="var(--ink-soft)">
                {p.label}
              </text>
            </g>
          );
        })}

        {projection
          ? [
              { idx: lastIdx + 1, label: 'T+1', mod: projection.moderate_1, lo: projection.lower_1, hi: projection.upper_1 },
              { idx: lastIdx + 2, label: 'T+2', mod: projection.moderate_2, lo: projection.lower_2, hi: projection.upper_2 },
            ].map((pr) => {
              const cx = xPos(pr.idx);
              const cy = yPos(pr.mod);
              return (
                <g key={pr.label}>
                  <circle
                    cx={cx}
                    cy={cy}
                    r="4.5"
                    fill="var(--violet)"
                    stroke="var(--bg-card)"
                    strokeWidth="2"
                    style={{ cursor: 'pointer' }}
                    onMouseMove={(ev) =>
                      setTip({
                        x: ev.clientX,
                        y: ev.clientY,
                        content: `${pr.label} Moderat: ${fmtInt(pr.mod)} (Rentang ${fmtInt(pr.lo)} – ${fmtInt(pr.hi)})`,
                      })
                    }
                    onMouseLeave={() => setTip(null)}
                  />
                  {showPointLabels ? (
                    <text
                      x={cx}
                      y={cy - 10}
                      textAnchor="middle"
                      fontSize="10.5"
                      fontWeight="700"
                      fill="var(--violet)"
                      className="num"
                      style={{ paintOrder: 'stroke', stroke: 'var(--bg-card)', strokeWidth: 3.5 }}
                    >
                      {fmtInt(pr.mod)}
                    </text>
                  ) : null}
                  <text x={cx} y={H - 10} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="var(--violet)">
                    {pr.label}
                  </text>
                </g>
              );
            })
          : null}
      </svg>
      <FloatingTip tip={tip} />
    </div>
  );
}

interface LabelBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

function overlapArea(a: LabelBox, b: LabelBox): number {
  const ox = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
  const oy = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  return ox * oy;
}

export function RiskScatterChart({
  points,
  onSelect,
}: {
  points: Array<{
    key: string;
    label: string;
    netPct: number;
    churnRate: number;
    color: string;
    riskCat: string;
    tier?: string;
    quadrantDesc?: string;
  }>;
  onSelect?: (key: string) => void;
}) {
  const [tip, setTip] = useState<TooltipState | null>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const W = useContainerWidth(boxRef, 720);
  const H = 390;

  if (!points.length) return null;

  const padL = 58;
  const padR = 26;
  const padT = 26;
  const padB = 46;
  const plotW = Math.max(160, W - padL - padR);
  const plotH = Math.max(140, H - padT - padB);

  const xs = points.map((p) => p.netPct);
  const ys = points.map((p) => p.churnRate);
  const absX = Math.max(0.6, ...xs.map((x) => Math.abs(x)));
  const xHalf = niceZeroMax(absX * 1.15, 2).max;
  const minX = -xHalf;
  const maxX = xHalf;
  const xTicks = [-xHalf, -xHalf / 2, 0, xHalf / 2, xHalf];

  const { max: maxY, ticks: yTicks } = niceZeroMax(Math.max(1, ...ys) * 1.12, 4);

  const sortedY = [...ys].sort((a, b) => a - b);
  const mid = Math.floor(sortedY.length / 2);
  const medY = sortedY.length % 2 === 0 ? (sortedY[mid - 1] + sortedY[mid]) / 2 : sortedY[mid];

  const toX = (x: number) => padL + ((x - minX) / Math.max(0.01, maxX - minX)) * plotW;
  const toY = (y: number) => padT + (1 - y / Math.max(0.01, maxY)) * plotH;
  const zeroX = toX(0);
  const medYpx = toY(medY);

  // Greedy 2D anti-overlap label placement
  const cornerReserved: LabelBox[] = [
    { x: padL + 4, y: padT + 4, w: 124, h: 20 },
    { x: W - padR - 128, y: padT + 4, w: 124, h: 20 },
    { x: padL + 4, y: H - padB - 24, w: 132, h: 20 },
    { x: W - padR - 148, y: H - padB - 24, w: 144, h: 20 },
  ];
  const pointBoxes: LabelBox[] = points.map((p) => ({
    x: toX(p.netPct) - 8,
    y: toY(p.churnRate) - 8,
    w: 16,
    h: 16,
  }));

  const placedLabels: Array<{
    point: (typeof points)[number];
    cx: number;
    cy: number;
    lx: number;
    ly: number;
    anchor: 'start' | 'middle' | 'end';
    dist: number;
  }> = [];
  const occupied: LabelBox[] = [...cornerReserved, ...pointBoxes];

  const orderedPoints = [...points].sort((a, b) => b.churnRate - a.churnRate || a.netPct - b.netPct);
  const dirs = [
    { dx: 0, dy: -1, anchor: 'middle' as const },
    { dx: 1, dy: 0, anchor: 'start' as const },
    { dx: -1, dy: 0, anchor: 'end' as const },
    { dx: 0, dy: 1, anchor: 'middle' as const },
    { dx: 0.8, dy: -0.8, anchor: 'start' as const },
    { dx: -0.8, dy: -0.8, anchor: 'end' as const },
    { dx: 0.8, dy: 0.8, anchor: 'start' as const },
    { dx: -0.8, dy: 0.8, anchor: 'end' as const },
  ];

  for (const p of orderedPoints) {
    const cx = toX(p.netPct);
    const cy = toY(p.churnRate);
    const shortLabel = p.label.length > 15 ? `${p.label.slice(0, 14)}…` : p.label;
    const tw = shortLabel.length * 6.1 + 8;
    const th = 14;

    let best = { lx: cx, ly: cy - 12, anchor: 'middle' as 'start' | 'middle' | 'end', dist: 12, penalty: Infinity, box: { x: cx - tw / 2, y: cy - 22, w: tw, h: th } };
    const radii = [12, 22, 34];

    for (const r of radii) {
      for (const dir of dirs) {
        const lxRaw = cx + dir.dx * r;
        const lyRaw = cy + dir.dy * r + (dir.dy > 0 ? 8 : dir.dy < 0 ? -2 : 3);
        const boxX = dir.anchor === 'start' ? lxRaw : dir.anchor === 'end' ? lxRaw - tw : lxRaw - tw / 2;
        const boxY = lyRaw - 10;

        // Clamp inside plot area
        const clampedX = Math.max(padL + 3, Math.min(W - padR - tw - 3, boxX));
        const clampedY = Math.max(padT + 3, Math.min(H - padB - th - 3, boxY));
        const candBox: LabelBox = { x: clampedX, y: clampedY, w: tw, h: th };

        let penalty = r * 0.15;
        penalty += Math.abs(clampedX - boxX) * 4 + Math.abs(clampedY - boxY) * 4;
        for (const occ of occupied) {
          penalty += overlapArea(candBox, occ) * 25;
        }
        const finalLx =
          dir.anchor === 'start'
            ? clampedX
            : dir.anchor === 'end'
              ? clampedX + tw
              : clampedX + tw / 2;
        const finalLy = clampedY + 10;
        const dist = Math.hypot(finalLx - cx, finalLy - 4 - cy);

        if (penalty < best.penalty) {
          best = { lx: finalLx, ly: finalLy, anchor: dir.anchor, dist, penalty, box: candBox };
        }
      }
      if (best.penalty < 3.5) break;
    }

    occupied.push(best.box);
    placedLabels.push({ point: { ...p, label: shortLabel }, cx, cy, lx: best.lx, ly: best.ly, anchor: best.anchor, dist: best.dist });
  }

  return (
    <div ref={boxRef} className="chart-frame" style={{ maxWidth: 780, margin: '0 auto' }}>
      <div className="chart-legend" style={{ marginBottom: 6, flexWrap: 'wrap' }}>
        <span><i className="legend-dot" style={{ background: '#C62828' }} />Perubahan tinggi</span>
        <span><i className="legend-dot" style={{ background: '#ED6C02' }} />Perubahan sedang</span>
        <span><i className="legend-dot" style={{ background: '#107C41' }} />Perubahan rendah</span>
        <span style={{ marginLeft: 'auto' }}>Median laju mutasi: {fmtDec1(medY)}%</span>
      </div>

      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ display: 'block', overflow: 'visible' }}>
        {/* Quadrant soft tint backgrounds */}
        <rect x={padL} y={padT} width={Math.max(0, zeroX - padL)} height={Math.max(0, medYpx - padT)} fill="var(--crimson)" opacity="0.04" />
        <rect x={zeroX} y={padT} width={Math.max(0, W - padR - zeroX)} height={Math.max(0, medYpx - padT)} fill="var(--amber)" opacity="0.045" />
        <rect x={padL} y={medYpx} width={Math.max(0, zeroX - padL)} height={Math.max(0, H - padB - medYpx)} fill="var(--blue)" opacity="0.03" />
        <rect x={zeroX} y={medYpx} width={Math.max(0, W - padR - zeroX)} height={Math.max(0, H - padB - medYpx)} fill="var(--emerald)" opacity="0.04" />

        {/* Subtle gridlines & ticks */}
        {yTicks.map((v) => (
          <g key={`y-${v}`}>
            <line x1={padL} y1={toY(v)} x2={W - padR} y2={toY(v)} stroke="var(--border)" strokeDasharray="3 3" />
            <text x={padL - 8} y={toY(v) + 3.5} textAnchor="end" fontSize="10" fill="var(--ink-muted)" className="num">
              {fmtDec1(v)}%
            </text>
          </g>
        ))}
        {xTicks.map((v) => (
          <g key={`x-${v}`}>
            <line x1={toX(v)} y1={padT} x2={toX(v)} y2={H - padB} stroke="var(--border)" strokeDasharray="3 3" />
            <text x={toX(v)} y={H - padB + 16} textAnchor="middle" fontSize="10" fill="var(--ink-muted)" className="num">
              {v === 0 ? '0%' : `${v > 0 ? '+' : ''}${fmtDec1(v)}%`}
            </text>
          </g>
        ))}

        {/* Outer plot border + quadrant dividers */}
        <rect x={padL} y={padT} width={plotW} height={plotH} fill="none" stroke="var(--border-strong)" rx="6" />
        <line x1={zeroX} y1={padT} x2={zeroX} y2={H - padB} stroke="var(--border-strong)" strokeWidth="1.3" strokeDasharray="4 3" />
        <line x1={padL} y1={medYpx} x2={W - padR} y2={medYpx} stroke="var(--border-strong)" strokeWidth="1.3" strokeDasharray="4 3" />

        {/* Corner Quadrant Badges */}
        <text x={padL + 8} y={padT + 15} textAnchor="start" fontSize="9.5" fontWeight="700" fill="var(--crimson)">
          Q2 · Tinggi, berkurang
        </text>
        <text x={W - padR - 8} y={padT + 15} textAnchor="end" fontSize="9.5" fontWeight="700" fill="var(--amber)">
          Q1 · Tinggi, bertambah
        </text>
        <text x={padL + 8} y={H - padB - 8} textAnchor="start" fontSize="9.5" fontWeight="700" fill="var(--blue)">
          Q3 · Rendah, berkurang
        </text>
        <text x={W - padR - 8} y={H - padB - 8} textAnchor="end" fontSize="9.5" fontWeight="700" fill="var(--emerald)">
          Q4 · Rendah, tetap/naik
        </text>

        {/* Leader lines + point labels + circles */}
        {placedLabels.map((item) => {
          const p = item.point;
          return (
            <g
              key={p.key}
              style={{ cursor: onSelect ? 'pointer' : 'default' }}
              onClick={() => onSelect?.(p.key)}
            >
              {item.dist > 17 ? (
                <line
                  x1={item.cx}
                  y1={item.cy}
                  x2={item.lx}
                  y2={item.ly - 3}
                  stroke="var(--border-strong)"
                  strokeWidth="1"
                />
              ) : null}
              <circle
                cx={item.cx}
                cy={item.cy}
                r="6"
                fill={p.color || 'var(--blue)'}
                stroke="var(--bg-card)"
                strokeWidth="2"
                onMouseMove={(ev) =>
                  setTip({
                    x: ev.clientX,
                    y: ev.clientY,
                    content: (
                      <div>
                        <strong>{p.label}</strong>
                        <div>{p.tier || p.riskCat} ({p.riskCat})</div>
                        <div>Laju Mutasi: {fmtDec1(p.churnRate)}% · Selisih Bersih: {fmtDec1(p.netPct)}%</div>
                        {p.quadrantDesc ? <div style={{ opacity: 0.85, marginTop: 2 }}>{p.quadrantDesc}</div> : null}
                      </div>
                    ),
                  })
                }
                onMouseLeave={() => setTip(null)}
              />
              <text
                x={item.lx}
                y={item.ly}
                textAnchor={item.anchor}
                fontSize="10"
                fontWeight="650"
                fill="var(--ink)"
                style={{ paintOrder: 'stroke', stroke: 'var(--bg-card)', strokeWidth: 3.5, pointerEvents: 'none' }}
              >
                {p.label}
              </text>
            </g>
          );
        })}

        {/* Axis Titles */}
        <text x={padL + plotW / 2} y={H - 8} textAnchor="middle" fontSize="10.5" fontWeight="600" fill="var(--ink-soft)">
          Selisih Bersih (% terhadap Pemilih Awal)
        </text>
        <text
          x="15"
          y={padT + plotH / 2}
          textAnchor="middle"
          fontSize="10.5"
          fontWeight="600"
          fill="var(--ink-soft)"
          transform={`rotate(-90 15 ${padT + plotH / 2})`}
        >
          Laju Mutasi Kotor (%)
        </text>
      </svg>
      <FloatingTip tip={tip} />
    </div>
  );
}
