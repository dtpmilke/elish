/*
 * minwave.cpp — подустройство "Wave": IMiniportWaveRT + IMiniportWaveRTStream (pull-режим,
 * позиция через GetPosition, без IMiniportWaveRTStreamNotification).
 *
 * Буфер WaveRT выделяется через IPortWaveRTStream (непрерывный < 4 ГБ, при неудаче — обычный),
 * отображается кэшируемо: его читает только CPU (платформа копирует «проигранное» в своё кольцо
 * ADSP, см. plat.c и DESIGN.md §4). Позиция — PlatStreamPosition() по модулю размера буфера.
 */
#include "common.h"

/* ---------- описание фильтра ---------- */
static KSDATARANGE_AUDIO WaveSinkRange = {
    { {
        sizeof(KSDATARANGE_AUDIO), 0, 0, 0,
        ELW_GUID(KSDATAFORMAT_TYPE_AUDIO),
        ELW_GUID(KSDATAFORMAT_SUBTYPE_PCM),
        ELW_GUID(KSDATAFORMAT_SPECIFIER_WAVEFORMATEX)
    } },
    ELW_CHANNELS,      /* MaximumChannels */
    ELW_BITS, ELW_BITS,
    ELW_RATE, ELW_RATE
};
static PKSDATARANGE WaveSinkRanges[] = { (PKSDATARANGE)&WaveSinkRange };

static KSDATARANGE WaveBridgeRange = {
    {
        sizeof(KSDATARANGE), 0, 0, 0,
        ELW_GUID(KSDATAFORMAT_TYPE_AUDIO),
        ELW_GUID(KSDATAFORMAT_SUBTYPE_ANALOG),
        ELW_GUID(KSDATAFORMAT_SPECIFIER_NONE)
    }
};
static PKSDATARANGE WaveBridgeRanges[] = { &WaveBridgeRange };

static NTSTATUS PropWaveFilter(PPCPROPERTY_REQUEST Req);

static PCPROPERTY_ITEM WaveFilterProps[] = {
    { &KSPROPSETID_Pin, KSPROPERTY_PIN_PROPOSEDATAFORMAT,
      KSPROPERTY_TYPE_GET | KSPROPERTY_TYPE_SET | KSPROPERTY_TYPE_BASICSUPPORT, PropWaveFilter },
};
DEFINE_PCAUTOMATION_TABLE_PROP(WaveFilterAuto, WaveFilterProps);

static PCPIN_DESCRIPTOR WavePins[] = {
    /* 0: рендер-синк (сюда пишет audiodg) */
    {
        1, 1, 0, NULL,
        {
            0, NULL, 0, NULL,
            RTL_NUMBER_OF(WaveSinkRanges), WaveSinkRanges,
            KSPIN_DATAFLOW_IN, KSPIN_COMMUNICATION_SINK,
            &KSCATEGORY_AUDIO, NULL, { 0 }
        }
    },
    /* 1: мост наружу (к Topology) */
    {
        0, 0, 0, NULL,
        {
            0, NULL, 0, NULL,
            RTL_NUMBER_OF(WaveBridgeRanges), WaveBridgeRanges,
            KSPIN_DATAFLOW_OUT, KSPIN_COMMUNICATION_NONE,
            &KSCATEGORY_AUDIO, NULL, { 0 }
        }
    },
};

static PCCONNECTION_DESCRIPTOR WaveConnections[] = {
    { PCFILTER_NODE, WAVE_PIN_SINK, PCFILTER_NODE, WAVE_PIN_BRIDGE },
};

static GUID WaveCategories[] = {
    ELW_GUID(KSCATEGORY_AUDIO),
    ELW_GUID(KSCATEGORY_RENDER),
    ELW_GUID(KSCATEGORY_REALTIME),
};

static PCFILTER_DESCRIPTOR WaveFilter = {
    0,
    &WaveFilterAuto,
    sizeof(PCPIN_DESCRIPTOR), RTL_NUMBER_OF(WavePins), WavePins,
    sizeof(PCNODE_DESCRIPTOR), 0, NULL,
    RTL_NUMBER_OF(WaveConnections), WaveConnections,
    RTL_NUMBER_OF(WaveCategories), WaveCategories
};

