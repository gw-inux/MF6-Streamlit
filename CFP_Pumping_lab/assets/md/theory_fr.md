**Modèle conceptuel**

Un tube circulaire plein représente la fracture dans une seule couche. Son axe est à 15 m et la base à 20 m sous la charge initiale. Les bords nord et sud sont étanches. Les charges égales à $x$ = ±595 m (1 200 × 1 200 m) donnent un état permanent initial. La recharge est nulle. Seul le nœud WELL en P prélève de l’eau.

Le rabattement se réfère à la charge locale initiale. P est un nœud du conduit. Les pertes de puits, le stockage du puits et les gradients verticaux sont négligés.

P Pompe　 /　 C Mesure dans le conduit　 /　 M Mesure dans la matrice

**Modèle mathématique**

MODFLOW utilise la loi de Darcy pour la matrice. La formulation générale permet un écoulement 3D. Cette couche unique ne résout que les écoulements horizontaux. CFPv2 résout l’équation 1D de Darcy–Weisbach dans le conduit plein. Le coefficient $f$ dépend du régime. La tortuosité $\tau$ allonge le trajet. La conductance $C_{\mathrm{wall}}$ relie les charges.

$$
\mathbf{q}_{\mathrm m}=-\mathbf{K}\nabla h_{\mathrm m},\qquad
Q_x=C_{\mathrm{wall}}\,(h_{\mathrm{m}}-h_{\mathrm{c}})
$$

Transfert d’eau / $Q_x$ [m³/s], $C_{\mathrm{wall}}$ [m²/s], $h_{\mathrm m}$, $h_{\mathrm c}$ [m]. Un transfert positif va de la matrice au conduit. La sortie nodale CFP a le signe opposé.

$$
h_i-h_j=f\,\frac{\tau L_{ij}}{D}\,\frac{v\lvert v\rvert}{2g},
\qquad v=\frac{4Q_{ij}}{\pi D^2}
$$

**Laminaire** / Hagen–Poiseuille ($f=64/\mathrm{Re}$)　 **Turbulent** / Colebrook–White

$$
s(t)=h(0)-h(t),\qquad T=K b,\qquad \mathrm{Re}=\frac{|v|D}{\nu}
$$

[MODFLOW-2005 (USGS 6–A16)](https://pubs.usgs.gov/publication/tm6A16) / [CFP (USGS 6–A24)](https://pubs.usgs.gov/publication/tm6A24) / [CFP2 (USGS 6–A60, Appendix 8)](https://pubs.usgs.gov/tm/06/a60/tm6A60_appendix8.pdf)

**Géométrie initiale**

**Grille** / 1 200 × 1 200 m / 61 × 51 × 1 / $\Delta x$ = 10–20 m / $\Delta y$ = 5–77.5 m  
**Charge imposée** / $h_0$ = +0.001 m / $x$ = ±595 m  
**Conduit** / −240 m ≤ $x$ ≤ +240 m / $y$ = 0 m / $z_{\mathrm{c}}=h_0$ − 15 m  
**Matrice** / $z_{\mathrm{bot}}=h_0$ − 20 m / $z_{\mathrm{top}}=h_0$ + 10 m  
**Nappe captive** / $z_{\mathrm{top}}=h_0$ − 2 m / $S$ = 18 m × $S_s$
