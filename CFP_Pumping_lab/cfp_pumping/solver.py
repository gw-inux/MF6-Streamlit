"""One checked set of user-editable iteration controls for PCG and CFP mode 1."""

from dataclasses import dataclass, fields
from math import isfinite


@dataclass(frozen=True)
class Solver:
    mxiter: int = 500
    iter1: int = 250
    hclose: float = 1e-8
    rclose: float = 1e-8
    pcg_relax: float = 1.0
    damp: float = 1.0
    iprpcg: int = 0
    mutpcg: int = 1  # Print one PCG summary per step for the Solver view.
    epsilon: float = 1e-10
    niter: int = 500
    cfp_relax: float = 0.99
    p_nr: int = 0

    def check(self):
        for item in fields(self):
            k = item.name
            value = getattr(self, k)
            lower, upper = LIMITS[k]
            valid_type = (
                type(value) is int if item.type is int else type(value) in (float, int)
            )
            if not valid_type or not lower <= value <= upper or not isfinite(value):
                raise ValueError(f"{label(k)}   [{lower:g}, {upper:g}]")

    def blocks(self):
        """Two PCG records, then EPSILON, NITER, RELAX and P_NR in pump.cfp."""
        self.check()
        pcg = (
            f"{self.mxiter} {self.iter1} 1 0\n"
            f"{self.hclose} {self.rclose} {self.pcg_relax} 0 {self.iprpcg} {self.mutpcg} {self.damp}"
        )
        cfp = f"{self.epsilon}\n{self.niter}\n{self.cfp_relax}\n{self.p_nr}"
        return pcg, cfp

    @classmethod
    def from_blocks(cls, pcg, cfp):
        """Accept numeric solver records only. File references are never executed."""

        def rows(text, sizes, filename):
            values = [
                s.split()
                for s in text.splitlines()
                if s.strip() and not s.lstrip().startswith("#")
            ]
            if [len(row) for row in values] != sizes:
                raise ValueError(filename + " / " + " + ".join(map(str, sizes)))
            return values

        def number(s):
            return float(s.lower().replace("d", "e"))

        a, b = rows(pcg, [4, 7], "pump.pcg")
        c = [row[0] for row in rows(cfp, [1, 1, 1, 1], "pump.cfp")]
        if (int(a[2]), int(a[3]), int(b[3])) != (1, 0, 0):
            raise ValueError("NPCOND = 1, IHCOFADD = 0, NBPOL = 0")
        result = cls(
            mxiter=int(a[0]),
            iter1=int(a[1]),
            hclose=number(b[0]),
            rclose=number(b[1]),
            pcg_relax=number(b[2]),
            iprpcg=int(b[4]),
            mutpcg=int(b[5]),
            damp=number(b[6]),
            epsilon=number(c[0]),
            niter=int(c[1]),
            cfp_relax=number(c[2]),
            p_nr=int(c[3]),
        )
        result.check()
        return result


# UI ranges. These apply to the editable records as well as the form.
LIMITS = {
    "mxiter": (1, 3000),
    "iter1": (1, 3000),
    "hclose": (1e-12, 1e-3),
    "rclose": (1e-14, 1e-4),
    "pcg_relax": (0.0, 1.0),
    "damp": (0.01, 1.0),
    "iprpcg": (0, 9999),
    "mutpcg": (0, 2),
    "epsilon": (1e-14, 1e-5),
    "niter": (1, 3000),
    "cfp_relax": (0.01, 1.0),
    "p_nr": (0, 1),
}


def label(key):
    return {
        "pcg_relax": "PCG RELAX",
        "cfp_relax": "CFP RELAX",
        "hclose": "HCLOSE [m]",
        "rclose": "RCLOSE [m³/s]",
        "epsilon": "EPSILON [m]",
    }.get(key, key.upper())
