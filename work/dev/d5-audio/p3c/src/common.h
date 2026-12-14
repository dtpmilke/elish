/*
 * common.h — общее для C++-части elishwav (PortCls): заголовки, operator new/delete на ExAllocatePool2,
 * номера пинов/узлов фильтров, вспомогательные обработчики свойств.
 *
 * Подустройства (имена — те же, что в INF, KSNAME_*):
 *   "Wave"     — IMiniportWaveRT,   пин 0 = рендер-синк (PCM 48 кГц/16/2), пин 1 = мост (аналог) наружу
 *   "Topology" — IMiniportTopology, пин 0 = мост (вход от Wave), пин 1 = выход KSNODETYPE_SPEAKER;
 *                узлы 0 = громкость, 1 = mute
 * Физическая связь: Wave.1 → Topology.0.
 */
#pragma once

#include <ntddk.h>
#include <wdf.h>
#include <wdfminiport.h>
#include <portcls.h>
#include <ksmedia.h>
#include "plat.h"

#define ELW_TAG 'vawE'

/* C++ в ядре: без исключений и RTTI, память — ExAllocatePool2 (обнулённая) */
/* noexcept обязателен: иначе компилятор считает, что new не возвращает NULL, и выбрасывает проверку */
void * __cdecl operator new(size_t Size, POOL_FLAGS Flags, ULONG Tag) noexcept;
void   __cdecl operator delete(void *p);
void   __cdecl operator delete(void *p, size_t Size);

/* пины/узлы */
#define WAVE_PIN_SINK      0
#define WAVE_PIN_BRIDGE    1
#define TOPO_PIN_BRIDGE    0
#define TOPO_PIN_SPEAKER   1
#define TOPO_NODE_VOLUME   0
#define TOPO_NODE_MUTE     1

/* GUID из плоского списка STATIC_* (KSDATARANGE/категории) — с полными скобками и без
 * динамической инициализации (constexpr: CRT-инициализаторов в ядре нет) */
constexpr GUID ElwGuid(ULONG d1, USHORT d2, USHORT d3, UCHAR a, UCHAR b, UCHAR c, UCHAR d,
                       UCHAR e, UCHAR f, UCHAR g, UCHAR h)
{
    return GUID{ d1, d2, d3, { a, b, c, d, e, f, g, h } };
}
#define ELW_GUID(g) ElwGuid(STATIC_##g)    /* ## — чтобы имя не раскрылось в __uuidof */

#define ELW_PROP_ALL (KSPROPERTY_TYPE_BASICSUPPORT | KSPROPERTY_TYPE_GET | KSPROPERTY_TYPE_SET)

/* VARENUM (в km-заголовках нет) */
#define ELW_VT_I4        3
#define ELW_VT_BOOL      11
#define ELW_VT_ILLEGAL   0xFFFF

/* IUnknown для финальных классов с одним базовым интерфейсом */
#define ELW_IMPL_REFCOUNT                                                          \
    STDMETHODIMP_(ULONG) AddRef()  { return (ULONG)InterlockedIncrement(&m_Ref); } \
    STDMETHODIMP_(ULONG) Release()                                                 \
    {                                                                              \
        LONG r = InterlockedDecrement(&m_Ref);                                     \
        if (r == 0) delete this;                                                   \
        return (ULONG)r;                                                           \
    }

/* KSPROPERTY_TYPE_BASICSUPPORT без диапазонов */
NTSTATUS ElwBasicSupport(_In_ PPCPROPERTY_REQUEST Req, _In_ ULONG Flags, _In_ ULONG VarType);

/* фабрики (minwave.cpp / mintopo.cpp); объект возвращается с одной ссылкой */
NTSTATUS CreateMiniportWaveRT(_Out_ PUNKNOWN *Unknown, _In_ PELISH_PLAT Plat);
NTSTATUS CreateMiniportTopology(_Out_ PUNKNOWN *Unknown, _In_ PELISH_PLAT Plat);
