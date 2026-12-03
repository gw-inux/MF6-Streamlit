"""Reversible, single-active scenario selection before the model widgets."""
from copy import deepcopy
from dataclasses import asdict
import streamlit as st
from .controls import values, default_values, panel
from .history import clear_history
from .scenarios import SCENARIO_IDS, scenario_config


def scenario_values(name):
    c=scenario_config(name);v=default_values()
    v.update({k:val for k,val in asdict(c).items() if k not in ('solver','zones','observations')})
    v.update(k=c.k/86400,src_layer=c.src_layer+1,expert=True,grid_mode='width',
             cell_x=c.dx,cell_y=c.dy,random_unit_x=c.dx,random_unit_y=c.dy,
             particle_count_mode='total' if c.source_particle_count is not None else 'cell',
             total_source_particles=c.source_particle_count or 16,nobs=len(c.observations))
    v.update({'s_'+k:val for k,val in vars(c.solver).items()})
    # Keep even hidden observation slots within the selected domain.
    for i in range(5):
        x,y,z=c.observations[min(i,len(c.observations)-1)]
        v.update({f'obs_x{i}':x,f'obs_y{i}':y,f'obs_z{i}':z})
    return v


def _replace_values(state,new,label=''):
    old=state.get('_model_values',{})
    for key in set(old)|set(new):state.pop(key,None)
    state['_model_values']=deepcopy(new)
    state['run_label']=label
    # Preset changes explicitly start a new comparison; normal manual edits
    # continue to use the established geometry-based series rules.
    clear_history(state)


def select_scenario(state,name):
    if name not in SCENARIO_IDS:raise ValueError(f'Unknown teaching scenario: {name}')
    if state.get('_scenario_id')==name:
        backup=state.get('_scenario_backup',{'values':default_values(),'label':''})
        _replace_values(state,backup['values'],backup['label'])
        for key in ('_scenario_id','_scenario_applied','_scenario_backup'):state.pop(key,None)
        return
    if not state.get('_scenario_id'):
        state['_scenario_backup']={'values':deepcopy(state.get('_model_values',default_values())),
                                   'label':state.get('run_label','')}
    new=scenario_values(name)
    new['sliders']=state.get('_model_values',{}).get('sliders',False)
    _replace_values(state,new)
    state['_scenario_id']=name;state['_scenario_applied']=deepcopy(new)


def reset_scenarios(state):
    _replace_values(state,default_values())
    for key in ('_scenario_id','_scenario_applied','_scenario_backup'):state.pop(key,None)


def scenario_modified(state):
    expected=state.get('_scenario_applied',{})
    current=state.get('_model_values',{})
    return any(current.get(k)!=value for k,value in expected.items() if k not in ('expert','sliders'))


def _select(name):select_scenario(st.session_state,name)
def _reset():reset_scenarios(st.session_state)


def scenario_panel(t):
    values()
    active=st.session_state.get('_scenario_id')
    with panel('scenario_presets_panel','Suggested pre-settings for scenario analysis',t):
        info,reset=st.columns([3,1],vertical_alignment='center')
        with info:
            if active in SCENARIO_IDS:
                key='scenario_active_modified' if scenario_modified(st.session_state) else 'scenario_active'
                st.markdown(t(key,name=t('scenario_'+active+'_title')))
            else:st.markdown(t('scenario_none'))
        with reset:
            st.button(t('Reset all settings'),key='scenario_reset',width='stretch',
                      on_click=_reset,help=t('scenario_reset_help'))
        st.markdown(t('scenario_intro'))
        for start in range(0,len(SCENARIO_IDS),2):
            columns=st.columns(2)
            for col,name in zip(columns,SCENARIO_IDS[start:start+2]):
                with col,st.container(border=True):
                    st.markdown('**'+t('scenario_'+name+'_title')+'**')
                    st.markdown(t('scenario_'+name+'_body'))
                    c=scenario_config(name)
                    st.caption(t('scenario_scale',length=c.length,width=c.width,duration=c.duration,
                                 dx=c.dx,peclet=c.dx/c.al,signal=t('signal_short_'+c.source_kind)))
                    st.button(t('Deactivate preset' if active==name else 'Activate preset'),
                              key='scenario_'+name,type='primary' if active==name else 'secondary',
                              width='stretch',on_click=_select,args=(name,),help=t('scenario_button_help'))
        st.caption(t('scenario_comparison_note'))
