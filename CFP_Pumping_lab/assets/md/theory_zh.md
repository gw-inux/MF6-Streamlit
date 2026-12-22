**概念模型**

以单层含水层中的满流圆管等效模拟裂隙。管中心和层底分别在初始水头以下 15 m 和 20 m。南北无流边界，$x$ = ±595 m (1 200 × 1 200 m) 两侧水头相等，初始状态为稳态。补给量为零，仅在 P 的 CFP WELL 节点抽水。

降深相对各点初始水头。P 是管道节点，忽略井损、井筒储水和垂向梯度。

P 水泵　 /　 C 管道观测点　 /　 M 基质观测点

**数学模型**

MODFLOW 按达西定律计算基质流。一般方程可描述三维流，本例仅用一层解析水平流。CFPv2 沿满流管道求解一维达西–魏斯巴赫方程。摩阻系数 $f$ 取决于流态，曲折度 $\tau$ 增加有效长度，管壁导水系数 $C_{\mathrm{wall}}$ 耦合两侧水头。

$$
\mathbf{q}_{\mathrm m}=-\mathbf{K}\nabla h_{\mathrm m},\qquad
Q_x=C_{\mathrm{wall}}\,(h_{\mathrm{m}}-h_{\mathrm{c}})
$$

水量传递 / $Q_x$ [m³/s], $C_{\mathrm{wall}}$ [m²/s], $h_{\mathrm m}$, $h_{\mathrm c}$ [m]. 正值表示水从基质流入管道。CFP 节点输出采用相反的符号。

$$
h_i-h_j=f\,\frac{\tau L_{ij}}{D}\,\frac{v\lvert v\rvert}{2g},
\qquad v=\frac{4Q_{ij}}{\pi D^2}
$$

**层流** / Hagen–Poiseuille ($f=64/\mathrm{Re}$)　 **湍流** / Colebrook–White

$$
s(t)=h(0)-h(t),\qquad T=K b,\qquad \mathrm{Re}=\frac{|v|D}{\nu}
$$

[MODFLOW-2005 (USGS 6–A16)](https://pubs.usgs.gov/publication/tm6A16) / [CFP (USGS 6–A24)](https://pubs.usgs.gov/publication/tm6A24) / [CFP2 (USGS 6–A60, Appendix 8)](https://pubs.usgs.gov/tm/06/a60/tm6A60_appendix8.pdf)

**初始几何形状**

**网格** / 1 200 × 1 200 m / 61 × 51 × 1 / $\Delta x$ = 10–20 m / $\Delta y$ = 5–77.5 m  
**定水头** / $h_0$ = +0.001 m / $x$ = ±595 m  
**管道** / −240 m ≤ $x$ ≤ +240 m / $y$ = 0 m / $z_{\mathrm{c}}=h_0$ − 15 m  
**基质** / $z_{\mathrm{bot}}=h_0$ − 20 m / $z_{\mathrm{top}}=h_0$ + 10 m  
**承压含水层** / $z_{\mathrm{top}}=h_0$ − 2 m / $S$ = 18 m × $S_s$