/* единственный формат: PCM 48 кГц, 16 бит, 2 канала (WAVEFORMATEX или EXTENSIBLE) */
static BOOLEAN FormatOk(PKSDATAFORMAT f, ULONG avail)
{
    PWAVEFORMATEX w;
    if (avail < sizeof(KSDATAFORMAT_WAVEFORMATEX) || f->FormatSize < sizeof(KSDATAFORMAT_WAVEFORMATEX) ||
        f->FormatSize > avail)
        return FALSE;
    if (!IsEqualGUIDAligned(f->MajorFormat, KSDATAFORMAT_TYPE_AUDIO) ||
        !IsEqualGUIDAligned(f->Specifier, KSDATAFORMAT_SPECIFIER_WAVEFORMATEX) ||
        !IsEqualGUIDAligned(f->SubFormat, KSDATAFORMAT_SUBTYPE_PCM))
        return FALSE;
    w = &((PKSDATAFORMAT_WAVEFORMATEX)f)->WaveFormatEx;
    if (w->nChannels != ELW_CHANNELS || w->nSamplesPerSec != ELW_RATE || w->wBitsPerSample != ELW_BITS ||
        w->nBlockAlign != ELW_FRAME_BYTES || w->nAvgBytesPerSec != ELW_BYTE_RATE)
        return FALSE;
    if (w->wFormatTag == WAVE_FORMAT_PCM)
        return TRUE;
    if (w->wFormatTag == WAVE_FORMAT_EXTENSIBLE) {
        PWAVEFORMATEXTENSIBLE x = (PWAVEFORMATEXTENSIBLE)w;
        if (f->FormatSize < sizeof(KSDATAFORMAT) + sizeof(WAVEFORMATEXTENSIBLE)) return FALSE;
        return IsEqualGUIDAligned(x->SubFormat, KSDATAFORMAT_SUBTYPE_PCM) &&
               x->Samples.wValidBitsPerSample == ELW_BITS;
    }
    return FALSE;
}

/* формат по умолчанию: KSDATAFORMAT + WAVEFORMATEXTENSIBLE, PCM 48 кГц 16 бит стерео */
#define ELW_DEFAULT_FORMAT_SIZE (sizeof(KSDATAFORMAT) + sizeof(WAVEFORMATEXTENSIBLE))
static VOID FillDefaultFormat(PKSDATAFORMAT f)
{
    PWAVEFORMATEXTENSIBLE x = (PWAVEFORMATEXTENSIBLE)(f + 1);
    RtlZeroMemory(f, ELW_DEFAULT_FORMAT_SIZE);
    f->FormatSize = ELW_DEFAULT_FORMAT_SIZE;
    f->SampleSize = ELW_FRAME_BYTES;
    f->MajorFormat = KSDATAFORMAT_TYPE_AUDIO;
    f->SubFormat = KSDATAFORMAT_SUBTYPE_PCM;
    f->Specifier = KSDATAFORMAT_SPECIFIER_WAVEFORMATEX;
    x->Format.wFormatTag = WAVE_FORMAT_EXTENSIBLE;
    x->Format.nChannels = ELW_CHANNELS;
    x->Format.nSamplesPerSec = ELW_RATE;
    x->Format.nAvgBytesPerSec = ELW_BYTE_RATE;
    x->Format.nBlockAlign = ELW_FRAME_BYTES;
    x->Format.wBitsPerSample = ELW_BITS;
    x->Format.cbSize = sizeof(WAVEFORMATEXTENSIBLE) - sizeof(WAVEFORMATEX);
    x->Samples.wValidBitsPerSample = ELW_BITS;
    x->dwChannelMask = KSAUDIO_SPEAKER_STEREO;
    x->SubFormat = KSDATAFORMAT_SUBTYPE_PCM;
}

