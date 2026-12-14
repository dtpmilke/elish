/*
 * mintopo.cpp — подустройство "Topology": мост от Wave → громкость → mute → выход «Динамики».
 *
 * Громкость (KSPROPERTY_AUDIO_VOLUMELEVEL, по каналам) и mute уходят в AMP_DIG_VOL_CTRL усилителей:
 * канал 0 (левый) → T*, канал 1 (правый) → B* (по stage1_rx1 из исправленной таблицы elish_amps).
 * Диапазон −64…−6 дБ, шаг 0.5 дБ: потолок −6 дБ — твитеры работают без DSP-кроссовера.
 * С DspEnable = 1 потолок = −DspVolCeilAttDb (PlatGetVolumeMaxDb), усилители этапа 1 всё равно
 * ограничены −6 дБ в платформе (VolRegAmp).
 * Имя выходного пина — GUID {6928C741-…}; INF даёт ему строку «Динамики elish» (MediaCategories).
 */
#include "common.h"

/* KSPIN_DESCRIPTOR.Name выходного пина (MediaCategories в INF) */
static const GUID ElwSpeakerPinName =
    { 0x6928c741, 0x44ed, 0x4d1d, { 0xb2, 0x2c, 0x98, 0x8e, 0x25, 0x99, 0x16, 0x32 } };

static PELISH_PLAT PlatOf(PPCPROPERTY_REQUEST Req);

/* ---------- громкость ---------- */
static NTSTATUS VolBasicSupport(PPCPROPERTY_REQUEST Req)
{
    const LONG maxDb = PlatGetVolumeMaxDb(PlatOf(Req));   /* −6 дБ без DSP (как раньше), с DSP — из реестра */
    const ULONG full = sizeof(KSPROPERTY_DESCRIPTION) + sizeof(KSPROPERTY_MEMBERSHEADER) +
                       ELW_CHANNELS * sizeof(KSPROPERTY_STEPPING_LONG);
    if (Req->ValueSize >= sizeof(KSPROPERTY_DESCRIPTION)) {
        PKSPROPERTY_DESCRIPTION d = (PKSPROPERTY_DESCRIPTION)Req->Value;
        d->AccessFlags = ELW_PROP_ALL;
        d->DescriptionSize = full;
        d->PropTypeSet.Set = KSPROPTYPESETID_General;
        d->PropTypeSet.Id = ELW_VT_I4;
        d->PropTypeSet.Flags = 0;
        d->MembersListCount = 1;
        d->Reserved = 0;
        if (Req->ValueSize >= full) {
            PKSPROPERTY_MEMBERSHEADER m = (PKSPROPERTY_MEMBERSHEADER)(d + 1);
            PKSPROPERTY_STEPPING_LONG r = (PKSPROPERTY_STEPPING_LONG)(m + 1);
            ULONG i;
            m->MembersFlags = KSPROPERTY_MEMBER_STEPPEDRANGES;
            m->MembersSize = sizeof(KSPROPERTY_STEPPING_LONG);
            m->MembersCount = ELW_CHANNELS;
            m->Flags = KSPROPERTY_MEMBER_FLAG_BASICSUPPORT_MULTICHANNEL;
            for (i = 0; i < ELW_CHANNELS; i++) {
                r[i].Bounds.SignedMinimum = ELW_VOL_MIN_DB * 65536;
                r[i].Bounds.SignedMaximum = maxDb * 65536;
                r[i].SteppingDelta = ELW_VOL_STEP;
                r[i].Reserved = 0;
            }
            Req->ValueSize = full;
        } else {
            Req->ValueSize = sizeof(KSPROPERTY_DESCRIPTION);
        }
        return STATUS_SUCCESS;
    }
    if (Req->ValueSize >= sizeof(ULONG)) {
        *(PULONG)Req->Value = ELW_PROP_ALL;
        Req->ValueSize = sizeof(ULONG);
        return STATUS_SUCCESS;
    }
    if (Req->ValueSize == 0) {
        Req->ValueSize = full;
        return STATUS_BUFFER_OVERFLOW;
    }
    return STATUS_BUFFER_TOO_SMALL;
}

/* Instance = номер канала (KSNODEPROPERTY_AUDIO_CHANNEL без KSNODEPROPERTY); ~0 = все каналы */
static NTSTATUS GetChannel(PPCPROPERTY_REQUEST Req, PULONG Ch)
{
    ULONG ch;
    if (Req->InstanceSize < sizeof(ULONG)) return STATUS_INVALID_PARAMETER;
    ch = *(PULONG)Req->Instance;
    if (ch != 0xFFFFFFFF && ch >= ELW_CHANNELS) return STATUS_INVALID_PARAMETER;
    *Ch = ch;
    return STATUS_SUCCESS;
}

