import { useState } from "react";
import type { Projection } from "./contract";

/** Display a schematic update. Both resize handles control the same inner dimension. */
export function MatrixDiagram({
  row,
  rank,
  max,
  preview,
  commit,
}: {
  row: Projection;
  rank: number;
  max: number;
  preview: (r: number | null) => void;
  commit: (r: number) => void;
}) {
  const [m, n] = row.shape;
  const [focus, highlight] = useState("");
  const [teach, toggle] = useState(false);
  const [cell, setCell] = useState([1, 2]);
  const size = 16 + (72 * Math.log2(rank)) / Math.log2(Math.max(2, max));
  function matrix(
    key: string,
    x: number,
    y: number,
    w: number,
    h: number,
    color: string,
    dimensions: string,
    description: string,
  ) {
    const width = key === "B" ? 3 : 9,
      height = key === "A" ? 3 : 7;
    return (
      <g
        key={key}
        tabIndex={0}
        aria-label={description}
        onFocus={() => highlight(dimensions)}
        onBlur={() => highlight("")}
        onMouseEnter={() => highlight(dimensions)}
        onMouseLeave={() => highlight("")}
      >
        <title>{description}</title>
        <path
          d={`M${x + 5} ${y - 3}h-10v${h + 6}h10 M${x + w - 5} ${y - 3}h10v${h + 6}h-10`}
          fill="none"
          stroke={color}
          strokeWidth="2"
          strokeDasharray={key === "ΔW" ? "5 4" : undefined}
        />
        {Array.from({ length: width * height }, (_, i) => {
          const a = Math.floor(i / width),
            b = i % width;
          const lit =
            teach &&
            ((key === "A" && b === cell[1]) ||
              (key === "B" && a === cell[0]) ||
              (key === "ΔW" && a === cell[0] && b === cell[1]));
          return (
            <rect
              key={i}
              x={x + (b * w) / width + 1}
              y={y + (a * h) / height + 1}
              width={w / width - 2}
              height={h / height - 2}
              rx={2}
              fill={color}
              opacity={lit ? 1 : key === "ΔW" ? 0.09 : teach ? 0.24 : 0.65}
              onPointerEnter={() => {
                if (teach && key === "ΔW") setCell([a, b]);
              }}
              onClick={() => {
                if (teach && key === "ΔW") setCell([a, b]);
              }}
            />
          );
        })}
        <text x={x + w / 2} y={y + h + 23} fill={color}>
          {key}
        </text>
      </g>
    );
  }
  function label(dim: string, x: number, y: number, value: number) {
    return (
      <text
        x={x}
        y={y}
        tabIndex={0}
        onFocus={() => highlight(dim)}
        onBlur={() => highlight("")}
        onMouseEnter={() => highlight(dim)}
        onMouseLeave={() => highlight("")}
        fill={focus.includes(dim) ? "var(--mint)" : "var(--text)"}
        fontWeight={focus.includes(dim) ? 700 : 400}
      >
        {dim} = {value}
      </text>
    );
  }
  function handle(horizontal: boolean) {
    function read(e: React.PointerEvent<SVGRectElement>) {
      const point = e.currentTarget.ownerSVGElement?.getScreenCTM()?.inverse();
      if (!point) return rank;
      const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(point);
      const width = horizontal ? p.x - 300 : p.y - 25;
      return Math.max(
        1,
        Math.min(
          max,
          Math.round(Math.pow(Math.max(2, max), (width - 16) / 72)),
        ),
      );
    }
    return (
      <rect
        x={horizontal ? 300 + size : 455}
        y={horizontal ? 150 : 25 + size}
        width={horizontal ? 12 : 140}
        height={horizontal ? 140 : 12}
        rx={5}
        fill="var(--mint)"
        opacity=".6"
        style={{
          touchAction: "none",
          cursor: horizontal ? "ew-resize" : "ns-resize",
        }}
        onPointerDown={(e) => e.currentTarget.setPointerCapture(e.pointerId)}
        onPointerMove={(e) => {
          if (e.currentTarget.hasPointerCapture(e.pointerId)) preview(read(e));
        }}
        onPointerCancel={() => preview(null)}
        onPointerUp={(e) => {
          if (e.currentTarget.hasPointerCapture(e.pointerId)) commit(read(e));
        }}
      />
    );
  }
  return (
    <>
      <svg
        viewBox="0 0 696 355"
        className="lora-diagram"
        textAnchor="middle"
        fill="var(--text)"
        aria-label="Frozen weights plus scaled low-rank update"
      >
        {matrix(
          "W₀",
          70,
          150,
          140,
          140,
          "var(--sub)",
          "mn",
          `Frozen · ${m} × ${n} · ${m * n} parameters`,
        )}
        {matrix(
          "B",
          300,
          150,
          size,
          140,
          "var(--mint)",
          "mr",
          `Trainable B · ${m} × ${rank} · ${m * rank} parameters`,
        )}
        {matrix(
          "A",
          455,
          25,
          140,
          size,
          "var(--mint)",
          "rn",
          `Trainable A · ${rank} × ${n} · ${rank * n} parameters`,
        )}
        {matrix(
          "ΔW",
          455,
          150,
          140,
          140,
          "var(--val)",
          "mn",
          "Implicit update · no additional parameters",
        )}
        {label("m", 34, 222, m)}
        {label("n", 140, 133, n)}
        {label("n", 525, 15, n)}
        {label("r", 645, 32 + size / 2, rank)}
        {label("r", 300 + size / 2, 337, rank)}
        {label("n", 525, 337, n)}
        {label("m", 646, 222, m)}
        <text x={255} y={225}>
          + α/r ·
        </text>
        <text x={422} y={137} fontSize={24}>
          ×
        </text>
        {handle(true)}
        {handle(false)}
      </svg>
      <p>
        W = W₀ + (α/r) BA · ({m} × {rank}) × ({rank} × {n}) → {m} × {n} ·
        schematic
      </p>
      <details onToggle={(e) => toggle(e.currentTarget.open)}>
        <summary>Explain matrix multiplication</summary>
        <p>
          Each update cell combines a row of B with a column of A: ΔWᵢⱼ = (α/r)
          Σₖ Bᵢₖ Aₖⱼ. Highlighted cells illustrate indices, not learned values.
        </p>
        {["Row", "Column"].map((name, i) => (
          <label key={name}>
            {name}
            <input
              type="range"
              min={0}
              max={i ? 8 : 6}
              value={cell[i]}
              onChange={(e) =>
                setCell(
                  cell.map((v, j) => (j === i ? Number(e.target.value) : v)),
                )
              }
            />
          </label>
        ))}
      </details>
    </>
  );
}
