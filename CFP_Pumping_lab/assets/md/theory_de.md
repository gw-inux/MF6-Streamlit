**Modellvorstellung**

Ein voll gefülltes Kreisrohr bildet die Röhre/Kluft in einem einschichtigen Grundwasserleiter ab. Die Achse liegt 15 m, die Basis 20 m unter dem Ausgangspotenzial. Nord- und Südrand sind undurchlässig. Gleiche Festpotenziale bei $x$ = ±595 m (1 200 × 1 200 m) ergeben den stationären Anfangszustand. Es gibt keine Neubildung. Nur der CFP-Knoten WELL bei P entnimmt Wasser.

**Interpretation**

Die Absenkung bezieht sich auf das lokale stationäre Potenzial. P ist ein Knoten der Röhre/Kluft. Brunnenverluste, Brunnenspeicherung und vertikale Gradienten bleiben unberücksichtigt.

P Pumpe　 /　 C Messstelle in der Röhre/Kluft　 /　 M Messstelle in der Matrix

**Mathematisches Modell**

MODFLOW berechnet die Matrixströmung nach dem Darcy-Gesetz. Die allgemeine Gleichung erlaubt dreidimensionale Strömung. In diesem Einschichtmodell wird nur die horizontale Strömung aufgelöst. In der voll gefüllten Röhre/Kluft löst CFPv2 die eindimensionale Darcy-Weisbach-Gleichung. Der Reibungsbeiwert $f$ hängt vom Strömungszustand ab. Die Tortuosität $\tau$ verlängert den Fließweg. Der Leitwert $C_{\mathrm{wall}}$ koppelt beide Potenziale.

$$
\mathbf{q}_{\mathrm m}=-\mathbf{K}\nabla h_{\mathrm m},\qquad
Q_x=C_{\mathrm{wall}}\,(h_{\mathrm{m}}-h_{\mathrm{c}})
$$

Wasserübertritt / $Q_x$ [m³/s], $C_{\mathrm{wall}}$ [m²/s], $h_{\mathrm m}$, $h_{\mathrm c}$ [m]. Bei positivem Übertritt fließt Wasser aus der Matrix in die Röhre/Kluft. Die CFP-Knotenausgabe verwendet das umgekehrte Vorzeichen.

$$
h_i-h_j=f\,\frac{\tau L_{ij}}{D}\,\frac{v\lvert v\rvert}{2g},
\qquad v=\frac{4Q_{ij}}{\pi D^2}
$$

**Laminar** / Hagen–Poiseuille ($f=64/\mathrm{Re}$)　 **Turbulent** / Colebrook–White

$$
s(t)=h(0)-h(t),\qquad T=K b,\qquad \mathrm{Re}=\frac{|v|D}{\nu}
$$

[MODFLOW-2005 (USGS 6–A16)](https://pubs.usgs.gov/publication/tm6A16) / [CFP (USGS 6–A24)](https://pubs.usgs.gov/publication/tm6A24) / [CFP2 (USGS 6–A60, Appendix 8)](https://pubs.usgs.gov/tm/06/a60/tm6A60_appendix8.pdf)

**Ausgangsgeometrie**

**Gitter** / 1 200 × 1 200 m / 61 × 51 × 1 / $\Delta x$ = 10–20 m / $\Delta y$ = 5–77.5 m  
**Festpotenzial** / $h_0$ = +0.001 m / $x$ = ±595 m  
**Röhre/Kluft** / −240 m ≤ $x$ ≤ +240 m / $y$ = 0 m / $z_{\mathrm{c}}=h_0$ − 15 m  
**Matrix** / $z_{\mathrm{bot}}=h_0$ − 20 m / $z_{\mathrm{top}}=h_0$ + 10 m  
**Gespannter Grundwasserleiter** / $z_{\mathrm{top}}=h_0$ − 2 m / $S$ = 18 m × $S_s$
