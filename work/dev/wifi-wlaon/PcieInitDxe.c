/*
 * PcieInitDxe — подъём PCIe0 (QCA6390) на elish до загрузки Windows и установка MCFG.
 * Последовательность та же, что в Windows-драйвере elishpcie (проверена на железе 2026-11-01):
 * Linux pcie-qcom (1_9_0), phy-qcom-qmp-pcie (sm8250 gen3x1), gcc-sm8250, cnss2 WLAN_EN.
 * MCFG ставится ТОЛЬКО если линк поднялся и на шине 1 есть устройство — иначе pci.sys
 * не тронет выключенный контроллер. Итог пишется в переменную ElishPcie (BS|RT, volatile).
 */
#include <Uefi.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/UefiRuntimeServicesTableLib.h>
#include <Library/BaseMemoryLib.h>
#include <Library/IoLib.h>
#include <Library/DebugLib.h>
#include <Protocol/AcpiTable.h>
#include <IndustryStandard/Acpi.h>
#include <IndustryStandard/MemoryMappedConfigurationSpaceAccessTable.h>

#include <Library/PrintLib.h>
#include <Library/DxeServicesTableLib.h>
#include "phytbl.h"

#ifndef ELISH_INSTALL_MCFG
#define ELISH_INSTALL_MCFG 1      /* v5e: MCFG ставится только при живом линке */
#endif

#define GCC        0x00100000UL
#define TLMMN      0x0F900000UL
#define PARF       0x01C00000UL
#define PHY        0x01C06000UL
#define DBI        0x60000000UL
#define CFG1       0x60100000UL
#define MEM_BASE   0x60200000UL
#define MEM_LIMIT  0x61FEFFFFUL

#define PHY_PCS_SW_RESET           0x800
#define PHY_PCS_START_CONTROL      0x844
#define PHY_PCS_PCS_STATUS1        0x814
#define PHY_PCS_POWER_DOWN_CONTROL 0x840

/* Шаг (б): WLAON/QFPROM_PWR_CTRL в пространстве QCA6390, доступ через remap-окно BAR0.
 * Linux: cnss2/pci.c:389-426 (окно), 1221-1275 (RMW), 1965 (вызов до MHI);
 * reg.h:7,66-71 (селектор/данные), 207-209 (адрес и маски 0x4|0x1). */
#define WLAON_OFF     0x01F8031CUL
#define WLAON_SEL     (0x40000000UL | ((WLAON_OFF >> 19) & 0x3FUL))  /* 0x4000003F */
#define WLAON_DATA    (0x80000UL + (WLAON_OFF & 0x7FFFFUL))           /* 0x8031C */
#define WLAON_MASK    0x00000005UL

typedef struct {
  UINT32 Bar;      /* назначенный EP BAR0 (младшие 32 бита), 0 — не назначен */
  UINT32 Size;     /* размер BAR0 в байтах, 0 — не определён */
  UINT32 Before;   /* QFPROM_PWR_CTRL до очистки, 0xFFFFFFFF — чтение не удалось */
  UINT32 After;    /* QFPROM_PWR_CTRL после очистки */
  UINT32 Status;   /* WLAON_* */
} WLAON_INFO;

#define WLAON_OK           0
#define WLAON_NO_SIZE      1   /* размер BAR0 не определён / не помещается в окно */
#define WLAON_BAR_MISMATCH 2   /* BAR0 не прочитался обратно; BAR восстановлен */
#define WLAON_NO_MAP       3   /* GCD/MapMmio не дали MMIO-окно; доступа не было */
#define WLAON_READ_FAIL    4   /* до чтения 0xFFFFFFFF — очистка не выполнялась */
#define WLAON_VERIFY_FAIL  5   /* после записи биты 0x5 всё ещё стоят */
#define WLAON_NOT_RUN      6   /* блок не выполнялся (линк не поднялся) */

STATIC WLAON_INFO mWlaon;