/* KSPROPERTY_PIN_PROPOSEDATAFORMAT: SET — проверить формат, GET — отдать формат по умолчанию */
static NTSTATUS PropWaveFilter(PPCPROPERTY_REQUEST Req)
{
    ULONG pin;
    if (Req->PropertyItem->Id != KSPROPERTY_PIN_PROPOSEDATAFORMAT) return STATUS_INVALID_DEVICE_REQUEST;
    if (Req->InstanceSize < sizeof(ULONG)) return STATUS_INVALID_PARAMETER;
    pin = *(PULONG)Req->Instance;                  /* KSP_PIN без KSPROPERTY: первым идёт PinId */
    if (pin != WAVE_PIN_SINK) return STATUS_NOT_SUPPORTED;
    if (Req->Verb & KSPROPERTY_TYPE_BASICSUPPORT)
        return ElwBasicSupport(Req, KSPROPERTY_TYPE_GET | KSPROPERTY_TYPE_SET | KSPROPERTY_TYPE_BASICSUPPORT,
                               ELW_VT_ILLEGAL);
    if (Req->Verb & KSPROPERTY_TYPE_SET) {
        PKSDATAFORMAT f = (PKSDATAFORMAT)Req->Value;
        if (Req->ValueSize < sizeof(KSDATAFORMAT)) return STATUS_INVALID_PARAMETER;
        /*
         * «Голый» KSDATAFORMAT (0x40 байт, только GUID): так MMDevAPI (CAudioFormatSupport::IsFormatSupported,
         * через CFormatExaminer) проверяет host-пин при построении конечной точки. Ответ NO_MATCH для неё
         * окончательный -> FindAndCacheHostConnectors не находит пин -> endpoint NOTPRESENT (0x80070490).
         * Семейство auds/PCM/WAVEFORMATEX поддерживаем; конкретные параметры проверяются полным форматом.
         */
        if (Req->ValueSize < sizeof(KSDATAFORMAT_WAVEFORMATEX))
            return (IsEqualGUIDAligned(f->MajorFormat, KSDATAFORMAT_TYPE_AUDIO) &&
                    IsEqualGUIDAligned(f->SubFormat, KSDATAFORMAT_SUBTYPE_PCM) &&
                    IsEqualGUIDAligned(f->Specifier, KSDATAFORMAT_SPECIFIER_WAVEFORMATEX)) ? STATUS_SUCCESS : STATUS_NO_MATCH;
        return FormatOk(f, Req->ValueSize) ? STATUS_SUCCESS : STATUS_NO_MATCH;
    }
    if (Req->Verb & KSPROPERTY_TYPE_GET) {
        const ULONG need = ELW_DEFAULT_FORMAT_SIZE;
        if (Req->ValueSize == 0) { Req->ValueSize = need; return STATUS_BUFFER_OVERFLOW; }
        if (Req->ValueSize < need) return STATUS_BUFFER_TOO_SMALL;
        FillDefaultFormat((PKSDATAFORMAT)Req->Value);
        Req->ValueSize = need;
        return STATUS_SUCCESS;
    }
    return STATUS_INVALID_DEVICE_REQUEST;
}

/* ---------- минипорт ---------- */
class CMiniportWaveRT final : public IMiniportWaveRT
{
public:
    explicit CMiniportWaveRT(PELISH_PLAT p) : m_Ref(1), m_Plat(p), m_Port(NULL), m_StreamOpen(0) {}
    ~CMiniportWaveRT() { if (m_Port) m_Port->Release(); }

    STDMETHODIMP_(NTSTATUS) QueryInterface(REFIID iid, PVOID *out);
    ELW_IMPL_REFCOUNT
    IMP_IMiniportWaveRT;

    LONG        m_Ref;
    PELISH_PLAT m_Plat;
    PPORTWAVERT m_Port;
    volatile LONG m_StreamOpen;
};

