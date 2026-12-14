/** @file
  EpssPerfDxe — фиксированные частоты CPU на SM8250 (elish) через EPSS.

  Windows на elish не управляет частотами (CPU-часть qcpep8250 рассчитана на OSM SM8150),
  поэтому перед ExitBootServices выставляем ступень (индекс LUT) каждого домена EPSS.
  Раскладка как в Linux qcom-cpufreq-hw (epss_soc_data): enable +0x0, текущее +0x20,
  таблица частот +0x100 (шаг 4, L_VAL[7:0] * 19.2 МГц), perf state +0x320.
**/
#include <Uefi.h>
#include <Library/UefiBootServicesTableLib.h>
#include <Library/IoLib.h>
#include <Library/DebugLib.h>
#include <Guid/EventGroup.h>

#define EPSS_ENABLE      0x000
#define EPSS_FREQ_LUT    0x100
#define EPSS_PERF_STATE  0x320
#define EPSS_LUT_MAX     40

typedef struct {
  UINTN  Base;
  UINT32 Index;   // желаемая ступень; ограничивается числом ступеней в LUT
} EPSS_DOMAIN;

// Умеренные частоты: малые 1805 МГц, большие 2054 МГц, prime 2169 МГц.
STATIC CONST EPSS_DOMAIN mDomains[] = {
  { 0x18591000, 16 },   // ядра 0-3 (A55)
  { 0x18592000, 13 },   // ядра 4-6 (A77)
  { 0x18593000, 12 },   // ядро 7 (A77 prime)
};

STATIC
UINT32
EpssLevels (
  IN UINTN Base
  )
{
  UINT32 Prev = 0;
  UINT32 i;

  for (i = 0; i < EPSS_LUT_MAX; i++) {
    UINT32 LVal = MmioRead32 (Base + EPSS_FREQ_LUT + 4 * i) & 0xFF;
    if (i > 0 && LVal == Prev) {
      break;
    }
    Prev = LVal;
  }
  return i;
}

STATIC
VOID
EFIAPI
EpssApply (
  IN EFI_EVENT Event,
  IN VOID      *Context
  )
{
  UINTN d;

  for (d = 0; d < ARRAY_SIZE (mDomains); d++) {
    UINTN  Base = mDomains[d].Base;
    UINT32 Levels, Index;

    if ((MmioRead32 (Base + EPSS_ENABLE) & 1) == 0) {
      continue;                       // домен не включён прошивкой — не трогаем
    }
    Levels = EpssLevels (Base);
    if (Levels == 0) {
      continue;
    }
    Index = mDomains[d].Index;
    if (Index >= Levels) {
      Index = Levels - 1;
    }
    MmioWrite32 (Base + EPSS_PERF_STATE, Index);
  }
}

EFI_STATUS
EFIAPI
EpssPerfEntry (
  IN EFI_HANDLE        ImageHandle,
  IN EFI_SYSTEM_TABLE  *SystemTable
  )
{
  EFI_EVENT Event;

  return gBS->CreateEventEx (EVT_NOTIFY_SIGNAL, TPL_CALLBACK, EpssApply, NULL,
                             &gEfiEventExitBootServicesGuid, &Event);
}