STATIC UINT32 R(UINTN A) { return MmioRead32(A); }
STATIC VOID   W(UINTN A, UINT32 V) { MmioWrite32(A, V); }
STATIC VOID   S(UINTN A, UINT32 M) { MmioOr32(A, M); }
STATIC VOID   C(UINTN A, UINT32 M) { MmioAnd32(A, ~M); }
STATIC VOID   Ms(UINTN N) { gBS->Stall(N * 1000); }

STATIC BOOLEAN
Poll(UINTN A, UINT32 Mask, UINT32 Want, UINTN Us)
{
  UINTN T;
  for (T = 0; T < Us; T += 10) {
    if ((R(A) & Mask) == Want) return TRUE;
    gBS->Stall(10);
  }
  return (R(A) & Mask) == Want;
}

STATIC VOID
GpioOut(UINTN N, UINT32 Func, UINT32 Pull, BOOLEAN High)
{
  W(TLMMN + N * 0x1000 + 4, High ? 2 : 0);
  W(TLMMN + N * 0x1000, (Pull & 3) | ((Func & 0xF) << 2) | (1u << 9));
  W(TLMMN + N * 0x1000 + 4, High ? 2 : 0);
}

STATIC VOID
GpioIn(UINTN N, UINT32 Func, UINT32 Pull)
{
  W(TLMMN + N * 0x1000, (Pull & 3) | ((Func & 0xF) << 2));
}

STATIC VOID
Atu(UINT32 Idx, UINT32 Type, UINT32 Base, UINT32 Limit, UINT32 Target, UINT32 Ctrl2)
{
  UINTN A = DBI + 0x1000 + (Idx << 9);
  W(A + 0x08, Base);  W(A + 0x0C, 0);
  W(A + 0x10, Limit); W(A + 0x20, 0);
  W(A + 0x14, Target); W(A + 0x18, 0);
  W(A + 0x00, Type);
  W(A + 0x04, 0x80000000u | Ctrl2);
  Poll(A + 0x04, 0x80000000u, 0x80000000u, 1000);
}

/* GCC и PCIe не описаны в MemoryMapLib elish (Qualcomm-драйверы отображают их сами через HWIO),
 * без этого первое же обращение даёт Synchronous Exception (v5/v5b/v5c). */
STATIC EFI_STATUS
MapMmio(EFI_PHYSICAL_ADDRESS Base, UINT64 Len)
{
  EFI_GCD_MEMORY_SPACE_DESCRIPTOR D;
  EFI_PHYSICAL_ADDRESS            A = Base, End = Base + Len, E;
  EFI_STATUS                      St;

  /* идём по дескрипторам GCD: часть диапазона может быть уже заведена HWIODxe */
  while (A < End) {
    St = gDS->GetMemorySpaceDescriptor(A, &D);
    if (EFI_ERROR(St)) return St;
    E = D.BaseAddress + D.Length;
    if (E > End) E = End;
    if (D.GcdMemoryType == EfiGcdMemoryTypeNonExistent) {
      St = gDS->AddMemorySpace(EfiGcdMemoryTypeMemoryMappedIo, A, E - A, EFI_MEMORY_UC);
      if (EFI_ERROR(St)) return St;
    }
    if (D.GcdMemoryType == EfiGcdMemoryTypeNonExistent || D.GcdMemoryType == EfiGcdMemoryTypeMemoryMappedIo) {
      St = gDS->SetMemorySpaceAttributes(A, E - A, EFI_MEMORY_UC);
      if (EFI_ERROR(St)) return St;
    }
    A = E;
  }
  return EFI_SUCCESS;
}

/* Всё окно [Base, Base+Len) должно быть NonExistent или уже MMIO. Если GCD считает
 * его RAM/Reserved, MapMmio не меняет атрибуты, и запись уйдёт в память, а не в устройство. */
STATIC BOOLEAN
MmioRangeFree(EFI_PHYSICAL_ADDRESS Base, UINT64 Len)
{
  EFI_GCD_MEMORY_SPACE_DESCRIPTOR D;
  EFI_PHYSICAL_ADDRESS            A = Base, End = Base + Len, E;

  while (A < End) {
    if (EFI_ERROR(gDS->GetMemorySpaceDescriptor(A, &D))) return FALSE;
    if (D.GcdMemoryType != EfiGcdMemoryTypeNonExistent &&
        D.GcdMemoryType != EfiGcdMemoryTypeMemoryMappedIo) return FALSE;
    E = D.BaseAddress + D.Length;
    if (E <= A) return FALSE;
    if (E > End) E = End;
    A = E;
  }
  return TRUE;
}

