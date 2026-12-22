**Modelo conceptual**

Un tubo circular lleno representa la fractura en una capa. Su eje y la base están a 15 y 20 m bajo la carga inicial. Norte y sur son impermeables. Cargas iguales en $x$ = ±595 m (1 200 × 1 200 m) producen un estado inicial estacionario. La recarga es nula. Solo extrae el nodo WELL en P.

El descenso se refiere a la carga inicial local. P es un nodo. Se omiten pérdidas y almacenamiento del pozo y gradientes verticales.

P Bomba　 /　 C Medición en el conducto　 /　 M Medición en la matriz

**Modelo matemático**

MODFLOW aplica la ley de Darcy en la matriz. La ecuación general admite flujo 3D. Esta única capa resuelve el flujo horizontal. CFPv2 resuelve la ecuación 1D de Darcy–Weisbach en el conducto lleno. El factor $f$ depende del régimen. La tortuosidad $\tau$ alarga la trayectoria. La conductancia $C_{\mathrm{wall}}$ conecta las cargas.

$$
\mathbf{q}_{\mathrm m}=-\mathbf{K}\nabla h_{\mathrm m},\qquad
Q_x=C_{\mathrm{wall}}\,(h_{\mathrm{m}}-h_{\mathrm{c}})
$$

Transferencia de agua / $Q_x$ [m³/s], $C_{\mathrm{wall}}$ [m²/s], $h_{\mathrm m}$, $h_{\mathrm c}$ [m]. La transferencia positiva va de la matriz al conducto. La salida nodal de CFP usa el signo opuesto.

$$
h_i-h_j=f\,\frac{\tau L_{ij}}{D}\,\frac{v\lvert v\rvert}{2g},
\qquad v=\frac{4Q_{ij}}{\pi D^2}
$$

**Laminar** / Hagen–Poiseuille ($f=64/\mathrm{Re}$)　 **Turbulento** / Colebrook–White

$$
s(t)=h(0)-h(t),\qquad T=K b,\qquad \mathrm{Re}=\frac{|v|D}{\nu}
$$

[MODFLOW-2005 (USGS 6–A16)](https://pubs.usgs.gov/publication/tm6A16) / [CFP (USGS 6–A24)](https://pubs.usgs.gov/publication/tm6A24) / [CFP2 (USGS 6–A60, Appendix 8)](https://pubs.usgs.gov/tm/06/a60/tm6A60_appendix8.pdf)

**Geometría inicial**

**Malla** / 1 200 × 1 200 m / 61 × 51 × 1 / $\Delta x$ = 10–20 m / $\Delta y$ = 5–77.5 m  
**Carga fija** / $h_0$ = +0.001 m / $x$ = ±595 m  
**Conducto** / −240 m ≤ $x$ ≤ +240 m / $y$ = 0 m / $z_{\mathrm{c}}=h_0$ − 15 m  
**Matriz** / $z_{\mathrm{bot}}=h_0$ − 20 m / $z_{\mathrm{top}}=h_0$ + 10 m  
**Acuífero confinado** / $z_{\mathrm{top}}=h_0$ − 2 m / $S$ = 18 m × $S_s$
