#include "elish_gmu_pt.h"
#include "a650_hfi.h"

/* Serialized by the board port. No IO or power transition in pin/unpin. */
static NTSTATUS PtPin(PVOID ctx,PDEVICE_OBJECT pdo,ULONG sid,ULONG bank)
{
    ElishGmuPt *m=ctx;
    if (!m->initialized || m->pinned || m->count || m->table.lease ||
        KeGetCurrentIrql()!=PASSIVE_LEVEL || !m->power->ready ||
        pdo!=m->power->binding.pdo || sid!=ELISH_GMU_KERNEL_SID || bank!=ELISH_GMU_KERNEL_CB)
        return STATUS_INVALID_DEVICE_STATE;
    if (InterlockedCompareExchange(m->admission,1,0)) return STATUS_INVALID_DEVICE_STATE;
    NTSTATUS st=m->owner.pin(m->owner.context,pdo,sid,bank);
    if (st==STATUS_SUCCESS) m->pinned=TRUE;
    InterlockedDecrement(m->admission);
    return st;
}
static NTSTATUS PtUnpin(PVOID ctx)
{
    ElishGmuPt *m=ctx;
    if (!m->pinned || m->count || m->table.lease || m->power->active ||
        KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_DEVICE_BUSY;
    NTSTATUS st=m->owner.unpin(m->owner.context);
    if (st==STATUS_SUCCESS) m->pinned=FALSE;
    return st;
}
static BOOLEAN PtRangeApiMatches(const ElishRangeApi *a,const ElishRangeApi *b)
{
    return a->dropChild && a->dropChild==b->dropChild && a->address && a->address==b->address &&
        a->parent && a->parent==b->parent && a->dynamicChild && a->dynamicChild==b->dynamicChild &&
        a->fixedChild && a->fixedChild==b->fixedChild && a->dropParent && a->dropParent==b->dropParent &&
        a->base && a->base==b->base && a->length && a->length==b->length;
}
static BOOLEAN PtReady(const ElishGmuPt *m,PVOID vote)
{
    const ElishMmu1Power *p=m->power;
    return m->initialized && m->pinned && KeGetCurrentIrql()==PASSIVE_LEVEL &&
        p->ready && p->cx_ready && p->gx_ready && p->gx && p->active && !p->busy && p->file && vote &&
        vote==p->held.Context && vote==p->binding.mmu_context &&
        p->pt.bind==m->owner.expected.bind && p->pt.unbind==m->owner.expected.unbind &&
        p->pt.flush==m->owner.expected.flush && p->pt.banks==m->owner.expected.banks &&
        (m->owner.open || (p->pt.create==m->owner.expected.create &&
         p->pt.destroy==m->owner.expected.destroy && p->pt.attach==m->owner.expected.attach &&
         p->pt.detach==m->owner.expected.detach)) &&
        (m->owner.open || m->owner.life.reserve ||
         PtRangeApiMatches(&p->pt.ranges,&m->owner.expected.ranges)) &&
        m->owner.power_held(m->owner.context,vote)==TRUE &&
        ElishSampleMmuBus(m->bus,vote) && m->reset_held(m->reset_owner);
}
static NTSTATUS PtSelectBank(ElishGmuPt *m,PVOID vote,PVOID *selected)
{
    /* Exact client 3 profile from MMU1 CTXI. No fallback by selector:
       CB0 and CB2 also use 4. Refuse a different provider topology. */
    static const ULONG selectors[]={4,16,4,4};
    ElishMmuBanks list={0};
    NTSTATUS st=m->power->pt.banks(vote,3,&list);
    if (st!=STATUS_SUCCESS) return st;
    if (list.count!=RTL_NUMBER_OF(selectors)) return STATUS_DEVICE_CONFIGURATION_ERROR;
    PVOID candidate=NULL;
    for (ULONG i=0;i<RTL_NUMBER_OF(selectors);++i) {
        const ElishMmuBank *r=&list.rows[i];
        if (r->bank>=RTL_NUMBER_OF(selectors) || selectors[r->bank]!=r->selector || !r->context)
            return STATUS_DEVICE_CONFIGURATION_ERROR;
        for (ULONG j=0;j<i;++j)
            if (list.rows[j].bank==r->bank || list.rows[j].context==r->context)
                return STATUS_DEVICE_CONFIGURATION_ERROR;
        if (r->bank==ELISH_GMU_KERNEL_CB) candidate=r->context;
    }
    if (!candidate || !PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
    *selected=candidate;
    return STATUS_SUCCESS;
}
static BOOLEAN PtLayout(const ElishPtTable *t)
{
    if (!t->lease || !t->table || t->sid!=ELISH_GMU_KERNEL_SID || t->bank!=ELISH_GMU_KERNEL_CB)
        return FALSE;
    /* Only the reviewed, non-secure GraphicsGmuPT profile. */
    if (t->base || t->bytes!=ELISH_GMU_UNCACHED_END || t->createFlags ||
        t->selector!=4 || t->attachFlags || !t->bankContext || !t->attachment)
        return FALSE;
    for (ULONG i=0;i<ELISH_GMU_MAP_COUNT;i++) {
        const ElishPtRange *r=&t->ranges[i];
        if (!r->object || r->va>MAXULONG || r->coherent!=TRUE) return FALSE;
        for (ULONG j=0;j<i;j++) if (r->object==t->ranges[j].object) return FALSE;
        if (i<ELISH_GMU_CACHE_SPANS &&
            (r->va!=ElishGmuCache[i].va || r->bytes!=ElishGmuCache[i].bytes)) return FALSE;
    }
    return t->ranges[3].va==ELISH_GMU_DUMMY_IOVA && t->ranges[3].bytes==ELISH_GMU_PAGE_BYTES &&
        t->ranges[4].bytes==ELISH_GMU_LOG_BYTES && t->ranges[5].bytes==ELISH_HFI_BYTES &&
        ElishValidateGmuBootIovas((ULONG)t->ranges[5].va,(ULONG)t->ranges[4].va);
}
static void PtDrop(ElishPtPage *page)
{
    if (page->cpu) MmUnmapLockedPages(page->cpu,page->mdl);
    if (page->mdl) {
        MmFreePagesFromMdl(page->mdl);
        ExFreePool(page->mdl);
    }
    RtlZeroMemory(page,sizeof(*page));
}
static NTSTATUS PtParents(ElishGmuPt *m,PVOID vote)
{
    const ElishRangeApi *api=&m->power->pt.ranges;
    static const ULONG sizes[]={0x1000000,0x5f000000,0x20000000};
    ULONGLONG start=0;
    for (ULONG i=0;i<RTL_NUMBER_OF(sizes);++i) {
        if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
        PVOID obj=api->parent(m->table.table,sizes[i],0);
        if (!obj) return STATUS_INSUFFICIENT_RESOURCES;
        for (ULONG j=0;j<i;++j)
            if (m->parents[j]==obj) return STATUS_DEVICE_CONFIGURATION_ERROR;
        m->parents[m->parentCount++]=obj;
        if (!PtReady(m,vote) || api->length(obj)!=sizes[i] ||
            !PtReady(m,vote) || api->base(obj)!=start) return STATUS_DEVICE_CONFIGURATION_ERROR;
        start+=sizes[i];
    }
    return STATUS_SUCCESS;
}
static NTSTATUS PtChild(ElishGmuPt *m,PVOID vote,ULONG i,ElishPtRange *r)
{
    const ElishRangeApi *api=&m->power->pt.ranges;
    PVOID parent=m->parents[i<ELISH_GMU_CACHE_SPANS ? 0 : 2];
    /* Single-descriptor 0x1f (fixed) and 3 (dynamic) through QCDX
       279418..27943c then 26789c/267688. 4 KiB alignment is 12-10. */
    ULONG flags=i<4 ? 0x1a1u : 0x161u;
    PVOID obj=i<4 ? api->fixedChild(parent,r->bytes,r->va,flags) :
                    api->dynamicChild(parent,r->bytes,2,flags);
    if (!obj) return STATUS_INSUFFICIENT_RESOURCES;
    for (ULONG j=0;j<i;++j)
        if (m->table.ranges[j].object==obj) return STATUS_DEVICE_CONFIGURATION_ERROR;
    r->object=obj;
    if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
    ULONGLONG actual=api->address(obj);
    if ((i<4 && actual!=r->va) || actual>ELISH_GMU_UNCACHED_END-r->bytes ||
        (actual & (ELISH_GMU_PAGE_BYTES-1)) || (i>=4 && actual<ELISH_GMU_UNCACHED_START))
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    r->va=actual;
    if (!PtReady(m,vote) ||
        m->owner.life.acceptRange(m->owner.context,m->table.table,i,flags,r)!=TRUE)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    r->coherent=TRUE;
    return STATUS_SUCCESS;
}
static NTSTATUS PtReleaseRange(ElishGmuPt *m,PVOID vote,PVOID handle,BOOLEAN parent)
{
    if (m->rangeUnknown) {
        BOOLEAN owned=0xff;
        NTSTATUS st=m->owner.life.rangeRetained(m->owner.context,handle,parent,&owned);
        if (st!=STATUS_SUCCESS) return st;
        if (owned>1) return STATUS_INVALID_DEVICE_STATE;
        m->rangeUnknown=FALSE;
        if (!owned) return STATUS_SUCCESS;
        if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
    }
    const ElishRangeApi *api=&m->power->pt.ranges;
    NTSTATUS st=parent ? api->dropParent(handle) : api->dropChild(handle);
    if (st!=STATUS_SUCCESS) m->rangeUnknown=TRUE;
    return st;
}
static NTSTATUS PtObserve(ElishGmuPt *,PVOID,ULONGLONG *);
static NTSTATUS PtOpenV1(ElishGmuPt *m,PVOID vote,PVOID bank)
{
    ElishPtTable *t=&m->table;
    PVOID ctx=m->owner.context;
    if (m->owner.life.exclusive(ctx,vote,bank)!=TRUE || !PtReady(m,vote))
        return STATUS_INVALID_DEVICE_STATE;
    t->bytes=ELISH_GMU_UNCACHED_END;
    t->table=m->power->pt.create(0,t->bytes,0);
    if (!t->table) return STATUS_INSUFFICIENT_RESOURCES;
    t->lease=m;
    t->bankContext=bank;
    t->sid=ELISH_GMU_KERNEL_SID;
    t->bank=ELISH_GMU_KERNEL_CB;
    t->selector=4;
    if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
    t->attachment=m->power->pt.attach(t->table,bank,0);
    if (!t->attachment || !PtReady(m,vote) ||
        m->owner.life.attached(ctx,t->table,bank,t->attachment)!=TRUE)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    /* A non-null attachment alone does not establish that +188 will
       visit this bank. Check before creating even the first range. */
    ULONGLONG baseline;
    NTSTATUS observed=PtObserve(m,vote,&baseline);
    if (observed!=STATUS_SUCCESS) return observed;
    if (!m->owner.life.reserve) {
        NTSTATUS st=PtParents(m,vote);
        if (st!=STATUS_SUCCESS) return st;
    }
    for (ULONG i=0;i<ELISH_GMU_MAP_COUNT;++i) {
        if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
        ElishPtRange *r=&t->ranges[i];
        if (i<ELISH_GMU_CACHE_SPANS) {
            r->va=ElishGmuCache[i].va;
            r->bytes=ElishGmuCache[i].bytes;
        } else if (i==3) {
            r->va=ELISH_GMU_DUMMY_IOVA;
            r->bytes=ELISH_GMU_PAGE_BYTES;
        } else r->bytes=i==4 ? ELISH_GMU_LOG_BYTES : ELISH_HFI_BYTES;
        NTSTATUS st=m->owner.life.reserve ? m->owner.life.reserve(ctx,t->table,i,r) :
            PtChild(m,vote,i,r);
        if (r->object) ++m->reservedCount;
        if (st!=STATUS_SUCCESS) return st;
        if (!r->object) return STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    return STATUS_SUCCESS;
}
static NTSTATUS PtCloseV1(ElishGmuPt *m,PVOID vote)
{
    ElishPtTable *t=&m->table;
    PVOID ctx=m->owner.context;
    while (m->reservedCount) {
        ULONG i=m->reservedCount-1;
        if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
        NTSTATUS st=m->owner.life.unreserve ? m->owner.life.unreserve(ctx,t->table,i,t->ranges[i].object) :
            PtReleaseRange(m,vote,t->ranges[i].object,FALSE);
        if (st!=STATUS_SUCCESS) return st;
        t->ranges[i].object=NULL;
        --m->reservedCount;
    }
    while (m->parentCount) {
        ULONG i=m->parentCount-1;
        if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
        NTSTATUS st=PtReleaseRange(m,vote,m->parents[i],TRUE);
        if (st!=STATUS_SUCCESS) return st;
        m->parents[i]=NULL;
        --m->parentCount;
    }
    while (t->attachment || t->table) {
        if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
        BOOLEAN attaching=t->attachment!=NULL;
        PVOID *handle=attaching ? &t->attachment : &t->table;
        if (m->releaseUnknown) {
            BOOLEAN owned=0xff;
            NTSTATUS st=m->owner.life.retained(ctx,*handle,attaching,&owned);
            if (st!=STATUS_SUCCESS) return st;
            if (owned>1) return STATUS_INVALID_DEVICE_STATE;
            m->releaseUnknown=FALSE;
            if (!owned) { *handle=NULL; continue; }
            if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
        }
        NTSTATUS st=attaching ? m->power->pt.detach(*handle) : m->power->pt.destroy(*handle);
        if (st!=STATUS_SUCCESS) {
            m->releaseUnknown=TRUE;
            return st;
        }
        *handle=NULL;
    }
    return STATUS_SUCCESS;
}
static NTSTATUS PtObserve(ElishGmuPt *m,PVOID vote,ULONGLONG *completed)
{
    if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
    ElishPtObservation s={0};
    const ElishPtTable *t=&m->table;
    NTSTATUS st=m->owner.observe(m->owner.context,vote,t->table,&s);
    if (st!=STATUS_SUCCESS) return st;
    if (s.vote!=vote || s.table!=t->table || s.bankContext!=t->bankContext ||
        s.attachment!=t->attachment || s.sid!=t->sid || s.bank!=t->bank ||
        !s.generation || (m->generation && s.generation!=m->generation) ||
        s.powered!=TRUE || s.activeAttachments!=1 || s.completed!=s.issued || s.completed<m->lastCompleted ||
        !PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
    if (s.completed==~0ull) return STATUS_INTEGER_OVERFLOW;
    m->generation=s.generation;
    m->lastCompleted=s.completed;
    *completed=s.completed;
    return STATUS_SUCCESS;
}
static NTSTATUS PtMapEntered(ElishGmuPt *m,ULONG va,SIZE_T size,PVOID *cpu,PVOID *token,
                      ULONGLONG *assigned,ElishGmuBuffer kind)
{
    if (!cpu || !token) return STATUS_INVALID_PARAMETER;
    *cpu=NULL;
    *token=NULL;
    if (assigned) *assigned=0;
    PVOID vote=m->power->held.Context;
    ULONG i=m->count;
    if (!PtReady(m,vote) || m->draining || i>=ELISH_GMU_MAP_COUNT ||
        (i && !m->pages[i-1].bound) ||
        (assigned ? !((i==4 && kind==ElishGmuLog) || (i==5 && kind==ElishGmuHfi)) : i>=4))
        return STATUS_INVALID_DEVICE_STATE;
    ElishPtPage *page=&m->pages[i];
    if (!i) {
        PVOID bank=NULL;
        if (m->power->ptHeld) return STATUS_DEVICE_BUSY;
        m->power->ptHeld=TRUE;
        NTSTATUS st=PtSelectBank(m,vote,&bank);
        if (st!=STATUS_SUCCESS) {
            m->power->ptHeld=FALSE;
            return st;
        }
        st=m->owner.open ? m->owner.open(m->owner.context,vote,bank,&m->table) :
            PtOpenV1(m,vote,bank);
        if (!m->table.lease) {
            RtlZeroMemory(&m->table,sizeof(m->table));
            m->power->ptHeld=FALSE;
            return st==STATUS_SUCCESS ? STATUS_DEVICE_CONFIGURATION_ERROR : st;
        }
        /* Publish a cleanup token before validation or allocation can fail. */
        m->count=1;
        *token=page;
        if (st!=STATUS_SUCCESS) return st;
        if (m->table.bankContext!=bank || !PtLayout(&m->table)) return STATUS_DEVICE_CONFIGURATION_ERROR;
    } else {
        ++m->count;
        *token=page;
    }
    const ElishPtRange *r=&m->table.ranges[i];
    if (r->bytes!=size || (!assigned && r->va!=va)) return STATUS_INVALID_PARAMETER;
    PHYSICAL_ADDRESS low={0},high={0},skip={0};
    high.QuadPart=MAXLONGLONG;
    page->mdl=MmAllocatePagesForMdlEx(low,high,skip,size,MmCached,MM_ALLOCATE_FULLY_REQUIRED);
    if (!page->mdl) return STATUS_INSUFFICIENT_RESOURCES;
    if (MmGetMdlByteOffset(page->mdl) || MmGetMdlByteCount(page->mdl)!=size)
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    page->cpu=MmMapLockedPagesSpecifyCache(page->mdl,KernelMode,MmCached,NULL,FALSE,
                                          NormalPagePriority | MdlMappingNoExecute);
    if (!page->cpu) return STATUS_INSUFFICIENT_RESOURCES;
    if (!PtReady(m,vote) ||
        m->owner.coherentView(m->owner.context,r,page->mdl,page->cpu)!=TRUE)
        return STATUS_INVALID_DEVICE_STATE;
    ULONGLONG baseline;
    NTSTATUS observed=PtObserve(m,vote,&baseline);
    if (observed!=STATUS_SUCCESS) return observed;
    page->dirty=TRUE;
    NTSTATUS st=m->power->pt.bind(r->object,page->mdl);
    if (st!=STATUS_SUCCESS) {
        page->ambiguous=TRUE;
        return st;
    }
    page->bound=TRUE;
    if (assigned) *assigned=r->va;
    *cpu=page->cpu;
    return STATUS_SUCCESS;
}
static NTSTATUS PtMap(ElishGmuPt *m,ULONG va,SIZE_T size,PVOID *cpu,PVOID *token,
                      ULONGLONG *assigned,ElishGmuBuffer kind)
{
    if (!m->initialized || InterlockedCompareExchange(m->admission,1,0)) {
        if (cpu) *cpu=NULL;
        if (token) *token=NULL;
        if (assigned) *assigned=0;
        return STATUS_INVALID_DEVICE_STATE;
    }
    NTSTATUS st=PtMapEntered(m,va,size,cpu,token,assigned,kind);
    InterlockedDecrement(m->admission);
    return st;
}
static NTSTATUS PtFixed(PVOID ctx,ULONG va,SIZE_T size,PVOID *cpu,PVOID *token)
{
    return PtMap(ctx,va,size,cpu,token,NULL,ElishGmuLog);
}
static NTSTATUS PtInternal(PVOID ctx,ElishGmuBuffer kind,SIZE_T size,ULONGLONG *va,
                           PVOID *cpu,PVOID *token)
{
    if (!va) return STATUS_INVALID_PARAMETER;
    return PtMap(ctx,0,size,cpu,token,va,kind);
}
static NTSTATUS PtFlush(ElishGmuPt *m,PVOID vote)
{
    ULONGLONG before,after;
    NTSTATUS st=PtObserve(m,vote,&before);
    if (st!=STATUS_SUCCESS) return st;
    KeMemoryBarrier();
    st=m->power->pt.flush(m->table.table);
    if (st!=STATUS_SUCCESS) return st;
    KeMemoryBarrier();
    st=PtObserve(m,vote,&after);
    if (st!=STATUS_SUCCESS) return st;
    return after==before+1 ? STATUS_SUCCESS : STATUS_INVALID_DEVICE_STATE;
}
static NTSTATUS PtSyncActive(PVOID ctx,PVOID vote,BOOLEAN *completed)
{
    ElishGmuPt *m=ctx;
    if (!completed) return STATUS_INVALID_PARAMETER;
    *completed=FALSE;
    if (m->draining || m->count!=ELISH_GMU_MAP_COUNT) return STATUS_INVALID_DEVICE_STATE;
    for (ULONG i=0;i<m->count;i++) if (!m->pages[i].bound) return STATUS_INVALID_DEVICE_STATE;
    NTSTATUS st=PtFlush(m,vote);
    if (st==STATUS_SUCCESS) *completed=TRUE;
    return st;
}
static NTSTATUS PtUnmapActive(PVOID ctx,PVOID vote,PVOID token,BOOLEAN *completed)
{
    ElishGmuPt *m=ctx;
    if (!completed) return STATUS_INVALID_PARAMETER;
    *completed=FALSE;
    if (!PtReady(m,vote) || !m->count || token!=&m->pages[m->count-1])
        return STATUS_INVALID_DEVICE_STATE;
    m->draining=TRUE;
    ElishPtPage *page=token;
    PVOID object=m->table.ranges[m->count-1].object;
    if (page->ambiguous) {
        BOOLEAN bound=0xff;
        NTSTATUS st=m->owner.resolve(m->owner.context,object,page->mdl,&bound);
        if (st!=STATUS_SUCCESS) return st;
        if (bound>1 || !PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
        page->bound=bound;
        page->ambiguous=FALSE;
    }
    if (page->bound) {
        ULONGLONG baseline;
        NTSTATUS st=PtObserve(m,vote,&baseline);
        if (st!=STATUS_SUCCESS) return st;
        st=m->power->pt.unbind(object);
        if (st!=STATUS_SUCCESS) {
            page->ambiguous=TRUE;
            return st;
        }
        page->bound=FALSE;
    }
    if (page->dirty) {
        NTSTATUS st=PtFlush(m,vote);
        if (st!=STATUS_SUCCESS) return st;
        page->dirty=FALSE;
    }
    if (m->count==1) {
        if (!PtReady(m,vote)) return STATUS_INVALID_DEVICE_STATE;
        NTSTATUS st=m->owner.close ? m->owner.close(m->owner.context,m->table.lease) :
            PtCloseV1(m,vote);
        if (st!=STATUS_SUCCESS) return st;
        RtlZeroMemory(&m->table,sizeof(m->table));
        m->generation=m->lastCompleted=0;
    }
    PtDrop(page);
    if (!--m->count) {
        m->draining=FALSE;
        m->power->ptHeld=FALSE;
    }
    *completed=TRUE;
    return STATUS_SUCCESS;
}
static NTSTATUS PtSync(PVOID ctx)
{
    ElishGmuPt *m=ctx;
    BOOLEAN done=FALSE;
    return PtSyncActive(m,m->power->held.Context,&done);
}
static NTSTATUS PtUnmap(PVOID ctx,PVOID token)
{
    ElishGmuPt *m=ctx;
    BOOLEAN done=FALSE;
    return PtUnmapActive(m,m->power->held.Context,token,&done);
}
NTSTATUS ElishInitPtBoardLocked(ElishPtBoard *b,const ElishPlatformGrant *g,
    const ElishMmu1Binding *binding,const ElishPtOwner *owner,ElishDdrOwner *ledger,
    ElishApssWdk *apss,const ElishConfigVotes *votes,const ElishConfigService *service)
{
    if (!b || b->pt.initialized || !g || !binding || !owner || !owner->context ||
        !owner->expected.bind || !owner->expected.unbind || !owner->expected.flush || !owner->expected.banks ||
        !owner->pin || !owner->unpin || (!!owner->open != !!owner->close) ||
        (!owner->open && (!owner->expected.create || !owner->expected.destroy ||
         !owner->expected.attach || !owner->expected.detach || !owner->life.exclusive ||
         !owner->life.attached || (!!owner->life.reserve != !!owner->life.unreserve) ||
         (!owner->life.reserve && (!owner->life.acceptRange || !owner->life.rangeRetained ||
          !PtRangeApiMatches(&owner->expected.ranges,&owner->expected.ranges))) ||
         !owner->life.retained)) ||
        !owner->resolve || !owner->observe || !owner->coherentView || !owner->power_held ||
        !g->reset_owner || !g->reset_held || g->log || g->hfi)
        return STATUS_INVALID_PARAMETER;
    ElishGmuPt *m=&b->pt;
    ElishGmuProvider p={binding->pdo,
        {m,ELISH_GMU_KERNEL_SID,ELISH_GMU_KERNEL_CB,PtFixed,PtSync,PtUnmap,PtInternal},
        PtPin,PtUnpin,PtSyncActive,PtUnmapActive};
    NTSTATUS st=ElishInitMmu1BoardLocked(&b->board,g,binding,&p,ledger,apss,votes,service);
    if (st==STATUS_SUCCESS) {
        m->power=&b->board.power;
        m->admission=&b->board.source.admission;
        m->bus=&b->board.source.grant.power;
        m->owner=*owner;
        m->reset_owner=g->reset_owner;
        m->reset_held=g->reset_held;
        m->initialized=TRUE;
    }
    return st;
}
NTSTATUS ElishRetirePtBoardLocked(ElishPtBoard *b)
{
    if (!b || !b->pt.initialized) return STATUS_INVALID_DEVICE_STATE;
    if (InterlockedCompareExchange(&b->board.source.refs,0,0) ||
        b->pt.pinned || b->pt.count || b->pt.table.lease) return STATUS_DEVICE_BUSY;
    NTSTATUS st=ElishRetireMmu1BoardLocked(&b->board);
    if (st==STATUS_SUCCESS) RtlZeroMemory(&b->pt,sizeof(b->pt));
    return st;
}

NTSTATUS ElishBoardDrainLocked(ElishBoardPnp *d)
{
    if (!d || !d->removed || KeGetCurrentIrql()!=PASSIVE_LEVEL)
        return STATUS_INVALID_DEVICE_STATE;
    if (!d->resources) return STATUS_SUCCESS;
    if (InterlockedCompareExchange(&d->storage.board.source.admission,0,0)!=2)
        return STATUS_DEVICE_BUSY;
    NTSTATUS st=ElishRetirePtBoardLocked(&d->storage);
    if (st==STATUS_SUCCESS) {
        d->resources=NULL;
        d->pdo=NULL;
    }
    return st;
}

NTSTATUS ElishBoardPnpLocked(ElishBoardPnp *d,PDEVICE_OBJECT pdo,
    const IO_STACK_LOCATION *s,const ElishBoardResources *r)
{
    if (!d || !pdo || !s || KeGetCurrentIrql()!=PASSIVE_LEVEL ||
        (d->pdo && d->pdo!=pdo)) return STATUS_INVALID_PARAMETER;
    if (s->MajorFunction!=IRP_MJ_PNP) return STATUS_NOT_SUPPORTED;
    ElishPtBoard *b=&d->storage;
    ElishBoardSource *source=&b->board.source;
    switch (s->MinorFunction) {
    case IRP_MN_START_DEVICE:
        if (d->removed || d->online) return STATUS_INVALID_DEVICE_STATE;
        if (!r || !r->grant || !r->grant->profile || r->grant->profile->pdo!=pdo)
            return STATUS_INVALID_PARAMETER;
        if (d->resources) {
            /* A stopped GPU0 filter retains its grant until REMOVE. Do
               not replace the object or resurrect outstanding DMA. */
            ElishMmu1Power *p=&b->board.power;
            if (InterlockedCompareExchange(&source->admission,0,0)!=2 ||
                d->resources!=r || !source->ready || !p->ready ||
                p->busy || p->active || p->file || p->cx || p->gx || p->ptHeld ||
                source->cx || source->active || source->tx.token || source->gpu_claim ||
                source->ledger->config_owner || b->pt.pinned || b->pt.count || b->pt.table.lease)
                return STATUS_DEVICE_BUSY;
            if (InterlockedCompareExchange(&source->admission,0,2)!=2)
                return STATUS_DEVICE_BUSY;
        } else {
            NTSTATUS st=ElishInitPtBoardLocked(b,r->grant,r->binding,r->owner,
                                                r->ledger,r->apss,r->votes,r->service);
            if (st!=STATUS_SUCCESS) return st;
            d->pdo=pdo;
            d->resources=r;
        }
        d->online=TRUE;
        return STATUS_SUCCESS;
    case IRP_MN_QUERY_INTERFACE:
        return d->online ? ElishAnswerBoardGrant(source,pdo,s) : STATUS_NOT_SUPPORTED;
    case IRP_MN_STOP_DEVICE:
    case IRP_MN_SURPRISE_REMOVAL:
    case IRP_MN_REMOVE_DEVICE:
        /* Never wait under the ledger lock for an outstanding acquisition
           that may itself be waiting to take that lock. */
        if (d->resources) InterlockedOr(&source->admission,2);
        d->online=FALSE;
        if (s->MinorFunction==IRP_MN_STOP_DEVICE) return STATUS_SUCCESS;
        d->removed=TRUE;
        if (s->MinorFunction==IRP_MN_SURPRISE_REMOVAL) return STATUS_SUCCESS;
        return ElishBoardDrainLocked(d);
    default:
        return STATUS_NOT_SUPPORTED;
    }
}

/* PnP serializes start/stop/remove. Do not wait for the ledger while
   closing admission. An admitted callback may itself be taking that lock. */
void ElishBlockBoard(ElishBoardLink *link,BOOLEAN permanent)
{
    if (!link->board.resources) return;
    InterlockedOr(&link->board.storage.board.source.admission,2);
    link->board.online=FALSE;
    if (permanent) link->board.removed=TRUE;
}

NTSTATUS ElishUnlinkBoard(ElishBoardLink *link)
{
    if (!link || KeGetCurrentIrql()!=PASSIVE_LEVEL) return STATUS_INVALID_DEVICE_STATE;
    if (!link->board.resources) return STATUS_SUCCESS;
    ElishBlockBoard(link,TRUE);
    ElishDdrLock lock=link->board.resources->ledger->lock;
    if (lock.enter(lock.context)) return STATUS_DEVICE_BUSY;
    NTSTATUS status=ElishBoardDrainLocked(&link->board);
    lock.leave(lock.context);
    if (status==STATUS_SUCCESS) {
        INTERFACE h=link->pin;
        RtlZeroMemory(link,sizeof(*link));
        h.InterfaceDereference(h.Context);
    }
    return status;
}

/* Compare only under a pinned board lifetime. Never overwrite the
   published copy on restart, even if the new input looks usable. */
static NTSTATUS ResolveBoardMmu(ElishBoardLink *link,const ElishBoardResources *r)
{
    const ElishPtV1 empty={0};
    if (!r->binding || !r->owner || r->binding->pdo!=r->grant->profile->mmu1_pdo ||
        r->binding->pdo==r->grant->profile->pdo ||
        !RtlEqualMemory(&r->owner->expected,&empty,sizeof(empty)))
        return STATUS_DEVICE_CONFIGURATION_ERROR;
    ElishMmu1Binding b=*r->binding;
    ElishPtV1 api={0};
    NTSTATUS st=ElishResolveMmu1V1(&b,&api);
    if (st!=STATUS_SUCCESS) return st;
    if (link->board.resources) {
        return b.pdo==link->identity.pdo && b.vote==link->identity.vote &&
            b.mmu_context==link->identity.mmu_context &&
            RtlEqualMemory(&api,&link->ptOwner.expected,sizeof(api))
            ? STATUS_SUCCESS : STATUS_DEVICE_CONFIGURATION_ERROR;
    }
    link->identity=b;
    link->ptOwner=*r->owner;
    link->ptOwner.expected=api;
    link->resolved=*r;
    link->resolved.binding=&link->identity;
    link->resolved.owner=&link->ptOwner;
    return STATUS_SUCCESS;
}

/* Never combine grants from different owners. Prefer the established v5
   service on first start. Only NOT_SUPPORTED permits the resource path.
   On restart revalidate the original provider before reopening admission. */
NTSTATUS ElishFetchBoardGrant(ElishBoardLink *link,PDEVICE_OBJECT pdo,PDEVICE_OBJECT lower,
    BOOLEAN existing,ElishQueryLower query,ElishGrantInterface *out)
{
    if (link) RtlZeroMemory(&link->trace,sizeof(link->trace));
    if (!link || !pdo || !lower || !query || !out || KeGetCurrentIrql()!=PASSIVE_LEVEL ||
        link->board.online || link->board.removed) return STATUS_INVALID_DEVICE_STATE;
    RtlZeroMemory(out,sizeof(*out));
    if (!link->board.resources) {
        NTSTATUS direct=query(lower,&ElishGrantGuid,ELISH_GRANT_VERSION,
                              (USHORT)sizeof(*out),&out->header);
        link->trace.directQueried=TRUE;
        link->trace.direct=direct;
        if (direct!=STATUS_NOT_SUPPORTED || existing) return direct;
        RtlZeroMemory(out,sizeof(*out));
    }
    ElishBoardInput input={0};
    NTSTATUS status=query(lower,&ElishBoardInputGuid,ELISH_BOARD_INPUT_VERSION,
                          (USHORT)sizeof(input),&input.header);
    link->trace.inputQueried=TRUE;
    link->trace.input=status;
    if (status!=STATUS_SUCCESS) return NT_SUCCESS(status) ? STATUS_INVALID_DEVICE_STATE : status;
    INTERFACE h=input.header;
    const ElishBoardResources *r=input.resources;
    if (!h.InterfaceDereference) return STATUS_DEVICE_CONFIGURATION_ERROR;
    status=STATUS_DEVICE_CONFIGURATION_ERROR;
    BOOLEAN retain=FALSE;
    if (h.Size==sizeof(input) && h.Version==ELISH_BOARD_INPUT_VERSION &&
        (input.capabilities & ELISH_BOARD_NONBLOCKING_REMOVE) &&
        h.InterfaceReference && h.Context && r && r->ledger && r->ledger->lock.enter &&
        r->ledger->lock.leave && r->grant && r->grant->profile && r->grant->profile->pdo==pdo &&
        (!link->board.resources || (link->origin==r && link->pin.Context==h.Context &&
         ((link->board.resources==&link->resolved)==!!(input.capabilities & ELISH_BOARD_RESOLVE_MMU1)) &&
         link->pin.InterfaceReference==h.InterfaceReference &&
         link->pin.InterfaceDereference==h.InterfaceDereference))) {
        const ElishBoardResources *origin=r;
        if (input.capabilities & ELISH_BOARD_RESOLVE_MMU1) {
            link->trace.mmuQueried=TRUE;
            link->trace.mmu=ResolveBoardMmu(link,r);
            if (link->trace.mmu!=STATUS_SUCCESS) {
                h.InterfaceDereference(h.Context);
                return link->trace.mmu;
            }
            r=&link->resolved;
        }
        ElishDdrLock lock=r->ledger->lock;
        status=STATUS_DEVICE_BUSY;
        if (!lock.enter(lock.context)) {
            IO_STACK_LOCATION event={0};
            event.MajorFunction=IRP_MJ_PNP;
            event.MinorFunction=IRP_MN_START_DEVICE;
            status=ElishBoardPnpLocked(&link->board,pdo,&event,r);
            link->trace.startCalled=TRUE;
            link->trace.start=status;
            if (status==STATUS_SUCCESS) {
                if (!link->pin.InterfaceDereference) {
                    if (r==&link->resolved)
                        link->board.storage.board.power.resolved_api=&link->ptOwner.expected;
                    link->pin=h;
                    link->origin=origin;
                    retain=TRUE;
                }
                event.MinorFunction=IRP_MN_QUERY_INTERFACE;
                event.Parameters.QueryInterface.InterfaceType=&ElishGrantGuid;
                event.Parameters.QueryInterface.Version=ELISH_GRANT_VERSION;
                event.Parameters.QueryInterface.Size=(USHORT)sizeof(*out);
                event.Parameters.QueryInterface.Interface=&out->header;
                status=ElishBoardPnpLocked(&link->board,pdo,&event,NULL);
                link->trace.grantQueried=TRUE;
                link->trace.grant=status;
                if (status!=STATUS_SUCCESS) ElishBlockBoard(link,FALSE);
            }
            lock.leave(lock.context);
        }
    }
    if (!retain) {
        if (!link->board.resources && link->trace.mmuQueried) {
            RtlZeroMemory(&link->resolved,sizeof(link->resolved));
            RtlZeroMemory(&link->identity,sizeof(link->identity));
            RtlZeroMemory(&link->ptOwner,sizeof(link->ptOwner));
        }
        h.InterfaceDereference(h.Context);
    }
    return status;
}