/* Размер EP BAR0 стандартной пробой маски. Возвращает байты и восстанавливает
 * исходные BAR0/BAR1 и команду. Размер берём из младшего слова: BAR0 обязан
 * лежать в 32-битном MEM-окне, BAR ≥ 4 ГБ в него всё равно не поместится. */
STATIC UINT64
Bar0Size(UINT32 *OrigLo, UINT32 *OrigHi, BOOLEAN *Is64)
{
  UINT32 Cmd, Lo, Hi, Raw, Mask;
  UINT64 Size;

  Cmd     = R(CFG1 + 0x04);
  Lo      = R(CFG1 + 0x10);
  *Is64   = ((Lo & 0x1u) == 0 && (Lo & 0x6u) == 0x4u);
  Hi      = *Is64 ? R(CFG1 + 0x14) : 0;
  *OrigLo = Lo;
  *OrigHi = Hi;

  W(CFG1 + 0x04, Cmd & 0xFFFCu);          /* Memory Space off на время пробы */
  W(CFG1 + 0x10, 0xFFFFFFFFu);
  if (*Is64) W(CFG1 + 0x14, 0xFFFFFFFFu);
  Raw = R(CFG1 + 0x10);
  W(CFG1 + 0x10, Lo);
  if (*Is64) W(CFG1 + 0x14, Hi);
  W(CFG1 + 0x04, Cmd & 0xFFFFu);

  if ((Lo & 0x1u) != 0 || (Raw & 0x1u) != 0) return 0;   /* не memory BAR */
  if ((Raw & 0x6u) != (Lo & 0x6u)) return 0;             /* тип изменился */
  Mask = Raw & 0xFFFFFFF0u;
  if (Mask == 0) return 0;
  Size = (~(UINT64)Mask) + 1;
  if (Size < 0x90000u || (Size & (Size - 1)) != 0) return 0;
  if (Size > (UINT64)(MEM_LIMIT - MEM_BASE + 1)) return 0;
  return Size;
}

/* Шаг (б): очистка QFPROM_PWR_CTRL (0x1F8031C) через окно 0x3F, как cnss2.
 * BAR0 назначается только внутри уже настроенного ATU MEM 1:1 (MEM_BASE..MEM_LIMIT).
 * Любая неудача — без записи в WLAON; BAR0 при ошибке назначения восстанавливается. */