static NTSTATUS PropVolume(PPCPROPERTY_REQUEST Req)
{
    PELISH_PLAT p = PlatOf(Req);
    ULONG ch;
    NTSTATUS st;
    if (Req->Node != TOPO_NODE_VOLUME) return STATUS_INVALID_DEVICE_REQUEST;
    if (Req->Verb & KSPROPERTY_TYPE_BASICSUPPORT) return VolBasicSupport(Req);
    st = GetChannel(Req, &ch);
    if (!NT_SUCCESS(st)) return st;
    if (Req->ValueSize == 0) { Req->ValueSize = sizeof(LONG); return STATUS_BUFFER_OVERFLOW; }
    if (Req->ValueSize < sizeof(LONG)) return STATUS_BUFFER_TOO_SMALL;
    if (Req->Verb & KSPROPERTY_TYPE_GET) {
        *(PLONG)Req->Value = PlatGetVolume(p, ch == 0xFFFFFFFF ? 0 : ch);
        Req->ValueSize = sizeof(LONG);
        return STATUS_SUCCESS;
    }
    if (Req->Verb & KSPROPERTY_TYPE_SET) {
        LONG v = *(PLONG)Req->Value, q;
        /* к ближайшему шагу 0.5 дБ; ограничение диапазона — в PlatSetVolume */
        q = v >= 0 ? (v + ELW_VOL_STEP / 2) / ELW_VOL_STEP : -((-v + ELW_VOL_STEP / 2) / ELW_VOL_STEP);
        v = q * ELW_VOL_STEP;
        if (ch == 0xFFFFFFFF) { PlatSetVolume(p, 0, v); PlatSetVolume(p, 1, v); }
        else PlatSetVolume(p, ch, v);
        return STATUS_SUCCESS;
    }
    return STATUS_INVALID_DEVICE_REQUEST;
}

static NTSTATUS PropMute(PPCPROPERTY_REQUEST Req)
{
    PELISH_PLAT p = PlatOf(Req);
    ULONG ch;
    NTSTATUS st;
    if (Req->Node != TOPO_NODE_MUTE) return STATUS_INVALID_DEVICE_REQUEST;
    if (Req->Verb & KSPROPERTY_TYPE_BASICSUPPORT)
        return ElwBasicSupport(Req, ELW_PROP_ALL, ELW_VT_BOOL);
    st = GetChannel(Req, &ch);
    if (!NT_SUCCESS(st)) return st;
    if (Req->ValueSize == 0) { Req->ValueSize = sizeof(BOOL); return STATUS_BUFFER_OVERFLOW; }
    if (Req->ValueSize < sizeof(BOOL)) return STATUS_BUFFER_TOO_SMALL;
    if (Req->Verb & KSPROPERTY_TYPE_GET) {
        *(PBOOL)Req->Value = PlatGetMute(p, ch == 0xFFFFFFFF ? 0 : ch);
        Req->ValueSize = sizeof(BOOL);
        return STATUS_SUCCESS;
    }
    if (Req->Verb & KSPROPERTY_TYPE_SET) {
        /* mute общий: любой канал (или ~0) глушит оба — чтобы B* не играли, если стек шлёт только канал 0 */
        BOOLEAN m = *(PBOOL)Req->Value ? TRUE : FALSE;
        PlatSetMute(p, 0, m);
        PlatSetMute(p, 1, m);
        return STATUS_SUCCESS;
    }
    return STATUS_INVALID_DEVICE_REQUEST;
}

