from dx import *
import io,contextlib
secs=[
 (0x13424,0x13514,'HAL_DSI_PhyFxnsInit: чтение DSI_HW_VERSION, проверка maj=2/min=4, заполнение vtable 0x46778 (11 слотов)'),
 (0x13514,0x13624,'диспетчеры слотов vtable: 13514=S1 13548=S4(PhyEnable) 13564=S5(PLL) 13580=S2 135a8=S6(timing) 135d8=S8(lane ctl) 135f4=S9 13610=S10'),
 (0x11bac,0x11bd8,'HAL_DSI_ReadVersion: [MDSS+0x94000] -> maj=w>>28, min=(w>>16)&0xfff, step=w&0xffff'),
 (0x11bd8,0x11ccc,'CTRL: DSI_CTRL (ctrl+4) из 12 qword-флагов (bit8=CLK lane = (cphy==0), bits4..7 = lane0..3, bit1=video, bit2=cmd, bit0=EN)'),
 (0x11ccc,0x11d18,'CTRL: DSI_CPHY_MODE_CTRL (ctrl+0x2D8) bit0 := (arg==1)'),
 (0x13aa0,0x13bf8,'PHY: CLK_CFG0 (PHY+0x10) + расчёт делителей; C-PHY: symbol = 7*(bitclk>>4)'),
 (0x13934,0x13a9c,'расчёт [cfg+0x48] (значение CLK_CFG1[1:0]: D-PHY=1; C-PHY: bpp24 или (bpp16&&2 lanes) -> 3, иначе 0) и т.п.'),
 (0x13bf8,0x13c84,'S1 PhyDisable (PHY+0x24=0, PHY+0x3c=0); S2 PllCntrl (PHY+0x3c=(x==1)); S3 stub'),
 (0x13c84,0x13f44,'S4 PhyEnable: ожидание PHY_STATUS(+0x140)bit0 до 10x500us, затем ветки C-PHY / D-PHY, циклы по линиям 0x15528 (C) / 0x155ec (D)'),
 (0x13f44,0x14834,'S5 PLL configure + PLL_CNTRL=1 + опрос lock PLL+0x1b0 + CTRL_3/CLK_CFG1/RBUF (включая 0x1474c,0x1478c,0x147dc,0x14814)'),
 (0x14834,0x15370,'S6 PHY timing: C-PHY ветка 14b84..14c58 (GLBL_CTRL=0x40, VREG0=0x50, VREG1=0x54, T0,T4..T11); D-PHY ветка 14c5c.. (T0..T13)'),
 (0x1537c,0x15528,'S8 lane ctl (cmd2->13654 LANE_CTRL1..3 биты; cmd5 lane swap LANE_CFG0/1; cmd6->147dc), S9, S10'),
 (0x13654,0x13768,'LANE_CTRL1..3 (PHY+0xa4,+0xa8,+0xac) битовые операции'),
 (0x15528,0x156a4,'lane config C-PHY (линии 0..3) / D-PHY 0x155ec (0..4)'),
 (0x156a4,0x156e0,'lane index -> смещение блока линии (таблица 0x36960: 0,0x80,0x100,0x180,0x200)'),
 (0x11350,0x11448,'ctrl reset: DSI_CTRL=0, +0x118 pulse, +0xbc, +0x1ec pulse, 0x12d84, 0x12f04'),
 (0xfccc,0xfd7c,'DSIDriver_Init(Open): HAL select, ctrl reset, S4 PhyEnable, (LP11)->DSI_CTRL=0x1f1'),
 (0xfd7c,0xfdc4,'cfg->phycfg copy: cfg+0x78 (CPhyMode) -> phycfg+0x40'),
 (0x10fb8,0x10fb8,''),
 (0x110f0,0x112e4,'DSIDriver_ConfigureClocks: S5 PLL -> S6 timing -> 0x15b70 -> S8(cmd6)'),
 (0x10014,0x10234,'DSIDriver set-mode cfg store: [cfg+0x40] -> (0x44db8+ctrl*0xcd8)+0xcd8 (флаг C-PHY для ctrl)'),
 (0x10b30,0x10c70,'ctrl enable: DSI_CTRL (11bd8) + CPHY_MODE_CTRL (11ccc) if flag'),
 (0xf5a8,0xf6bc,'HAL cmd 2: DSI_CTRL + CPHY_MODE_CTRL if flag'),
 (0xf70c,0xf7ac,'HAL cmd 7: PHY config (S4) -> PLL (S5)'),
 (0xf82c,0xf864,'HAL cmd 14 (0xe): диспетч подкоманд'),
 (0xdd90,0xde60,'DSIDriver_Init loop: копирование cfg (в т.ч. [attr+0x218]=DSICPhyMode -> cfg+0x78)'),
 (0xe0b4,0xe150,'SetMode cfg build: [attr+0x218] -> stack+0x3d0'),
 (0x1815c,0x18260,'XML parser: init panel struct (0x49ba0, size 0x668)'),
 (0x17df4,0x17fb0,'MDPExitBoot'),
 (0x1be64,0x1c030,'UEFIDisplayInfo builder (0x78 bytes)'),
 (0x1bb50,0x1bbe4,'SetVariable(L"UEFIDisplayInfo", GOP-GUID, attr=6, size, data)'),
 (0x1bbe4,0x1bc28,'SetVariable-wrapper #2 (DisplaySplashBufferInfo)'),
]
with open('06-disasm-key-functions.txt','w',encoding='utf-8') as f:
    f.write('# DisplayDxe.efi sha1 177db11876ad333ba70a59ac5e7893f82bda14d4 ; RVA = файловое смещение (ImageBase=0); capstone AArch64\n')
    for a,b,t in secs:
        if a==b: continue
        f.write('\n\n##### %x..%x : %s\n'%(a,b,t))
        for i in dis(a,b): f.write(fmt(i)+'\n')
print('ok')