STATIC VOID
WlaonClear(VOID)
{
  UINT32  OrigLo, OrigHi, Cmd;
  UINT64  Size, Addr;
  BOOLEAN Is64;

  OrigLo = 0;
  OrigHi = 0;
  Is64   = FALSE;
  mWlaon.Bar    = 0;
  mWlaon.Size   = 0;
  mWlaon.Before = 0xFFFFFFFFu;
  mWlaon.After  = 0;
  mWlaon.Status = WLAON_NO_SIZE;

  Size = Bar0Size(&OrigLo, &OrigHi, &Is64);
  if (Size == 0) return;
  mWlaon.Size = (UINT32)Size;

  /* выравнивание по размеру BAR: MEM_BASE не обязан быть кратен 4 МБ */
  Addr = ((UINT64)MEM_BASE + Size - 1) & ~(Size - 1);
  if (Addr < (UINT64)MEM_BASE || Addr + Size - 1 > (UINT64)MEM_LIMIT) return;

  Cmd = R(CFG1 + 0x04);
  W(CFG1 + 0x04, Cmd & 0xFFFCu);          /* MSE off, пока меняем BAR */
  W(CFG1 + 0x10, (UINT32)Addr);
  if (Is64) W(CFG1 + 0x14, (UINT32)(Addr >> 32));
  Cmd = R(CFG1 + 0x04);
  W(CFG1 + 0x04, (Cmd & 0xFFFFu) | 0x6u); /* Memory Space | Bus Master у EP */

  if ((R(CFG1 + 0x10) & 0xFFFFFFF0u) != (UINT32)Addr ||
      (Is64 && R(CFG1 + 0x14) != (UINT32)(Addr >> 32))) {
    W(CFG1 + 0x04, Cmd & 0xFFFCu);
    W(CFG1 + 0x10, OrigLo);
    if (Is64) W(CFG1 + 0x14, OrigHi);
    W(CFG1 + 0x04, Cmd & 0xFFFFu);
    mWlaon.Status = WLAON_BAR_MISMATCH;
    return;
  }
  mWlaon.Bar    = (UINT32)Addr;
  mWlaon.Status = WLAON_NO_MAP;

  /* если GCD считает окно RAM/Reserved — не трогаем: запись ушла бы в память */
  if (!MmioRangeFree((EFI_PHYSICAL_ADDRESS)Addr, 0x90000)) return;
  if (EFI_ERROR(MapMmio((EFI_PHYSICAL_ADDRESS)Addr, 0x90000))) return;

  W((UINTN)(Addr + 0x310Cu), (UINT32)WLAON_SEL);
  mWlaon.Before = R((UINTN)(Addr + WLAON_DATA));
  if (mWlaon.Before == 0xFFFFFFFFu) { mWlaon.Status = WLAON_READ_FAIL; return; }

  W((UINTN)(Addr + WLAON_DATA), mWlaon.Before & ~((UINT32)WLAON_MASK));
  mWlaon.After  = R((UINTN)(Addr + WLAON_DATA));
  mWlaon.Status = ((mWlaon.After & WLAON_MASK) == 0) ? WLAON_OK : WLAON_VERIFY_FAIL;
}

/* APPS SMMU: у UEFI нет правила для PCIe0 (SID 0x1c00/0x7f), а sCR0.USFCFG=1 — первый же DMA QCA6390
 * даёт fault и гипервизор сбрасывает SoC. Делаем как банки самого UEFI и qcom_smmu_cfg_probe в Linux:
 * S1-банк с SCTLR.M=0 (трансляции нет) + SMR/S2CR на него. Возвращает индекс SMR или 0xFF. */
#define SMMU 0x15000000UL
STATIC UINT32
SmmuBypassPcie(VOID)
{
  UINT32 Id0, Id1, N, Ncb, Pg, CbBase, I, Free = 0xFF, Cb, Ref = 0;

  if (EFI_ERROR(MapMmio(SMMU, 0x100000))) return 0xFE;
  Id0 = R(SMMU + 0x20); Id1 = R(SMMU + 0x24);
  N = Id0 & 0xFF; Ncb = Id1 & 0xFF;
  Pg = (Id1 & (1u << 31)) ? 0x10000 : 0x1000;
  CbBase = (1u << (((Id1 >> 28) & 7) + 1)) * Pg;
  Cb = Ncb - 1;
  for (I = 0; I < N; I++) {
    UINT32 Smr = R(SMMU + 0x800 + 4 * I);
    if ((Smr >> 31) && (Smr & 0x7FFF) == 0x1c00) return I;
    if (!(Smr >> 31) && Free == 0xFF) Free = I;
  }
  if (Free == 0xFF || CbBase + (Cb + 1) * Pg > 0x100000 || R(SMMU + Pg + 4 * Cb) != 0) return 0xFD;
  for (I = 0; I < 6; I++) if (R(SMMU + Pg + 4 * I)) { Ref = R(SMMU + Pg + 4 * I); break; }
  if (!Ref) Ref = 0x0001f000;
  /* SCTLR.M=0 + атрибуты bypass-транзакций: Normal WB (MemAttr 0xF, MTCFG), inner shareable, RA/WA —
   * DMA снупит кэши CPU; без этого при _CCA=1 портятся образ прошивки (BHI 0xef128100) и кольца DP (TX stuck) */
  W(SMMU + CbBase + Cb * Pg, (2u << 26) | (2u << 24) | (2u << 22) | (1u << 20) | (0xFu << 16));
  W(SMMU + CbBase + Cb * Pg + 0x58, 0xFFFFFFFF);  /* FSR */
  W(SMMU + Pg + 0x800 + 4 * Cb, 1);               /* CBA2R VA64 */
  W(SMMU + Pg + 4 * Cb, Ref);                     /* CBAR как у банков UEFI */
  W(SMMU + 0xC00 + 4 * Free, Cb);                 /* S2CR translate -> CB */
  W(SMMU + 0x800 + 4 * Free, 0x80000000u | (0x7Fu << 16) | 0x1c00);
  W(SMMU + 0x70, 0); (VOID)R(SMMU + 0x74);
  return Free;
}

