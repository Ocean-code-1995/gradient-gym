# Resource legend and compute review clarity

Awaiting acceptance · Approved in chat for one dashboard PR. No open design questions.

Previously the chart and latest values were disconnected, prices included conversion noise,
and a failed Docker preflight printed JSON. Turn the summaries into the legend and make
review actionable. Keep wire values, backend checks, billing and telemetry unchanged.

- [x] Match label, stroke sample and meter to each series. Toggle with click/keyboard;
      focus or hover to emphasize. Preserve gaps, shared tooltip and measurement table.
- [x] Show $14.10 credits and $0.80/h for 14.095002 and 0.79998; retain meaningful sub-cent rates.
- [x] Explain Docker setup and retry without dispatching a job.
- [x] Run make check and make web with offline fixtures.

Local checks passed: 317 Python tests, 74 dashboard tests and production build.
Browser acceptance pending. No live job submitted.

Manual acceptance: inspect a recorded run in both themes, System and a narrow window.
Tab through CPU/RAM/GPU/GPU VRAM, toggle with Space and verify the plot, tooltip and
latest measurements. Review Standard with Docker stopped; expect setup steps before
confirmation. No submission. After acceptance, update the MBPP handbook guide.
