"""Idealized teaching cases, not reconstructions or calibrations of field sites.

Each call returns an independent, complete Config. Numerical engine code and
startup defaults are deliberately unaffected by this optional preset catalogue.
"""
from dataclasses import replace
from .config import Config, Solver

SCENARIO_IDS=('sharp','diffuse','smooth','large_step','tracer','regional','persistent')


def scenario_config(name):
    c=Config(ncol=120,nrow=40,src_x=405.,src_y=205.,source_kind='dirac',
             source_mass=5000.,outputs=51,observations=[(505.,205.,10.)],
             solver=Solver(dt0=1.))
    if name=='sharp':
        c=replace(c,al=.5,duration=600.)
    elif name=='diffuse':
        c=replace(c,source_kind='pulse',src_ncol=5,src_nrow=5,pulse_duration=200.,
                  mass_rate=25.,al=20.,duration=1000.,method='FD central')
    elif name=='smooth':
        c=replace(c,al=200.,duration=100.,method='MMOC',observations=[(455.,205.,10.)])
    elif name=='large_step':
        c=replace(c,al=20.,duration=1000.,outputs=11,method='FD central',
                  solver=replace(c.solver,dt0=50.,percel=3.))
    elif name=='tracer':
        # 20 m travel distance at exactly 1 m/day: peak arrival near day 20.
        c=replace(c,length=200.,width=80.,thickness=10.,ncol=100,nrow=40,
                  head_left=30.,head_right=23.125,src_x=51.,src_y=41.,
                  source_kind='pulse',pulse_duration=1.,mass_rate=500.,al=.5,
                  duration=60.,outputs=61,observations=[(71.,41.,5.)],
                  solver=replace(c.solver,dt0=.1))
    elif name=='regional':
        # Distributed conservative mass input substitutes for areal leaching;
        # no recharge water, nitrate reactions or pumping are introduced.
        c=replace(c,length=6000.,width=3000.,ncol=120,nrow=60,head_left=60.,
                  src_x=1525.,src_y=1525.,src_ncol=21,src_nrow=21,
                  source_kind='continuous',mass_rate=100.,al=100.,duration=7300.,
                  outputs=101,method='FD central',source_particle_count=441,
                  observations=[(2525.,1525.,10.)],solver=replace(c.solver,dt0=10.))
    elif name=='persistent':
        # A finite five-year input followed by fifteen years of flushing.
        c=replace(c,length=4000.,width=800.,ncol=200,nrow=40,head_left=65.,
                  src_x=510.,src_y=410.,src_ncol=3,src_nrow=3,
                  source_kind='pulse',pulse_duration=1825.,mass_rate=100.,al=10.,
                  duration=7300.,outputs=101,observations=[(1510.,410.,10.)],
                  solver=replace(c.solver,dt0=5.))
    else:raise ValueError(f'Unknown teaching scenario: {name}')
    c.validate()
    return c