/* 0 — успех, иначе номер шага, на котором упали */
STATIC UINT32
BringUp(UINT32 *Id)
{
  UINTN  i;
  UINT32 V = 0;
  STATIC CONST UINT32 Branch[] = { 0x6f004, 0x8c004, 0x6f02c, 0x8d058, 0x9000c };

  ZeroMem(&mWlaon, sizeof(mWlaon));
  mWlaon.Before = 0xFFFFFFFFu;
  mWlaon.Status = WLAON_NOT_RUN;

  GpioOut(79, 0, 1, FALSE);           /* PERST# в сбросе */
  GpioIn(80, 1, 3);                   /* CLKREQ: pci_e0, pull-up */
  GpioIn(81, 0, 3);                   /* WAKE: вход, pull-up */
  GpioOut(20, 0, 1, TRUE);            /* WLAN_EN */
  GpioOut(21, 0, 1, TRUE);            /* BT_EN (QCA6390, DT bt_qca6390 qca,bt-reset-gpio) */
  Ms(100);

  C(GCC + 0x6b004, 1);                /* GDSC PCIE_0 */
  if (!Poll(GCC + 0x6b004, 0x80000000u, 0x80000000u, 5000)) return 1;

  W(GCC + 0x6b03c, 1); W(GCC + 0x6b040, 0); W(GCC + 0x6b044, 0); W(GCC + 0x6b048, 0);
  S(GCC + 0x6b038, 1);                /* aux RCG: TCXO 19.2 МГц */
  Poll(GCC + 0x6b038, 1, 0, 1000);
  W(GCC + 0x6f018, (1u << 8) | 11);   /* refgen RCG: GPLL0/6 = 100 МГц */
  S(GCC + 0x6f014, 1);
  Poll(GCC + 0x6f014, 1, 0, 1000);

  S(GCC + 0x52008, 0x3F);             /* slv, mstr, cfg, aux, pipe, q2a */
  for (i = 0; i < ARRAY_SIZE(Branch); i++) S(GCC + Branch[i], 1);
  gBS->Stall(100);
  if (!Poll(GCC + 0x6b024, 0x80000000u, 0, 2000) || !Poll(GCC + 0x6b028, 0x80000000u, 0, 2000) ||
      !Poll(GCC + 0x6b014, 0x80000000u, 0, 2000) || !Poll(GCC + 0x6b01c, 0x80000000u, 0, 2000)) return 2;

  S(GCC + 0x6b000, 1); Ms(2); C(GCC + 0x6b000, 1); Ms(2);   /* PCIE_0_BCR */

  W(PARF + 0x1000, 4);                /* RC */
  C(PARF + 0x040, 1);
  W(PARF + 0x350, DBI); W(PARF + 0x354, 0);
  W(PARF + 0x634, DBI + 0x1000); W(PARF + 0x638, 0);
  W(PARF + 0x358, 0); W(PARF + 0x35c, 0x80000000u);
  C(PARF + 0x000, 1u << 29);
  S(PARF + 0x174, 1u << 4);
  C(PARF + 0x020, 1u << 5);
  S(PARF + 0x1a8, 1u << 31);

  S(GCC + 0x6c01c, 1); Ms(1); C(GCC + 0x6c01c, 1); Ms(1);   /* PCIE_0_PHY_BCR */
  S(PHY + PHY_PCS_POWER_DOWN_CONTROL, 3);
  for (i = 0; i < ARRAY_SIZE(kPhyTbl); i++) W(PHY + kPhyTbl[i][0], kPhyTbl[i][1]);
  C(PHY + PHY_PCS_SW_RESET, 1);
  S(PHY + PHY_PCS_START_CONTROL, 3);
  Ms(2);
  if (!Poll(PHY + PHY_PCS_PCS_STATUS1, 1u << 6, 0, 20000)) return 3;

  W(PARF + 0x380, DBI); W(PARF + 0x384, 0);                 /* ECAM = DBI */
  W(PARF + 0x360, 0); W(PARF + 0x364, 0); W(PARF + 0x368, 0xFFFFFFFF); W(PARF + 0x36c, 0xFFFFFFFF);
  W(PARF + 0x370, 0); W(PARF + 0x374, 0); W(PARF + 0x378, 0xFFFFFFFF); W(PARF + 0x37c, 0xFFFFFFFF);

  S(DBI + 0x8bc, 1);
  W(DBI + 0x10, 0); W(DBI + 0x14, 0);
  /* класс корневого порта: по умолчанию FF0000, без 060400 Windows не считает его мостом
     и шину 1 не сканирует (Linux так же правит в dw_pcie_setup_rc) */
  W(DBI + 0x08, (R(DBI + 0x08) & 0xFFu) | 0x06040000u);
  W(DBI + 0x18, (R(DBI + 0x18) & 0xFF000000u) | 0x00010100u);
  C(DBI + 0x8bc, 1);
  Atu(0, 4, CFG1, CFG1 + 0xFFFFF, 0, 1u << 28);             /* шина 1, CFG0, shift mode */
  Atu(1, 0, MEM_BASE, MEM_LIMIT, MEM_BASE, 0);              /* MEM 1:1 */
  W(DBI + 4, R(DBI + 4) | 0x6);

  Ms(100);
  GpioOut(79, 0, 1, TRUE);            /* PERST# снять */
  Ms(1);
  S(PARF + 0x1b0, 1u << 8);           /* LTSSM */

  for (i = 0; i < 100; i++) {
    V = R(DBI + 0x72c);
    if ((V & (1u << 4)) && !(V & (1u << 29))) break;
    Ms(10);
  }
  if (!(V & (1u << 4))) return 4;
  Ms(100);
  *Id = R(CFG1);
  if (*Id == 0xFFFFFFFF || *Id == 0) return 5;

  /* Шаг (б): сброс WLAON/QFPROM. Ошибка шага не валит линк — статус уходит в ElishPcie.
   * 17cb:1101 — QCA6390 (cnss2/bus.h:16-17); чужое устройство на шине 1 не трогаем. */
  if (*Id == 0x110117CBu) WlaonClear();
  return 0;
}

