import json, pathlib
P=pathlib.Path(__file__).parent
# Bounds below are engineering guardrails for proposed catalog; not tuned SAC hyperparameters.
D=lambda lo,hi:{'type':'number','minimum':lo,'maximum':hi}
empty={}
registry={
 'progress_delta@1':{'params':empty,'features':['pre_position','pre_goal','post_position','post_goal'],'units':'m','raw_sign':'signed','weight_max':4.0,'formula':'d_pre-d_post','status':'PROPOSAL_ENABLED'},
 'progress_clip@1':{'params':{'clip_m':D(0.01,1.0)},'features':['pre_position','pre_goal','post_position','post_goal'],'units':'m','raw_sign':'signed','weight_max':4.0,'formula':'clip(d_pre-d_post,-clip_m,clip_m)','status':'PROPOSAL_ENABLED'},
 'goal_distance_penalty@1':{'params':empty,'features':['post_position','post_goal'],'units':'m','raw_sign':'nonpositive','weight_max':1.0,'formula':'-d_post','status':'PROPOSAL_ENABLED'},
 'clearance_linear@1':{'params':{'margin_m':D(0.05,1.0),'floor_m':D(-1.0,0.0)},'features':['canonical_minimum_clearance'],'units':'m','raw_sign':'nonpositive','weight_max':5.0,'formula':'-max(0,margin_m-max(c,floor_m))','status':'PROPOSAL_ENABLED'},
 'clearance_normalized@1':{'params':{'margin_m':D(0.05,1.0)},'features':['canonical_minimum_clearance'],'units':'dimensionless','raw_sign':'nonpositive','weight_max':2.0,'formula':'-clip((margin_m-c)/margin_m,0,1)','status':'PROPOSAL_ENABLED'},
 'clearance_quadratic@1':{'params':{'margin_m':D(0.05,1.0)},'features':['canonical_minimum_clearance'],'units':'m^2','raw_sign':'nonpositive','weight_max':5.0,'formula':'-max(0,margin_m-c)^2','status':'PROPOSAL_ENABLED'},
 'stall@1':{'params':{'speed_m_s':D(0.01,0.3),'goal_distance_m':D(0.1,3.0)},'features':['post_velocity','post_position','post_goal'],'units':'dimensionless','raw_sign':'nonpositive','weight_max':1.0,'formula':'-1 if speed<threshold and d_post>goal_distance else 0','status':'PROPOSAL_ENABLED'},
 'legacy_absolute_alignment@1':{'params':empty,'features':['post_velocity','post_goal'],'units':'m/s','raw_sign':'signed','weight_max':1.0,'formula':'dot(v,g)/(norm(g)+1e-6)','status':'ARCHIVE_REPRODUCTION_ONLY'}
}
# Absolute goal alignment is kept solely for parity; its origin dependence is not recommended.
(P/'PROPOSED_COMPONENT_REGISTRY.json').write_text(json.dumps({'registry_version':'h4_catalog_design_v0.1','bounds_status':'PROPOSED_NOT_TRAINING_VALIDATED','components':registry},indent=2))
branches=[]
for k,v in registry.items():
 branches.append({'type':'object','additionalProperties':False,'required':['component','params','weight'],'properties':{'component':{'const':k},'params':{'type':'object','properties':v['params'],'required':list(v['params']),'additionalProperties':False},'weight':{'type':'number','exclusiveMinimum':0,'maximum':v['weight_max']}}})
schema={'$schema':'https://json-schema.org/draft/2020-12/schema','title':'H4 modular reward proposal v0.1 (design prototype)','type':'object','additionalProperties':False,'required':['schema_version','components'],'properties':{'schema_version':{'const':'h4_modular_v1'},'components':{'type':'array','minItems':1,'maxItems':6,'items':{'oneOf':branches}}}}
(P/'REWARD_SPEC_SCHEMA.json').write_text(json.dumps(schema,indent=2))
def t(c,w,**p):return {'component':c+'@1','params':p,'weight':w}
def s(*ts):return {'schema_version':'h4_modular_v1','components':list(ts)}
P0=t('progress_clip',2,clip_m=.25)
sp={
'A':s(P0), 'B':s(P0,t('clearance_normalized',.25,margin_m=.25)), 'C':s(P0,t('clearance_quadratic',.8,margin_m=.3),t('stall',.05,speed_m_s=.05,goal_distance_m=1)), 'E':s(P0,t('clearance_linear',1,margin_m=.5,floor_m=0),t('legacy_absolute_alignment',.1)),
'IV_A':s(t('progress_delta',1)), 'IV_B':s(t('goal_distance_penalty',.1)), 'IV_C':s(t('clearance_linear',2.5,margin_m=.25,floor_m=0)), 'IV_D':s(t('progress_delta',1.5),t('clearance_linear',4,margin_m=.25,floor_m=-.1),t('stall',.05,speed_m_s=.1,goal_distance_m=1))}
(P/'ARCHIVED_REWARD_MAPPING.json').write_text(json.dumps(sp,indent=2))