/* ---------- KSPROPERTY_JACK_DESCRIPTION (встроенные динамики, всегда подключены) ---------- */
static NTSTATUS PropTopoFilter(PPCPROPERTY_REQUEST Req)
{
    const ULONG need = sizeof(KSMULTIPLE_ITEM) + sizeof(KSJACK_DESCRIPTION);
    ULONG pin;
    if (Req->PropertyItem->Id != KSPROPERTY_JACK_DESCRIPTION) return STATUS_INVALID_DEVICE_REQUEST;
    if (Req->InstanceSize < sizeof(ULONG)) return STATUS_INVALID_PARAMETER;
    pin = *(PULONG)Req->Instance;
    if (pin != TOPO_PIN_SPEAKER) return STATUS_NOT_FOUND;
    if (Req->Verb & KSPROPERTY_TYPE_BASICSUPPORT)
        return ElwBasicSupport(Req, KSPROPERTY_TYPE_BASICSUPPORT | KSPROPERTY_TYPE_GET, ELW_VT_ILLEGAL);
    if (Req->ValueSize == 0) { Req->ValueSize = need; return STATUS_BUFFER_OVERFLOW; }
    if (Req->ValueSize < need) return STATUS_BUFFER_TOO_SMALL;
    if (Req->Verb & KSPROPERTY_TYPE_GET) {
        PKSMULTIPLE_ITEM mi = (PKSMULTIPLE_ITEM)Req->Value;
        PKSJACK_DESCRIPTION jd = (PKSJACK_DESCRIPTION)(mi + 1);
        mi->Size = need;
        mi->Count = 1;
        jd->ChannelMapping = KSAUDIO_SPEAKER_STEREO;
        jd->Color = 0;
        jd->ConnectionType = eConnTypeUnknown;
        jd->GeoLocation = eGeoLocFront;
        jd->GenLocation = eGenLocPrimaryBox;
        jd->PortConnection = ePortConnIntegratedDevice;
        jd->IsConnected = TRUE;
        Req->ValueSize = need;
        return STATUS_SUCCESS;
    }
    return STATUS_INVALID_DEVICE_REQUEST;
}

/* ---------- описание фильтра ---------- */
static PCPROPERTY_ITEM VolProps[] = {
    { &KSPROPSETID_Audio, KSPROPERTY_AUDIO_VOLUMELEVEL,
      KSPROPERTY_TYPE_GET | KSPROPERTY_TYPE_SET | KSPROPERTY_TYPE_BASICSUPPORT, PropVolume },
};
DEFINE_PCAUTOMATION_TABLE_PROP(VolAuto, VolProps);

static PCPROPERTY_ITEM MuteProps[] = {
    { &KSPROPSETID_Audio, KSPROPERTY_AUDIO_MUTE,
      KSPROPERTY_TYPE_GET | KSPROPERTY_TYPE_SET | KSPROPERTY_TYPE_BASICSUPPORT, PropMute },
};
DEFINE_PCAUTOMATION_TABLE_PROP(MuteAuto, MuteProps);

static PCPROPERTY_ITEM TopoFilterProps[] = {
    { &KSPROPSETID_Jack, KSPROPERTY_JACK_DESCRIPTION,
      KSPROPERTY_TYPE_GET | KSPROPERTY_TYPE_BASICSUPPORT, PropTopoFilter },
};
DEFINE_PCAUTOMATION_TABLE_PROP(TopoFilterAuto, TopoFilterProps);

static KSDATARANGE TopoBridgeRange = {
    {
        sizeof(KSDATARANGE), 0, 0, 0,
        ELW_GUID(KSDATAFORMAT_TYPE_AUDIO),
        ELW_GUID(KSDATAFORMAT_SUBTYPE_ANALOG),
        ELW_GUID(KSDATAFORMAT_SPECIFIER_NONE)
    }
};
static PKSDATARANGE TopoRanges[] = { &TopoBridgeRange };

static PCPIN_DESCRIPTOR TopoPins[] = {
    /* 0: мост от Wave */
    {
        0, 0, 0, NULL,
        {
            0, NULL, 0, NULL,
            RTL_NUMBER_OF(TopoRanges), TopoRanges,
            KSPIN_DATAFLOW_IN, KSPIN_COMMUNICATION_NONE,
            &KSCATEGORY_AUDIO, NULL, { 0 }
        }
    },
    /* 1: выход — встроенные динамики */
    {
        0, 0, 0, NULL,
        {
            0, NULL, 0, NULL,
            RTL_NUMBER_OF(TopoRanges), TopoRanges,
            KSPIN_DATAFLOW_OUT, KSPIN_COMMUNICATION_NONE,
            &KSNODETYPE_SPEAKER, &ElwSpeakerPinName, { 0 }
        }
    },
};

static PCNODE_DESCRIPTOR TopoNodes[] = {
    { 0, &VolAuto,  &KSNODETYPE_VOLUME, &KSAUDFNAME_MASTER_VOLUME },
    { 0, &MuteAuto, &KSNODETYPE_MUTE,   &KSAUDFNAME_MASTER_MUTE },
};

