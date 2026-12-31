export function GradientContribution({
  values,
  focus,
}: {
  values: Map<string, number | undefined>;
  focus: (name: string) => void;
}) {
  const ranked = [...values]
    .flatMap(([name, v]) => (v == null ? [] : [{ name, v }]))
    .sort((a, b) => b.v - a.v);
  return (
    <div>
      <p>Fraction of squared gradient norm · not model importance</p>
      {!ranked.length && "Unavailable · incomplete coverage or zero total"}
      {ranked.map(({ name, v }) => (
        <div key={name}>
          <button onClick={() => focus(name)}>{name}</button>{" "}
          <meter min={0} max={1} value={v} /> {(100 * v).toFixed(3)}%
        </div>
      ))}
    </div>
  );
}
