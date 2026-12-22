**Modelo conceptual**

Um tubo circular cheio representa a fratura numa camada. O eixo e a base ficam 15 e 20 m abaixo da carga inicial. Norte e sul são impermeáveis. Cargas iguais em $x$ = ±595 m (1 200 × 1 200 m) dão o estado inicial estacionário. Recarga nula. Apenas WELL em P extrai água.

O rebaixamento refere-se à carga inicial local. P é um nó. Excluem-se perdas e armazenamento no poço e gradientes verticais.

P Bomba　 /　 C Medição na conduta　 /　 M Medição na matriz

**Modelo matemático**

O MODFLOW aplica a lei de Darcy na matriz. A formulação geral admite escoamento 3D. Aqui uma camada resolve o escoamento horizontal. O CFPv2 resolve a equação 1D de Darcy–Weisbach na conduta cheia. O fator $f$ depende do regime. A tortuosidade $\tau$ alonga o percurso. A condutância $C_{\mathrm{wall}}$ liga as cargas.

$$
\mathbf{q}_{\mathrm m}=-\mathbf{K}\nabla h_{\mathrm m},\qquad
Q_x=C_{\mathrm{wall}}\,(h_{\mathrm{m}}-h_{\mathrm{c}})
$$

Transferência de água / $Q_x$ [m³/s], $C_{\mathrm{wall}}$ [m²/s], $h_{\mathrm m}$, $h_{\mathrm c}$ [m]. A transferência positiva vai da matriz para a conduta. A saída nodal de CFP usa o sinal oposto.

$$
h_i-h_j=f\,\frac{\tau L_{ij}}{D}\,\frac{v\lvert v\rvert}{2g},
\qquad v=\frac{4Q_{ij}}{\pi D^2}
$$

**Laminar** / Hagen–Poiseuille ($f=64/\mathrm{Re}$)　 **Turbulento** / Colebrook–White

$$
s(t)=h(0)-h(t),\qquad T=K b,\qquad \mathrm{Re}=\frac{|v|D}{\nu}
$$

[MODFLOW-2005 (USGS 6–A16)](https://pubs.usgs.gov/publication/tm6A16) / [CFP (USGS 6–A24)](https://pubs.usgs.gov/publication/tm6A24) / [CFP2 (USGS 6–A60, Appendix 8)](https://pubs.usgs.gov/tm/06/a60/tm6A60_appendix8.pdf)

**Geometria inicial**

**Malha** / 1 200 × 1 200 m / 61 × 51 × 1 / $\Delta x$ = 10–20 m / $\Delta y$ = 5–77.5 m  
**Carga fixa** / $h_0$ = +0.001 m / $x$ = ±595 m  
**Conduta** / −240 m ≤ $x$ ≤ +240 m / $y$ = 0 m / $z_{\mathrm{c}}=h_0$ − 15 m  
**Matriz** / $z_{\mathrm{bot}}=h_0$ − 20 m / $z_{\mathrm{top}}=h_0$ + 10 m  
**Aquífero confinado** / $z_{\mathrm{top}}=h_0$ − 2 m / $S$ = 18 m × $S_s$
