"""Example Berkeley Madonna models."""

EXAMPLES = [
  {
    "id": "exponential_decay",
    "name": "Exponential Decay",
    "description": "Simple first-order decay: dA/dt = -k*A",
    "equations": """METHOD RK4
STARTTIME = 0
STOPTIME = 10
DT = 0.05

k = 0.3

INIT A = 100
d/dt(A) = -k * A

DISPLAY A, k""",
  },
  {
    "id": "logistic_growth",
    "name": "Logistic Growth",
    "description": "Logistic population model with carrying capacity K",
    "equations": """METHOD RK4
STARTTIME = 0
STOPTIME = 50
DT = 0.1

r = 0.5
K = 1000

INIT N = 10
d/dt(N) = r * N * (1 - N / K)

DISPLAY N, r, K""",
  },
  {
    "id": "predator_prey",
    "name": "Lotka-Volterra (Predator-Prey)",
    "description": "Classic predator-prey oscillations",
    "equations": """METHOD RK4
STARTTIME = 0
STOPTIME = 30
DT = 0.02

a = 1.0
b = 0.1
c = 0.02
d = 0.5

INIT prey = 40
INIT predator = 9

d/dt(prey) = a * prey - b * prey * predator
d/dt(predator) = c * prey * predator - d * predator

DISPLAY prey, predator""",
  },
  {
    "id": "harmonic_oscillator",
    "name": "Harmonic Oscillator (Prime Notation)",
    "description": "Second-order ODE using x'' notation",
    "equations": """METHOD RK4
STARTTIME = 0
STOPTIME = 20
DT = 0.02

omega = 2

INIT x = 1
INIT x' = 0

x'' = -omega^2 * x

DISPLAY x, x'""",
  },
  {
    "id": "sir_epidemic",
    "name": "SIR Epidemic Model",
    "description": "Susceptible-Infected-Recovered compartment model",
    "equations": """METHOD RK4
STARTTIME = 0
STOPTIME = 160
DT = 0.5

beta = 0.3
gamma = 0.1
N = 1000

INIT S = 999
INIT I = 1
INIT R = 0

d/dt(S) = -beta * S * I / N
d/dt(I) = beta * S * I / N - gamma * I
d/dt(R) = gamma * I

DISPLAY S, I, R""",
  },
  {
    "id": "pharmacokinetics",
    "name": "One-Compartment PK",
    "description": "IV bolus with first-order elimination",
    "equations": """METHOD RK4
STARTTIME = 0
STOPTIME = 24
DT = 0.05

Dose = 100
V = 10
kel = 0.15

INIT C = Dose / V
d/dt(C) = -kel * C

DISPLAY C""",
  },
]
