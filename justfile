# Launch the service and dashboard together
run:
  #!/usr/bin/env bash
  (cd service && uv run fastapi dev) &
  (cd dashboard && npm run dev)
