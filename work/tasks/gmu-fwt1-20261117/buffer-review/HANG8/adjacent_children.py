"""Pure encoded-order selection over fully validated explicit depth1 IB ranges.
No numeric sorting, target I/O, arbitrary pointer scan, or resource following.
"""
from depth1 import plan_children as base_plan,Depth1Error,overlap

def plan_children(data,parent,root):
    # Accepted H5 primitive parses ALL parent packets and validates ALL encoded
    # opcode3f/count3 ranges before any selection or physical child read.
    plan=base_plan(data,parent,root);unique=plan['unique_children'];candidates=[];chosen=None
    for i,a in enumerate(unique):
        for j in range(i+1,len(unique)):
            b=unique[j]
            if overlap(a['va'],a['bytes'],b['va'],b['bytes']):
                raise Depth1Error('overlapping distinct explicit child ranges are unsupported/ambiguous')
            adjacent=a['va']+a['bytes']==b['va'] or b['va']+b['bytes']==a['va']
            if not adjacent:continue
            lo=min(a['va'],b['va']);hi=max(a['va']+a['bytes'],b['va']+b['bytes']);n=hi-lo;pages=(hi-1)//4096-lo//4096+1
            eligible=n<=0xc00 and pages<=2
            candidates.append({'unique_indices':[i,j],'first_parent_words':[a['occurrences'][0],b['occurrences'][0]],'union_va':lo,'union_bytes':n,'union_pages':pages,'eligible':eligible})
            if chosen is None and eligible:chosen=(i,j)
    # All pairs still checked after finding a candidate, so a later overlap or
    # malformed/conflicting encoded range cannot be hidden by an early choice.
    indices=list(chosen) if chosen is not None else list(range(min(2,len(unique))))
    selected=[{**unique[k],'ordinal':order+1,'source_unique_index':k,'status':'not_started','captured_bytes':0,'data_complete':False} for order,k in enumerate(indices)]
    plan.update(children=selected,selected_count=len(selected),selection_mode='adjacent_first_encoded_pair' if chosen is not None else 'first_two_unique_fallback',
                selected_unique_indices=indices,selection_order='first eligible i,j in original unique encoded-call order, i<j; selected output keeps that order',
                adjacent_pair_candidates=candidates,eligible_adjacent_pair_count=sum(c['eligible'] for c in candidates),adjacent_union_max_bytes=0xc00,
                coverage='exact two selected explicit opcode3f ranges: first eligible adjacent encoded pair, else first two unique; no prefix/resource/deeper traversal')
    return plan
