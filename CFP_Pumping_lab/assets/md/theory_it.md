**Modello concettuale**

Un tubo circolare pieno rappresenta la frattura in uno strato. Asse e fondo sono 15 e 20 m sotto il carico iniziale. Nord e sud sono impermeabili. Carichi uguali a $x$ = ±595 m (1 200 × 1 200 m) danno lo stato iniziale stazionario. Ricarica nulla. Solo WELL in P preleva acqua.

L’abbassamento è relativo al carico iniziale locale. P è un nodo. Si trascurano perdite e accumulo nel pozzo e gradienti verticali.

P Pompa　 /　 C Misura nel condotto　 /　 M Misura nella matrice

**Modello matematico**

MODFLOW applica la legge di Darcy nella matrice. La formulazione generale consente il flusso 3D. Qui un solo strato risolve il flusso orizzontale. CFPv2 risolve l’equazione 1D di Darcy–Weisbach nel condotto pieno. Il coefficiente $f$ dipende dal regime. La tortuosità $\tau$ allunga il percorso. La conduttanza $C_{\mathrm{wall}}$ collega i carichi.

$$
\mathbf{q}_{\mathrm m}=-\mathbf{K}\nabla h_{\mathrm m},\qquad
Q_x=C_{\mathrm{wall}}\,(h_{\mathrm{m}}-h_{\mathrm{c}})
$$

Trasferimento d’acqua / $Q_x$ [m³/s], $C_{\mathrm{wall}}$ [m²/s], $h_{\mathrm m}$, $h_{\mathrm c}$ [m]. Il trasferimento positivo va dalla matrice al condotto. L’uscita nodale CFP ha segno opposto.

$$
h_i-h_j=f\,\frac{\tau L_{ij}}{D}\,\frac{v\lvert v\rvert}{2g},
\qquad v=\frac{4Q_{ij}}{\pi D^2}
$$

**Laminare** / Hagen–Poiseuille ($f=64/\mathrm{Re}$)　 **Turbolento** / Colebrook–White

$$
s(t)=h(0)-h(t),\qquad T=K b,\qquad \mathrm{Re}=\frac{|v|D}{\nu}
$$

[MODFLOW-2005 (USGS 6–A16)](https://pubs.usgs.gov/publication/tm6A16) / [CFP (USGS 6–A24)](https://pubs.usgs.gov/publication/tm6A24) / [CFP2 (USGS 6–A60, Appendix 8)](https://pubs.usgs.gov/tm/06/a60/tm6A60_appendix8.pdf)

**Geometria iniziale**

**Griglia** / 1 200 × 1 200 m / 61 × 51 × 1 / $\Delta x$ = 10–20 m / $\Delta y$ = 5–77.5 m  
**Carico imposto** / $h_0$ = +0.001 m / $x$ = ±595 m  
**Condotto** / −240 m ≤ $x$ ≤ +240 m / $y$ = 0 m / $z_{\mathrm{c}}=h_0$ − 15 m  
**Matrice** / $z_{\mathrm{bot}}=h_0$ − 20 m / $z_{\mathrm{top}}=h_0$ + 10 m  
**Acquifero confinato** / $z_{\mathrm{top}}=h_0$ − 2 m / $S$ = 18 m × $S_s$
