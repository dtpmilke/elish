"""Offline counterfactual only. No driver or device writes."""
from profile import (HERE,BASE,SOURCE,checked,PINS,profile,inputs,SUB,SCRATCH,simulate,
                     require,delta,audit,maps,json,deepcopy)
from replay import transform,TemporaryDirectory
from pathlib import Path

def test():
    before,_,donor=inputs()
    previous=BASE/"work/tasks/slpi-uefi-20261123/SYSTEM_LATEST"
    checked(previous,"e08bbf96133ce840e27157f50234e8dce8b055f26b33d33cc8628c034de350e8")
    legacy=profile(previous)[SUB+"GFXSUC"]
    require(legacy["MemoryAddress"]==0x86820000 and legacy["MemoryReservation"]==0x5000,"legacy range")
    # Explore packing two allocations into the historical five pages. This
    # does not establish ownership or permitted PGCM granularity in hardware.
    case=deepcopy(donor)
    case[SUB+"VENUS"]=before[SUB+"VENUS"]
    case["PGCM"]={"BaseAddress":legacy["MemoryAddress"],"Size":legacy["MemoryReservation"]}
    pool,records,free=simulate(case)
    areas=maps()
    report=audit(case,areas)
    require(not free and not report["outside"] and not report["ram"] and not report["dt_at_implicit"],"coverage")
    require(records["ADSP"]==areas[2]["adsp"] and records["VENUS"]==areas[2]["video"],"carveouts")
    require(records[SCRATCH]==(0x86821000,0x86825000),"implicit")
    require(records["GFXSUC"]==(0x86820000,0x86821000),"E4")
    ops,undo=delta(before,case),delta(case,before)
    with TemporaryDirectory(dir=HERE,prefix="variant-") as folder:
        orig,tested,back=[Path(folder)/name for name in ("base.hiv","test.hiv","undo.hiv")]
        orig.write_bytes(checked(SOURCE,PINS[SOURCE]))
        transform(orig,tested,ops,before,case)
        transform(tested,back,undo,case,before)
    (HERE/"simulation.json").write_text(json.dumps(dict(deploy=False,
        risk="PGCM base/size and firmware ownership unverified. Offline simulation only.",
        ranges=report,forward=ops,undo=undo),indent=2)+"\n",encoding="utf8")
    print("PASS offline five-page packing, VENUS retained, zero residual PGCM, no SPSS overlap, WDK rollback.")
    print("Unverified placement. Do not install.")
if __name__=="__main__":
    test()
