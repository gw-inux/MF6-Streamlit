**Conceptual model**

The fracture is represented by a full circular pipe in one aquifer layer. The pipe centre lies 15 m below the initial head and the base 20 m below it. The upper and lower map edges have no flow. Equal heads at $x$ = ±595 m (1 200 × 1 200 m) give a steady initial state. Recharge is zero. Only the CFP WELL at P withdraws water.

**Interpretation**

Drawdown is measured relative to the local steady head. P is a pipe node. The model omits well losses, wellbore storage and vertical gradients.

P Pump　 /　 C Conduit observation　 /　 M Matrix observation

**Mathematical model**

MODFLOW solves groundwater flow in the matrix using Darcy’s law. The general equation permits 3D flow. Here a single layer resolves horizontal flow only. CFPv2 solves the one-dimensional Darcy–Weisbach equation along the full conduit. The friction factor $f$ depends on the flow regime. Tortuosity $\tau$ increases the effective length. Wall conductance $C_{\mathrm{wall}}$ links the two heads.

$$
\mathbf{q}_{\mathrm m}=-\mathbf{K}\nabla h_{\mathrm m},\qquad
Q_x=C_{\mathrm{wall}}\,(h_{\mathrm{m}}-h_{\mathrm{c}})
$$

Water transfer / $Q_x$ [m³/s], $C_{\mathrm{wall}}$ [m²/s], $h_{\mathrm m}$, $h_{\mathrm c}$ [m]. Positive transfer enters the conduit from the matrix. CFP node output uses the opposite sign.

$$
h_i-h_j=f\,\frac{\tau L_{ij}}{D}\,\frac{v\lvert v\rvert}{2g},
\qquad v=\frac{4Q_{ij}}{\pi D^2}
$$

**Laminar** / Hagen–Poiseuille ($f=64/\mathrm{Re}$)　 **Turbulent** / Colebrook–White

$$
s(t)=h(0)-h(t),\qquad T=K b,\qquad \mathrm{Re}=\frac{|v|D}{\nu}
$$

[MODFLOW-2005 (USGS 6–A16)](https://pubs.usgs.gov/publication/tm6A16) / [CFP (USGS 6–A24)](https://pubs.usgs.gov/publication/tm6A24) / [CFP2 (USGS 6–A60, Appendix 8)](https://pubs.usgs.gov/tm/06/a60/tm6A60_appendix8.pdf)

**Initial geometry**

**Grid** / 1 200 × 1 200 m / 61 × 51 × 1 / $\Delta x$ = 10–20 m / $\Delta y$ = 5–77.5 m  
**Specified head** / $h_0$ = +0.001 m / $x$ = ±595 m  
**Conduit** / −240 m ≤ $x$ ≤ +240 m / $y$ = 0 m / $z_{\mathrm{c}}=h_0$ − 15 m  
**Matrix** / $z_{\mathrm{bot}}=h_0$ − 20 m / $z_{\mathrm{top}}=h_0$ + 10 m  
**Confined matrix** / $z_{\mathrm{top}}=h_0$ − 2 m / $S$ = 18 m × $S_s$
