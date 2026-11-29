"""El modelo de Huanuco como datos (no como numeros sueltos en el codigo).

Reconstruccion de las bases del hackaton a partir de la visita de 1549 a los chupaychu:
- servicios estatales: (800 + 700) + 500 = 2,000
- servicios locales:   (800 + 580) + 500 = 1,880 (seis grupos de servicios locales: la pista oficial)
- total: 3,880, dentro de una unidad de 4,000 unidades domesticas (tawa waranqa).
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Block:
    name: str
    targets: tuple  # cortes en el orden escrito en el modelo (solo desempate)
    n_groups: int | None  # None = numero de grupos libre
    pairing: str

    @property
    def total(self) -> int:
        return sum(self.targets)


@dataclass(frozen=True)
class HuanucoModel:
    local: Block = Block("servicios locales", (800, 580, 500), 6, "(800 + 580) + 500")
    state: Block = Block("servicios estatales", (800, 700, 500), None, "(800 + 700) + 500")
    unit: int = 4000
    max_state_groups: int = 6
    max_gap_groups: int = 1
    hierarchy_targets: tuple = field(default=(800, 700, 580, 500, 1500, 1380, 2000, 1880, 3880))

    @property
    def total(self) -> int:
        return self.local.total + self.state.total


MODEL = HuanucoModel()

# Pesos del estadistico T: cada componente es visible en la app y en results/
T_WEIGHTS = {"local": 3.0, "state": 2.0, "hierarchy": 1.0, "structure": 1.0, "penalty": -1.0}

# Ajuste de un bloque: 1 - E / FIT_LIMIT, recortado a [0, 1], con E = error relativo maximo de sus 3 cortes.
# Exacto = 1, 5 % = 0.8, 12.5 % = 0.5 y desde 25 % vale 0: un quipu que no se acerca al modelo no suma evidencia.
FIT_LIMIT = 0.25

TOLERANCE_BANDS = {"exacto": 0.0, "1%": 0.01, "5%": 0.05}
