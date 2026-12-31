/** SVG resolves these tokens live, including system theme changes without a redraw. */
export const chartTooltip = {
  renderMode: "richText",
  confine: true,
  backgroundColor: "var(--panel)",
  borderColor: "var(--edge)",
  textStyle: { color: "var(--text)", fontSize: 13 },
} as const;
