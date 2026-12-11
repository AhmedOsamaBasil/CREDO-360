"""Source-bound figure and LaTeX fragments from the existing-data diagnostic."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

from contract_evidence.latex_tables import decimal, row
from wu_feasibility.spec import canonical, digest, file_hash, text_hash
from .build import NAMES, PACKAGE


def figure_data(evidence):
    if evidence['schema'] != 'fixed-contract-management-audit-v1':
        raise ValueError('Unexpected diagnostic schema')
    primary=evidence['totals']['conditional_half_second']
    clips=[]
    for c in evidence['clips']:
        if c['eligible']:
            m=next(m for m in c['modes'] if m['mode']=='conditional_half_second')
            clips.append({'clip':c['clip'], 'condition':c['condition'],
                'simple':m['maximum_fraction_of_debt']['parent_cap_and_cadence'],
                'bellman':m['maximum_fraction_of_debt']['bellman']})
    return {'schema':'management-comparator-figure-v1', 'evidence_sha256':digest(evidence),
        'bound_names':list(NAMES), 'excluded':[primary['excluded'][n] for n in NAMES],
        'denominator':primary['pairs'], 'clips':clips, 'target':'1/2',
        'scope':'Post hoc diagnostic; same exposed corpus; no sampling uncertainty or measured runtime claim.'}


def tables(evidence):
    total=evidence['totals']['conditional_half_second']; output={}
    names=['No resource/time filters','Parent cap only','Cap and local deadline','Coupled Bellman']
    output['comparator_rows.tex']=[row([label,total['excluded'][name],total['pairs']])
        for label,name in zip(names,NAMES)]
    output['management_rows.tex']=[]
    for label,key in [('Fixed target impossible','decline_fixed_target'),
                      ('Universal promise ruled out only','withhold_universal_promise')]:
        values=[]
        for condition in ('free_exploration','content_focused_memory_test'):
            values.append(sum(p['management_diagnosis']==key for p in evidence['pairs']
                              if p['mode']=='conditional_half_second' and p['condition']==condition))
        output['management_rows.tex'].append(row([label,*values,sum(values)]))
    output['elementary_bound_rows.tex']=[]
    for c in evidence['clips']:
        if not c['eligible']:
            output['elementary_bound_rows.tex'].append(row([c['clip'],'--','--','--','--','--']))
        else:
            m=next(m for m in c['modes'] if m['mode']=='conditional_half_second')
            output['elementary_bound_rows.tex'].append(row([c['clip'],c['pairs'],
                *[decimal(m['maximum_fraction_of_debt'][name],2,100) for name in NAMES]]))
    output['management_case_rows.tex']=[]
    case_order = ('additional_strong_rejection',
                  'opportunity_without_universal_promise',
                  'no_observed_opportunity_without_strong_proof')
    for index,label in enumerate(case_order,1):
        p=evidence['illustrations']['cases'][label]
        if p is None: raise ValueError('Missing retained illustrative category')
        output['management_case_rows.tex'].append(row([index,p['clip'],p['recipient']+r'$\to$'+p['peer'],
            decimal(Fraction(p['strong_upper'],p['debt']),2,100),
            decimal(Fraction(p['bounds']['parent_cap_and_cadence'],p['debt']),2,100),
            decimal(Fraction(p['hindsight_only']['known_max'],p['debt']),2,100)]))
    output['management_numbers.tex']=[r'\newcommand{\Mgmt'+name+'}{'+str(value)+'}' for name,value in (
        ('Pairs',total['pairs']),('NoResource',total['excluded']['unconstrained']),
        ('Cap',total['excluded']['parent_cap']),('Local',total['excluded']['parent_cap_and_cadence']),
        ('Strong',total['management_counts']['decline_fixed_target']),
        ('Information',total['management_counts']['withhold_universal_promise']),
        ('Equal',total['same_upper_pairs']),('Extra',total['additional_strong_rejections']),
        ('Opportunity',total['known_trace_feasible_hindsight_only']))]
    header='% Existing-data management evidence SHA-256: '+digest(evidence)+'\n'
    return {name:(header+'\n'.join(lines)+'\n').encode('utf-8') for name,lines in output.items()}


def render(data, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
        'font.size':9,'axes.titlesize':9,'axes.labelsize':9,'xtick.labelsize':8,
        'ytick.labelsize':9,'pdf.fonttype':42,'ps.fonttype':42,'savefig.dpi':600})
    fig,axes=plt.subplots(1,2,figsize=(7.16,3.05),gridspec_kw={'width_ratios':[1,1.35]})
    ax=axes[0]; y=np.arange(4)
    bars=ax.barh(y,data['excluded'],color=['#d2dbe2','#a3b9c7','#39799b','#ad662e'],edgecolor='black',linewidth=.5)
    for bar,hat in zip(bars,('','/','\\','..')):bar.set_hatch(hat)
    ax.set_yticks(y,['No filters','Parent cap','Cap + deadline','Bellman']);ax.invert_yaxis()
    ax.set_xlim(0,500); ax.set_xticks([0,200,400]);ax.axvline(452,color='0.5',ls=':',lw=.8)
    for i,n in enumerate(data['excluded']): ax.text(n+5,i,str(n),va='center',fontsize=9)
    ax.set_xlabel('Promises ruled out (of 452)');ax.set_title('(a) Target classifications')
    ax=axes[1]; x=np.arange(len(data['clips']))
    a=[float(Fraction(c['simple'])*100) for c in data['clips']]
    b=[float(Fraction(c['bellman'])*100) for c in data['clips']]
    ax.plot(x-.10,a,'o',ms=5,color='#39799b',label='Cap + local deadline')
    ax.plot(x+.10,b,'s',ms=4,color='#ad662e',label='Coupled Bellman')
    ax.axhline(50,color='black',ls='--',lw=.8,label='50% target')
    ax.set_ylim(-2,55);ax.set_ylabel('Maximum bound / debt (%)')
    ax.set_xticks(x,[c['clip'] for c in data['clips']],rotation=55,ha='right')
    ax.set_title('(b) Conditional per-clip maxima');ax.grid(axis='y',alpha=.2)
    ax.legend(loc='upper left',fontsize=7.5,frameon=False,bbox_to_anchor=(0, .88))
    for ax in axes:
        ax.spines[['top','right']].set_visible(False)
    fig.tight_layout(pad=.7,w_pad=1.4)
    names=[]
    for extension in ('pdf','png'):
        path=output/('elementary_comparison.'+extension)
        options={'metadata':{'CreationDate':None,'ModDate':None}} if extension=='pdf' else {}
        fig.savefig(path,**options);names.append(path)
    plt.close(fig)
    return names


def run(evidence_dir, output, verify=False):
    evidence=json.loads((evidence_dir/'evidence.json').read_text())
    metadata=json.loads((evidence_dir/'metadata.json').read_text())
    if digest(evidence)!=metadata['evidence_sha256']:raise ValueError('Evidence digest differs')
    data=figure_data(evidence)
    expected={'data.json':canonical(data),**tables(evidence)}
    if verify:
        meta=json.loads((output/'metadata.json').read_text())
        if meta['evidence_sha256']!=digest(evidence) or meta['code_sha256']!=text_hash(Path(__file__)):
            raise ValueError('Presentation binding differs')
        for name,raw in expected.items():
            if (output/name).read_bytes()!=raw:raise ValueError('Presentation data differs: '+name)
        for name,sha in meta['files'].items():
            if file_hash(output/name)!=sha:raise ValueError('Saved figure/table bytes differ: '+name)
        if {p.name for p in output.iterdir()}!=set(meta['files'])|{'metadata.json'}:
            raise ValueError('Unexpected presentation file census')
    else:
        output.mkdir(parents=True,exist_ok=False)
        for name,raw in expected.items():
            with (output/name).open('xb') as stream:stream.write(raw)
        render(data,output)
        meta={'schema':'management-presentation-v1','evidence_sha256':digest(evidence),
            'code_sha256':text_hash(Path(__file__)),
            'files':{p.name:file_hash(p) for p in sorted(output.iterdir())}}
        with (output/'metadata.json').open('xb') as stream:stream.write(canonical(meta))
    print(json.dumps({'evidence_sha256':digest(evidence),'figure_data_sha256':digest(data),'verified':verify}))


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--evidence',type=Path,default=PACKAGE/'results/exposed_v1')
    p.add_argument('--output',type=Path,default=PACKAGE/'results/presentation_v1')
    p.add_argument('--verify',action='store_true')
    a=p.parse_args();run(a.evidence,a.output,a.verify)
