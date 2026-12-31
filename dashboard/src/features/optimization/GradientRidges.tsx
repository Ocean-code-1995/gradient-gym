import type { Tensor } from "./frames";
const positive = Array.from({ length: 16 }, (_, i) => 2 ** (i - 23));
const edges = [
  -Infinity,
  ...positive.map((x) => -x).reverse(),
  0,
  ...positive,
  Infinity,
];
export function bins(row: Tensor) {
  const counts = row.histogram ?? [];
  return [...counts.slice(0, 17), counts[34] ?? 0, ...counts.slice(17, 34)].map(
    (count, i) => {
      const j = i > 17 ? i - 1 : i;
      return {
        count,
        share: count / (row.sample_size || 1),
        label:
          i === 17
            ? "Exact zero"
            : (i === 18 ? "(" : "[") +
              edges[j]?.toPrecision(4) +
              ", " +
              edges[j + 1]?.toPrecision(4) +
              ")",
      };
    },
  );
}
export function Ridge({ row, density }: { row: Tensor; density: boolean }) {
  const values = bins(row);
  return (
    <svg
      width="100%"
      height="48"
      viewBox="0 0 350 48"
      preserveAspectRatio="none"
      role="img"
      aria-label={"Sample shares · " + row.name}
    >
      <path d="M175 0V48 M0 47H350" stroke="currentColor" opacity=".4" />
      {values.map(({ count, share, label }, i) => (
        <rect
          key={i}
          x={i * 10}
          width="10"
          y={density ? 0 : 47 - share * 47}
          height={density ? 47 : share * 47}
          fill={i === 17 ? "#b698fc" : "var(--mint)"}
          opacity={density ? Math.sqrt(share) : 0.7}
        >
          <title>
            {label} · {count} / {row.sample_size} · {(share * 100).toFixed(2)}%
          </title>
        </rect>
      ))}
      {!density && (
        <polyline
          points={values
            .map(({ share }, i) => [i * 10 + 5, 47 - share * 47].join(","))
            .join(" ")}
          stroke="currentColor"
          fill="none"
        />
      )}
    </svg>
  );
}
