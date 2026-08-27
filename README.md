# Madonna Web

A web-based differential equation simulator modeled after [Berkeley Madonna](https://www.berkeleymadonna.com/). Write models in Berkeley Madonna equation syntax, run simulations with the same integration methods, adjust parameters with sliders, and overlay observed data on simulation plots.

## Features

### Berkeley Madonna compatibility

- **Equation syntax**: `INIT`, `d/dt()`, `FLOW`, prime notation (`x'' = ...`), `NEXT` difference equations, `LIMIT`, `METHOD`, `DISPLAY`, `RENAME`
- **Integration methods**: Euler, RK2, RK4, Auto (adaptive Cash-Karp RK45), Stiff (Rosenbrock)
- **Built-in parameters**: `STARTTIME`, `STOPTIME`, `DT`, `DTMIN`, `DTMAX`, `TOLERANCE`, `DTOUT`
- **Built-in functions**: `SIN`, `COS`, `EXP`, `LOGN`, `IF ... THEN ... ELSE`, `STEP`, `PULSE`, `MIN`, `MAX`, and more
- **Comments**: semicolon (`;`) and curly-brace (`{ }`) styles
- **Parameter sliders**: interactive sliders like Berkeley Madonna's parameter window

### Observed data overlay (new)

- **Upload CSV** files with time/value columns
- **Add data points manually** for any model variable
- **Overlay observed points** on simulation curves in the graph panel
- Toggle visibility per variable

## Quick start

```bash
chmod +x scripts/dev.sh
./scripts/dev.sh
```

Open http://localhost:5173

### Manual setup

**Backend:**
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

## Example model

```
METHOD RK4
STARTTIME = 0
STOPTIME = 10
DT = 0.05

k = 0.3

INIT A = 100
d/dt(A) = -k * A

DISPLAY A, k
```

## Observed data format

CSV with two columns (time, value). Header row is optional:

```
time,value
0,100
1,74.1
2,54.9
3,40.7
```

## API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/simulate` | POST | Run simulation |
| `/api/parse` | POST | Parse equations |
| `/api/examples` | GET | List example models |
| `/api/upload-data` | POST | Upload observed data CSV |

## Tests

```bash
cd backend && source .venv/bin/activate
pip install pytest
pytest tests/ -v
```

## Architecture

- **Backend** (Python/FastAPI): equation parser, expression evaluator, numerical solvers
- **Frontend** (React/Vite/Chart.js): equation editor, graph, parameter sliders, data overlay panel

## License

MIT