class CMiniportWaveRTStream final : public IMiniportWaveRTStream
{
public:
    CMiniportWaveRTStream(CMiniportWaveRT *m, PPORTWAVERTSTREAM ps)
        : m_Ref(1), m_Miniport(m), m_PortStream(ps), m_Plat(m->m_Plat), m_Mdl(NULL), m_Va(NULL), m_Size(0),
          m_State(KSSTATE_STOP)
    {
        m_Miniport->AddRef();
        m_PortStream->AddRef();
    }
    ~CMiniportWaveRTStream()
    {
        if (m_Mdl) FreeBuffer();
        PlatStreamSetState(m_Plat, ELW_ST_STOP);
        InterlockedExchange(&m_Miniport->m_StreamOpen, 0);
        m_PortStream->Release();
        m_Miniport->Release();
    }

    STDMETHODIMP_(NTSTATUS) QueryInterface(REFIID iid, PVOID *out);
    ELW_IMPL_REFCOUNT
    IMP_IMiniportWaveRTStream;

private:
    VOID FreeBuffer()
    {
        PlatStreamDetach(m_Plat);          /* дальше платформа буфер не читает */
        if (m_Va) m_PortStream->UnmapAllocatedPages(m_Va, m_Mdl);
        m_PortStream->FreePagesFromMdl(m_Mdl);
        m_Mdl = NULL; m_Va = NULL; m_Size = 0;
    }

    LONG              m_Ref;
    CMiniportWaveRT  *m_Miniport;
    PPORTWAVERTSTREAM m_PortStream;
    PELISH_PLAT       m_Plat;
    PMDL              m_Mdl;
    PVOID             m_Va;
    ULONG             m_Size;
    KSSTATE           m_State;
};