static PCCONNECTION_DESCRIPTOR TopoConnections[] = {
    { PCFILTER_NODE,    TOPO_PIN_BRIDGE,     TOPO_NODE_VOLUME, KSNODEPIN_STANDARD_IN },
    { TOPO_NODE_VOLUME, KSNODEPIN_STANDARD_OUT, TOPO_NODE_MUTE, KSNODEPIN_STANDARD_IN },
    { TOPO_NODE_MUTE,   KSNODEPIN_STANDARD_OUT, PCFILTER_NODE,  TOPO_PIN_SPEAKER },
};

static GUID TopoCategories[] = {
    ELW_GUID(KSCATEGORY_AUDIO),
    ELW_GUID(KSCATEGORY_TOPOLOGY),
};

static PCFILTER_DESCRIPTOR TopoFilter = {
    0,
    &TopoFilterAuto,
    sizeof(PCPIN_DESCRIPTOR), RTL_NUMBER_OF(TopoPins), TopoPins,
    sizeof(PCNODE_DESCRIPTOR), RTL_NUMBER_OF(TopoNodes), TopoNodes,
    RTL_NUMBER_OF(TopoConnections), TopoConnections,
    RTL_NUMBER_OF(TopoCategories), TopoCategories
};

/* ---------- минипорт ---------- */
class CMiniportTopology final : public IMiniportTopology
{
public:
    explicit CMiniportTopology(PELISH_PLAT p) : m_Ref(1), m_Plat(p), m_Port(NULL) {}
    ~CMiniportTopology() { if (m_Port) m_Port->Release(); }

    STDMETHODIMP_(NTSTATUS) QueryInterface(REFIID iid, PVOID *out);
    ELW_IMPL_REFCOUNT
    IMP_IMiniportTopology;

    LONG          m_Ref;
    PELISH_PLAT   m_Plat;
    PPORTTOPOLOGY m_Port;
};

static PELISH_PLAT PlatOf(PPCPROPERTY_REQUEST Req)
{
    /* MajorTarget — IUnknown минипорта (единственная цепочка наследования) */
    return static_cast<CMiniportTopology *>(reinterpret_cast<IMiniportTopology *>(Req->MajorTarget))->m_Plat;
}

NTSTATUS CreateMiniportTopology(PUNKNOWN *Unknown, PELISH_PLAT Plat)
{
    CMiniportTopology *m = new (POOL_FLAG_NON_PAGED, ELW_TAG) CMiniportTopology(Plat);
    *Unknown = NULL;
    if (!m) return STATUS_INSUFFICIENT_RESOURCES;
    *Unknown = (PUNKNOWN)(IMiniportTopology *)m;
    return STATUS_SUCCESS;
}

STDMETHODIMP_(NTSTATUS) CMiniportTopology::QueryInterface(REFIID iid, PVOID *out)
{
    if (IsEqualGUIDAligned(iid, IID_IUnknown) || IsEqualGUIDAligned(iid, IID_IMiniport) ||
        IsEqualGUIDAligned(iid, IID_IMiniportTopology)) {
        *out = (PVOID)(IMiniportTopology *)this;
        AddRef();
        return STATUS_SUCCESS;
    }
    *out = NULL;
    return STATUS_INVALID_PARAMETER;
}

STDMETHODIMP_(NTSTATUS) CMiniportTopology::GetDescription(PPCFILTER_DESCRIPTOR *Description)
{
    *Description = &TopoFilter;
    return STATUS_SUCCESS;
}

STDMETHODIMP_(NTSTATUS) CMiniportTopology::DataRangeIntersection(ULONG PinId, PKSDATARANGE DataRange,
    PKSDATARANGE MatchingDataRange, ULONG OutputBufferLength, PVOID ResultantFormat, PULONG ResultantFormatLength)
{
    UNREFERENCED_PARAMETER(PinId); UNREFERENCED_PARAMETER(DataRange); UNREFERENCED_PARAMETER(MatchingDataRange);
    UNREFERENCED_PARAMETER(OutputBufferLength); UNREFERENCED_PARAMETER(ResultantFormat);
    UNREFERENCED_PARAMETER(ResultantFormatLength);
    return STATUS_NOT_IMPLEMENTED;
}

STDMETHODIMP_(NTSTATUS) CMiniportTopology::Init(PUNKNOWN UnknownAdapter, PRESOURCELIST ResourceList, PPORTTOPOLOGY Port)
{
    UNREFERENCED_PARAMETER(UnknownAdapter); UNREFERENCED_PARAMETER(ResourceList);
    m_Port = Port;
    m_Port->AddRef();
    return STATUS_SUCCESS;
}
