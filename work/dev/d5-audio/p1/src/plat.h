/*
 * plat.h — граница между PortCls-частью (C++: adapter/minwave/mintopo) и платформой (C: plat.c).
 * Платформа = GLINK → APR → AFE (TERT TDM RX 0x9020) → 8× CS35L41 → правило SMMU → ASM/ADM-сессия.
 * Вся APR-переписка идёт из одного системного потока (Worker, PASSIVE). C++-часть только
 * выставляет состояние и читает позицию; I2C-громкость делает отдельный поток (VolWorker).
 */
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

typedef struct _ELISH_PLAT ELISH_PLAT, *PELISH_PLAT;

/* Формат потока (единственный): 48 кГц, 16 бит, 2 канала */
#define ELW_RATE          48000u
#define ELW_CHANNELS      2u
#define ELW_BITS          16u
#define ELW_FRAME_BYTES   (ELW_CHANNELS * ELW_BITS / 8)        /* 4 */
#define ELW_BYTE_RATE     (ELW_RATE * ELW_FRAME_BYTES)         /* 192000 */

/* Громкость (единицы узла KSPROPERTY_AUDIO_VOLUMELEVEL — 1/65536 дБ) */
#define ELW_VOL_MIN_DB    (-64)
#define ELW_VOL_MAX_DB    (-6)       /* потолок: твитеры без DSP-кроссовера */
#define ELW_VOL_DEF_DB    (-20)
#define ELW_VOL_STEP      (65536 / 2) /* 0.5 дБ */

/* Состояние потока, как его видит платформа */
#define ELW_ST_STOP   0
#define ELW_ST_PAUSE  1
#define ELW_ST_RUN    2

/* ---- жизненный цикл (PASSIVE) ---- */
NTSTATUS PlatCreate(_Out_ PELISH_PLAT *Out);
/* WDFDEVICE (miniport-режим) нужен для IoTarget'ов GLINK/I2C; PDO — для Device Parameters */
VOID     PlatSetDevice(_In_ PELISH_PLAT p, _In_ PVOID WdfDevice, _In_ PDEVICE_OBJECT Pdo);
/* Connection ID I2C-ресурсов в порядке ACPI (BRH BLH BRL BLL TRH TLH TLL TRL) */
VOID     PlatSetConnections(_In_ PELISH_PLAT p, _In_ ULONG Count, _In_reads_(Count) const LARGE_INTEGER *Ids);
NTSTATUS PlatStart(_In_ PELISH_PLAT p);   /* запускает потоки, если ещё не запущены */
VOID     PlatStop(_In_ PELISH_PLAT p);    /* останавливает потоки, гасит ADSP/усилители */
VOID     PlatDestroy(_In_ PELISH_PLAT p);

/* ---- поток WaveRT ---- */
/* Буфер WaveRT (системный VA, кэшируемый). Detach гарантирует, что дальше его никто не читает. */
VOID      PlatStreamAttach(_In_ PELISH_PLAT p, _In_ PVOID Va, _In_ ULONG Size);
VOID      PlatStreamDetach(_In_ PELISH_PLAT p);
VOID      PlatStreamSetState(_In_ PELISH_PLAT p, _In_ ULONG State);     /* ELW_ST_*, PASSIVE */
/* Линейная позиция в байтах (<= DISPATCH). Попутно забирает из буфера WaveRT всё, что «проиграно». */
ULONGLONG PlatStreamPosition(_In_ PELISH_PLAT p);
ULONG     PlatStreamFifoBytes(_In_ PELISH_PLAT p);                       /* для GetHWLatency */
ULONG     PlatStreamPeriodBytes(_In_ PELISH_PLAT p);

/* ---- громкость/mute (PASSIVE; применяется асинхронно потоком VolWorker) ---- */
/* Channel: 0 = левый (T*-усилители), 1 = правый (B*-усилители). Value — 1/65536 дБ. */
LONG     PlatGetVolume(_In_ PELISH_PLAT p, _In_ ULONG Channel);
/* потолок узла громкости, дБ: −6 без DSP, −DspVolCeilAttDb с DSP (читается в PlatStart) */
LONG     PlatGetVolumeMaxDb(_In_ PELISH_PLAT p);
VOID     PlatSetVolume(_In_ PELISH_PLAT p, _In_ ULONG Channel, _In_ LONG Value);
BOOLEAN  PlatGetMute(_In_ PELISH_PLAT p, _In_ ULONG Channel);
VOID     PlatSetMute(_In_ PELISH_PLAT p, _In_ ULONG Channel, _In_ BOOLEAN Mute);

#ifdef __cplusplus
}
#endif