NTSTATUS CreateMiniportWaveRT(PUNKNOWN *Unknown, PELISH_PLAT Plat)
{
    CMiniportWaveRT *m = new (POOL_FLAG_NON_PAGED, ELW_TAG) CMiniportWaveRT(Plat);
    *Unknown = NULL;
    if (!m) return STATUS_INSUFFICIENT_RESOURCES;
    *Unknown = (PUNKNOWN)(IMiniportWaveRT *)m;
    return STATUS_SUCCESS;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRT::QueryInterface(REFIID iid, PVOID *out)
{
    if (IsEqualGUIDAligned(iid, IID_IUnknown) || IsEqualGUIDAligned(iid, IID_IMiniport) ||
        IsEqualGUIDAligned(iid, IID_IMiniportWaveRT)) {
        *out = (PVOID)(IMiniportWaveRT *)this;
        AddRef();
        return STATUS_SUCCESS;
    }
    *out = NULL;
    return STATUS_INVALID_PARAMETER;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRT::GetDescription(PPCFILTER_DESCRIPTOR *Description)
{
    *Description = &WaveFilter;
    return STATUS_SUCCESS;
}

static const GUID ElwWildcard = { 0 };      /* KSDATAFORMAT_*_WILDCARD = GUID_NULL */

/*
 * Пересечение диапазонов. Стандартный обработчик PortCls отвечает NO_MATCH на «голый» KSDATARANGE
 * (0x40 байт, без аудиополей), а именно им AudioEndpointBuilder ищет host-пин
 * (CAvEndpointBuilder::FindAndCacheHostConnectors: auds / PCM / WAVEFORMATEX). Без совпадения
 * конечная точка помечается NOTPRESENT («Endpoint not yet ready for RTM», 0x80070490).
 * Как в SysVad: на голый диапазон или диапазон-шаблон отдаём формат по умолчанию;
 * полный KSDATARANGE_AUDIO оставляем стандартному обработчику.
 */
STDMETHODIMP_(NTSTATUS) CMiniportWaveRT::DataRangeIntersection(ULONG PinId, PKSDATARANGE DataRange,
    PKSDATARANGE MatchingDataRange, ULONG OutputBufferLength, PVOID ResultantFormat, PULONG ResultantFormatLength)
{
    UNREFERENCED_PARAMETER(MatchingDataRange);
    if (PinId != WAVE_PIN_SINK || DataRange->FormatSize >= sizeof(KSDATARANGE_AUDIO))
        return STATUS_NOT_IMPLEMENTED;
    if (!IsEqualGUIDAligned(DataRange->MajorFormat, KSDATAFORMAT_TYPE_AUDIO) &&
        !IsEqualGUIDAligned(DataRange->MajorFormat, ElwWildcard))
        return STATUS_NO_MATCH;
    if (!IsEqualGUIDAligned(DataRange->SubFormat, KSDATAFORMAT_SUBTYPE_PCM) &&
        !IsEqualGUIDAligned(DataRange->SubFormat, ElwWildcard))
        return STATUS_NO_MATCH;
    if (!IsEqualGUIDAligned(DataRange->Specifier, KSDATAFORMAT_SPECIFIER_WAVEFORMATEX) &&
        !IsEqualGUIDAligned(DataRange->Specifier, ElwWildcard))
        return STATUS_NO_MATCH;
    *ResultantFormatLength = ELW_DEFAULT_FORMAT_SIZE;
    if (OutputBufferLength == 0) return STATUS_BUFFER_OVERFLOW;
    if (OutputBufferLength < ELW_DEFAULT_FORMAT_SIZE) return STATUS_BUFFER_TOO_SMALL;
    FillDefaultFormat((PKSDATAFORMAT)ResultantFormat);
    return STATUS_SUCCESS;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRT::Init(PUNKNOWN UnknownAdapter, PRESOURCELIST ResourceList, PPORTWAVERT Port)
{
    UNREFERENCED_PARAMETER(UnknownAdapter); UNREFERENCED_PARAMETER(ResourceList);
    m_Port = Port;
    m_Port->AddRef();
    return STATUS_SUCCESS;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRT::NewStream(PMINIPORTWAVERTSTREAM *Stream, PPORTWAVERTSTREAM PortStream,
    ULONG Pin, BOOLEAN Capture, PKSDATAFORMAT DataFormat)
{
    CMiniportWaveRTStream *s;
    *Stream = NULL;
    if (Capture || Pin != WAVE_PIN_SINK) return STATUS_INVALID_PARAMETER;
    if (!FormatOk(DataFormat, DataFormat->FormatSize)) return STATUS_NO_MATCH;
    if (InterlockedCompareExchange(&m_StreamOpen, 1, 0) != 0) return STATUS_INSUFFICIENT_RESOURCES;
    s = new (POOL_FLAG_NON_PAGED, ELW_TAG) CMiniportWaveRTStream(this, PortStream);
    if (!s) { InterlockedExchange(&m_StreamOpen, 0); return STATUS_INSUFFICIENT_RESOURCES; }
    *Stream = (PMINIPORTWAVERTSTREAM)s;
    return STATUS_SUCCESS;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRT::GetDeviceDescription(PDEVICE_DESCRIPTION Desc)
{
    RtlZeroMemory(Desc, sizeof(*Desc));
    Desc->Version = DEVICE_DESCRIPTION_VERSION;
    Desc->Master = TRUE;
    Desc->ScatterGather = TRUE;
    Desc->Dma32BitAddresses = TRUE;
    Desc->InterfaceType = PCIBus;      /* как SysVad; адаптер DMA порту фактически не нужен */
    Desc->MaximumLength = 0xFFFFFFFF;
    return STATUS_SUCCESS;
}

/* ---------- поток ---------- */
STDMETHODIMP_(NTSTATUS) CMiniportWaveRTStream::QueryInterface(REFIID iid, PVOID *out)
{
    if (IsEqualGUIDAligned(iid, IID_IUnknown) || IsEqualGUIDAligned(iid, IID_IMiniportWaveRTStream)) {
        *out = (PVOID)(IMiniportWaveRTStream *)this;
        AddRef();
        return STATUS_SUCCESS;
    }
    *out = NULL;
    return STATUS_INVALID_PARAMETER;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRTStream::SetFormat(PKSDATAFORMAT DataFormat)
{
    return FormatOk(DataFormat, DataFormat->FormatSize) ? STATUS_SUCCESS : STATUS_INVALID_PARAMETER;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRTStream::SetState(KSSTATE State)
{
    ULONG s;
    switch (State) {
    case KSSTATE_RUN:  s = ELW_ST_RUN;   break;
    case KSSTATE_STOP: s = ELW_ST_STOP;  break;
    default:           s = ELW_ST_PAUSE; break;   /* ACQUIRE/PAUSE: позиция заморожена */
    }
    PlatStreamSetState(m_Plat, s);
    m_State = State;
    return STATUS_SUCCESS;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRTStream::GetPosition(PKSAUDIO_POSITION Position)
{
    ULONGLONG p = PlatStreamPosition(m_Plat);
    ULONG off = m_Size ? (ULONG)(p % m_Size) : 0;
    Position->PlayOffset = off;
    Position->WriteOffset = off;
    return STATUS_SUCCESS;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRTStream::AllocateAudioBuffer(ULONG RequestedSize, PMDL *AudioBufferMdl,
    ULONG *ActualSize, ULONG *OffsetFromFirstPage, MEMORY_CACHING_TYPE *CacheType)
{
    PHYSICAL_ADDRESS lo, hi, any;
    ULONG minSize = 4 * PlatStreamPeriodBytes(m_Plat), size;
    if (m_Mdl) return STATUS_DEVICE_BUSY;

    /* размер: кадр-кратный, не меньше 4 периодов (копия «за позицией» отстаёт до одного тика), ≤ 1 с */
    size = RequestedSize & ~(ELW_FRAME_BYTES - 1);
    if (size < minSize) size = minSize;
    if (size > ELW_BYTE_RATE) size = ELW_BYTE_RATE;

    lo.QuadPart = 0; hi.QuadPart = 0xFFFFFFFFLL; any.QuadPart = -1LL;
    m_Mdl = m_PortStream->AllocateContiguousPagesForMdl(lo, hi, size);
    if (!m_Mdl) m_Mdl = m_PortStream->AllocatePagesForMdl(any, size);
    if (!m_Mdl) return STATUS_INSUFFICIENT_RESOURCES;
    if (MmGetMdlByteCount(m_Mdl) < size) { m_PortStream->FreePagesFromMdl(m_Mdl); m_Mdl = NULL; return STATUS_INSUFFICIENT_RESOURCES; }
    m_Va = m_PortStream->MapAllocatedPages(m_Mdl, MmCached);
    if (!m_Va) { m_PortStream->FreePagesFromMdl(m_Mdl); m_Mdl = NULL; return STATUS_INSUFFICIENT_RESOURCES; }
    RtlZeroMemory(m_Va, size);
    m_Size = size;
    PlatStreamAttach(m_Plat, m_Va, size);

    *AudioBufferMdl = m_Mdl;
    *ActualSize = size;
    *OffsetFromFirstPage = 0;
    *CacheType = MmCached;
    return STATUS_SUCCESS;
}

STDMETHODIMP_(VOID) CMiniportWaveRTStream::FreeAudioBuffer(PMDL AudioBufferMdl, ULONG BufferSize)
{
    UNREFERENCED_PARAMETER(BufferSize);
    if (m_Mdl && (AudioBufferMdl == NULL || AudioBufferMdl == m_Mdl)) FreeBuffer();
}

STDMETHODIMP_(VOID) CMiniportWaveRTStream::GetHWLatency(KSRTAUDIO_HWLATENCY *hwLatency)
{
    hwLatency->FifoSize = PlatStreamFifoBytes(m_Plat);   /* очередь ADSP */
    hwLatency->ChipsetDelay = 0;
    hwLatency->CodecDelay = 0;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRTStream::GetPositionRegister(KSRTAUDIO_HWREGISTER *Register)
{
    UNREFERENCED_PARAMETER(Register);
    return STATUS_NOT_SUPPORTED;
}

STDMETHODIMP_(NTSTATUS) CMiniportWaveRTStream::GetClockRegister(KSRTAUDIO_HWREGISTER *Register)
{
    UNREFERENCED_PARAMETER(Register);
    return STATUS_NOT_SUPPORTED;
}