#pragma pack(1)
typedef struct {
  EFI_ACPI_MEMORY_MAPPED_CONFIGURATION_BASE_ADDRESS_TABLE_HEADER                Hdr;
  EFI_ACPI_MEMORY_MAPPED_ENHANCED_CONFIGURATION_SPACE_BASE_ADDRESS_ALLOCATION_STRUCTURE Seg0;
} ELISH_MCFG;
#pragma pack()

STATIC EFI_EVENT mReadyEv;

STATIC
VOID
EFIAPI
OnReadyToBoot(IN EFI_EVENT Event, IN VOID *Context)
{
  EFI_ACPI_TABLE_PROTOCOL *Acpi;
  ELISH_MCFG               T;
  UINTN                    Key;
  UINT32                   Res[9];
  EFI_STATUS               St = EFI_NOT_STARTED;
  STATIC EFI_GUID          VarGuid = { 0x3f7b2c1e, 0x9a4d, 0x4e6b, { 0x8c, 0x55, 0xe1, 0x15, 0x0a, 0x7f, 0x0c, 0x01 } };

  gBS->CloseEvent(Event);          /* ReadyToBoot может прийти несколько раз */

  Res[1] = 0;
  Res[4] = 0;
  Res[5] = 0;
  Res[6] = 0xFFFFFFFFu;
  Res[7] = 0;
  Res[8] = WLAON_NOT_RUN;
  if (gST->ConOut != NULL) gST->ConOut->OutputString(gST->ConOut, L"elish PCIe0: start\r\n");
  {
    EFI_STATUS M1 = MapMmio(GCC, 0x1F0000), M2 = MapMmio(PARF, 0x10000), M3 = MapMmio(DBI, 0x200000);
    if (EFI_ERROR(M1) || EFI_ERROR(M2) || EFI_ERROR(M3)) {
      CHAR16 E[120];
      UnicodeSPrint(E, sizeof(E), L"elish PCIe0: map gcc %r parf %r dbi %r - skip\r\n", M1, M2, M3);
      if (gST->ConOut != NULL) gST->ConOut->OutputString(gST->ConOut, E);
      return;
    }
  }
  Res[0] = BringUp(&Res[1]);
  Res[4] = mWlaon.Bar;
  Res[5] = mWlaon.Size;
  Res[6] = mWlaon.Before;
  Res[7] = mWlaon.After;
  Res[8] = mWlaon.Status;
  {
    UINT32 Smr = (Res[0] == 0) ? SmmuBypassPcie() : 0xFF;
    CHAR16 Sm[80];
    UnicodeSPrint(Sm, sizeof(Sm), L"elish PCIe0: smmu smr %u\r\n", Smr);
    if (gST->ConOut != NULL) gST->ConOut->OutputString(gST->ConOut, Sm);
  }
  Res[2] = R(DBI + 0x80);              /* LNKSTA (если клоки живы — после шага 2 безопасно) */
  if (Res[0] == 1 || Res[0] == 2) Res[2] = 0;

  if (ELISH_INSTALL_MCFG && Res[0] == 0 && !EFI_ERROR(gBS->LocateProtocol(&gEfiAcpiTableProtocolGuid, NULL, (VOID **)&Acpi))) {
    ZeroMem(&T, sizeof(T));
    T.Hdr.Header.Signature = EFI_ACPI_2_0_MEMORY_MAPPED_CONFIGURATION_BASE_ADDRESS_TABLE_SIGNATURE;
    T.Hdr.Header.Length = sizeof(T);
    T.Hdr.Header.Revision = 1;
    CopyMem(T.Hdr.Header.OemId, "QCOM  ", 6);
    T.Hdr.Header.OemTableId = SIGNATURE_64('Q', 'C', 'O', 'M', 'E', 'D', 'K', '2');
    T.Hdr.Header.OemRevision = 0x8250;
    T.Hdr.Header.CreatorId = SIGNATURE_32('Q', 'C', 'O', 'M');
    T.Hdr.Header.CreatorRevision = 1;
    T.Seg0.BaseAddress = DBI;
    T.Seg0.PciSegmentGroupNumber = 0;
    T.Seg0.StartBusNumber = 0;
    T.Seg0.EndBusNumber = 1;
    St = Acpi->InstallAcpiTable(Acpi, &T, sizeof(T), &Key);
  }
  Res[3] = (UINT32)St;
  {
    CHAR16 Msg[224];
    UnicodeSPrint(Msg, sizeof(Msg),
                  L"elish PCIe0: step %u id %08x lnksta %08x mcfg %r bar0 %08x sz %x wlaon %08x->%08x st %u\r\n",
                  Res[0], Res[1], Res[2], St, Res[4], Res[5], Res[6], Res[7], Res[8]);
    if (gST->ConOut != NULL) gST->ConOut->OutputString(gST->ConOut, Msg);
  }
  gRT->SetVariable(L"ElishPcie", &VarGuid, EFI_VARIABLE_BOOTSERVICE_ACCESS | EFI_VARIABLE_RUNTIME_ACCESS,
                   sizeof(Res), Res);
}

/* Подъём откладываем до ReadyToBoot: к этому моменту ClockDxe/RpmhDxe/ICB и экран уже готовы.
 * Ранний запуск (v5/v5b) вешал SoC на первом обращении к PCIe. */
EFI_STATUS
EFIAPI
PcieInitEntry(IN EFI_HANDLE ImageHandle, IN EFI_SYSTEM_TABLE *SystemTable)
{
  return gBS->CreateEventEx(EVT_NOTIFY_SIGNAL, TPL_CALLBACK, OnReadyToBoot, NULL,
                            &gEfiEventReadyToBootGuid, &mReadyEv);
}
