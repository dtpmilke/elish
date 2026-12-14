/*
 * glink_client.h -- клиентский API qcglink8250.sys (Qualcomm GLINK, KMDF) для
 * kernel-mode клиентов. Восстановлен реверсом qcglink8250.sys / qcadcm8250.sys /
 * qcipcrouter8250.sys из kona driver pack (фактически сборки 8180).
 * Подробности и доказательства (RVA) -- GLINK_API.md рядом с этим файлом.
 *
 * Пометки:
 *   [V] -- проверено по коду (декомпиляция/дизассемблер, RVA в GLINK_API.md)
 *   [A] -- предположение (имя/семантика взяты по аналогии с Qualcomm glink.h / Linux)
 *
 * Всё ниже -- ARM64 (LLP64): указатели и size_t 8 байт.
 */
#pragma once

#include <ntddk.h>
#include <wdf.h>

#ifdef __cplusplus
extern "C" {
#endif

/* ------------------------------------------------------------------------- */
/* GUID'ы и имя устройства                                                   */
/* ------------------------------------------------------------------------- */

/* [V] Device interface class, регистрируется qcglink через
 *     WdfDeviceCreateDeviceInterface. Клиенты ждут его через
 *     IoRegisterPlugPlayNotification(EventCategoryDeviceInterfaceChange,
 *     PNPNOTIFY_DEVICE_INTERFACE_INCLUDE_EXISTING_INTERFACES, ...). */
DEFINE_GUID(GUID_DEVINTERFACE_QCOM_GLINK,
    0xf9d15453, 0x8335, 0x434c, 0xaa, 0x72, 0xfc, 0xd9, 0x25, 0xf1, 0x35, 0xf3);

/* [V] InterfaceType для IRP_MN_QUERY_INTERFACE / WdfIoTargetQueryForInterface:
 *     таблица glink_* API, Size = 0xC0. */
DEFINE_GUID(GUID_QCOM_GLINK_API_INTERFACE,
    0xdc424aec, 0x4d0f, 0x4a41, 0x8e, 0xa6, 0xb3, 0x3f, 0x4c, 0xca, 0xdf, 0x28);

/* [V] Прочие query-интерфейсы того же устройства (здесь не описаны):
 *     {54415E20-...}  Size 0x50 (его запрашивает qcsubsys)
 *     {42398493-...}  Size 0x60 (SMP2P-подобный, v1)  [A]
 *     {4A60E393-...}  Size 0x70 (SMP2P-подобный, v2)  [A] */
DEFINE_GUID(GUID_QCOM_GLINK_IF_54415E20,
    0x54415e20, 0x5fc4, 0x4938, 0x89, 0x58, 0x31, 0x96, 0x6f, 0x44, 0x1c, 0x63);
DEFINE_GUID(GUID_QCOM_GLINK_IF_42398493,
    0x42398493, 0x37b3, 0x412a, 0xb8, 0xd3, 0x09, 0x8a, 0x9e, 0xd0, 0x9c, 0x84);
DEFINE_GUID(GUID_QCOM_GLINK_IF_4A60E393,
    0x4a60e393, 0x4254, 0x45e0, 0xb0, 0xe4, 0x0c, 0xcc, 0xf2, 0x57, 0xc3, 0xbc);

/* [V] Именованный device object (WdfDeviceInitAssignName). Клиенты Qualcomm
 *     (ADCM, IPC Router) открывают IoTarget именно по этому имени, а не по
 *     symlink'у из уведомления. */
#define GLINK_DEVICE_NAME           L"\\Device\\GLINK"

#define GLINK_API_INTERFACE_SIZE    0xC0    /* [V] */
#define GLINK_API_INTERFACE_VERSION 1       /* [V] так запрашивают ADCM и IPCRouter;
                                               сам qcglink публикует Version=0 */

/* ------------------------------------------------------------------------- */
/* Базовые типы                                                              */
/* ------------------------------------------------------------------------- */

typedef INT32 glink_err_type;   /* [V] знаковый int, 0 = успех */

/* Значения [V], имена [A] (по Qualcomm glink.h). */
#define GLINK_STATUS_SUCCESS                  0
#define GLINK_STATUS_INVALID_PARAM          (-1)   /* NULL-аргументы, неизвестный edge, длинное имя */
#define GLINK_STATUS_NOT_INIT               (-2)
#define GLINK_STATUS_OUT_OF_RESOURCES       (-3)   /* ExAllocatePool провалился */
#define GLINK_STATUS_NO_TRANSPORT           (-4)   /* нет транспорта в состоянии link-up для edge */
#define GLINK_STATUS_CH_NOT_FULLY_OPENED    (-6)   /* канал не в состоянии OPENED (локально+удалённо) */
#define GLINK_STATUS_CH_ALREADY_CLOSED      (-7)   /* close при неподходящем состоянии */
#define GLINK_STATUS_API_NOT_SUPPORTED      (-8)   /* queue_rx_intent/rx_done на intentless-транспорте */
#define GLINK_STATUS_QOS_FAILURE            (-9)
#define GLINK_STATUS_FAILURE               (-10)   /* не удалось отправить intent request */
#define GLINK_STATUS_WAIT_FAILED           (-11)   /* KeWait вернул не SUCCESS/TIMEOUT */
#define GLINK_STATUS_TIMEOUT               (-12)   /* таймаут ожидания remote intent (cfg.rx_intent_req_timeout_ms) */

typedef struct _GLINK_CHANNEL_OPAQUE     *glink_handle_type;       /* [V] указатель на ctx канала (magic 'GlIn' @+0x158) */
typedef struct _GLINK_LINK_NOTIF_OPAQUE  *glink_link_handle_type;  /* [V] указатель на запись регистрации */

/* [V] события notify_state */
typedef enum _glink_channel_event_type {
    GLINK_CONNECTED           = 0,
    GLINK_LOCAL_DISCONNECTED  = 1,   /* завершение glink_close() */
    GLINK_REMOTE_DISCONNECTED = 2    /* удалённая сторона закрыла канал / SSR */
} glink_channel_event_type;

/* [V] UP=0 (так вызывает qcglink), DOWN=1 (так интерпретирует ADCM) */
typedef enum _glink_link_state_type {
    GLINK_LINK_STATE_UP   = 0,
    GLINK_LINK_STATE_DOWN = 1
} glink_link_state_type;

/* ------------------------------------------------------------------------- */
/* Link state                                                                */
/* ------------------------------------------------------------------------- */

/* [V] передаётся в link_notifier (структура на стеке qcglink!) */
typedef struct _glink_link_info_type {
    const char             *xport;       /* +0x00 напр. "SMEM" */
    const char             *remote_ss;   /* +0x08 напр. "lpass" */
    glink_link_state_type   link_state;  /* +0x10 */
} glink_link_info_type;

/* [V] Вызывается под глобальным spinlock'ом GLINK => DISPATCH_LEVEL.
 *     Вызывается и СИНХРОННО изнутри glink_register_link_state_cb() для уже
 *     поднятых линков. Не блокироваться, не открывать каналы отсюда --
 *     перекинуть в work item (так делает ADCM). */
typedef VOID (*glink_link_state_notif_cb)(
    _In_ glink_link_info_type *link_info,
    _In_opt_ PVOID             priv);

#define GLINK_LINK_ID_VER 1   /* [V] register проверяет version == 1 */

typedef struct _glink_link_id_type {
    UINT32                     version;        /* +0x00 = GLINK_LINK_ID_VER */
    const char                *xport;          /* +0x08 NULL = любой */
    const char                *remote_ss;      /* +0x10 NULL = любой; иначе из таблицы edge'ей */
    glink_link_state_notif_cb  link_notifier;  /* +0x18 обязателен */
    glink_link_handle_type     handle;         /* +0x20 OUT: заполняется при регистрации */
} glink_link_id_type;
C_ASSERT(FIELD_OFFSET(glink_link_id_type, handle) == 0x20);
C_ASSERT(sizeof(glink_link_id_type) == 0x28);

/* ------------------------------------------------------------------------- */
/* Callback'и канала. Все получают (handle, priv, ...), priv = cfg.priv.     */
/* Контекст вызова: DPC приёма SMEM-транспорта (DISPATCH_LEVEL) или поток    */
/* вызывающего -- считать DISPATCH_LEVEL. См. GLINK_API.md §6.               */
/* ------------------------------------------------------------------------- */

/* [V] iovec buffer provider (glink_txv / notify_rxv) */
typedef PVOID (*glink_buffer_provider_fn)(
    _In_  PVOID   iovec,
    _In_  SIZE_T  offset,
    _Out_ SIZE_T *size);

/* [V] cfg+0x28. ptr/size -- данные пакета; pkt_priv -- то, что клиент передал в
 *     glink_queue_rx_intent(). Буфер валиден до glink_rx_done(handle, ptr, ...). */
typedef VOID (*glink_rx_notification_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_opt_ PVOID pkt_priv,
    _In_ PVOID ptr, _In_ SIZE_T size, _In_ SIZE_T intent_used);

/* [V] cfg+0x30. Вызывается вместо notify_rx для tracer-пакетов. */
typedef VOID (*glink_rx_tracer_pkt_notification_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_opt_ PVOID pkt_priv,
    _In_ PVOID ptr, _In_ SIZE_T size);

/* [V] cfg+0x38. Если задан -- приоритетнее notify_rx (данные не линеаризуются). */
typedef VOID (*glink_rxv_notification_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_opt_ PVOID pkt_priv,
    _In_ PVOID iovec, _In_ SIZE_T size, _In_ SIZE_T intent_used,
    _In_opt_ glink_buffer_provider_fn vprovider, _In_opt_ glink_buffer_provider_fn pprovider);

/* [V] cfg+0x40, ОБЯЗАТЕЛЕН. ptr -- data/iovec, переданный в glink_tx(). */
typedef VOID (*glink_tx_notification_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_opt_ PVOID pkt_priv,
    _In_ PVOID ptr, _In_ SIZE_T size);

/* [V] cfg+0x48, ОБЯЗАТЕЛЕН. */
typedef VOID (*glink_state_notification_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv,
    _In_ glink_channel_event_type event);

/* [V] cfg+0x50. Удалённая сторона просит intent >= req_size. Вернуть TRUE, если
 *     клиент поставил intent (ADCM вызывает здесь glink_queue_rx_intent(req_size)).
 *     NULL => подставляется заглушка, возвращающая FALSE. */
typedef BOOLEAN (*glink_notify_rx_intent_req_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_ SIZE_T req_size);

/* [V] cfg+0x58. Удалённая сторона поставила intent размера size. Необязателен. */
typedef VOID (*glink_notify_rx_intent_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_ SIZE_T size);

/* [A] cfg+0x60. Сигналы (RS-232-подобные). NULL => no-op. Сигнатура не проверена. */
typedef VOID (*glink_notify_rx_sigs_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv,
    _In_ UINT32 prev, _In_ UINT32 curr);

/* [V] cfg+0x68. При закрытии -- для каждого ещё не использованного локального
 *     intent'а: вернуть клиенту pkt_priv из glink_queue_rx_intent(). */
typedef VOID (*glink_notify_rx_abort_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_opt_ PVOID pkt_priv);

/* [V] cfg+0x70. При закрытии -- для каждого неотправленного tx: pkt_priv из glink_tx(). */
typedef VOID (*glink_notify_tx_abort_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_opt_ PVOID pkt_priv);

/* [V] cfg+0x80/+0x88, учитываются только при options & GLINK_OPT_CLIENT_RX_BUFFERS.
 *     Клиент сам даёт буфер под intent (так делает IPC Router). Пара: обе или ни одной.
 *     Имена [A]. */
typedef INT32 (*glink_rx_intent_buf_get_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_opt_ PVOID pkt_priv,
    _In_ SIZE_T size, _Out_ PVOID *buffer);
typedef VOID (*glink_rx_intent_buf_put_cb)(
    _In_ glink_handle_type handle, _In_opt_ PVOID priv, _In_opt_ PVOID pkt_priv,
    _In_ SIZE_T size, _In_ PVOID buffer);

/* ------------------------------------------------------------------------- */
/* Конфигурация открытия канала                                              */
/* ------------------------------------------------------------------------- */

/* [V] options */
#define GLINK_OPT_INITIAL_XPORT       0x00000001  /* [A имя] влияет на выбор приоритета транспорта */
#define GLINK_OPT_CLIENT_RX_BUFFERS   0x00000002  /* [V смысл, A имя] включает cfg+0x80/+0x88 */

typedef struct _glink_open_config_type {
    const char                          *transport;            /* +0x00 "SMEM"; NULL = лучший доступный */
    const char                          *remote_ss;            /* +0x08 "lpass" (обязателен) */
    const char                          *name;                 /* +0x10 "apr_audio_svc" (обязателен, <= 31 символ) */
    UINT32                               options;              /* +0x18 GLINK_OPT_* */
    PVOID                                priv;                 /* +0x20 */
    glink_rx_notification_cb             notify_rx;            /* +0x28 notify_rx или notify_rxv обязателен */
    glink_rx_tracer_pkt_notification_cb  notify_rx_tracer_pkt; /* +0x30 */
    glink_rxv_notification_cb            notify_rxv;           /* +0x38 */
    glink_tx_notification_cb             notify_tx_done;       /* +0x40 обязателен */
    glink_state_notification_cb          notify_state;         /* +0x48 обязателен */
    glink_notify_rx_intent_req_cb        notify_rx_intent_req; /* +0x50 */
    glink_notify_rx_intent_cb            notify_rx_intent;     /* +0x58 */
    glink_notify_rx_sigs_cb              notify_rx_sigs;       /* +0x60 */
    glink_notify_rx_abort_cb             notify_rx_abort;      /* +0x68 */
    glink_notify_tx_abort_cb             notify_tx_abort;      /* +0x70 */
    UINT32                               rx_intent_req_timeout_ms; /* +0x78 [V] таймаут ожидания remote
                                                                      intent при GLINK_TX_REQ_INTENT; 0 = бесконечно */
    glink_rx_intent_buf_get_cb           rx_intent_buf_get;    /* +0x80 (options & 2) */
    glink_rx_intent_buf_put_cb           rx_intent_buf_put;    /* +0x88 (options & 2) */
} glink_open_config_type;
C_ASSERT(FIELD_OFFSET(glink_open_config_type, priv)                     == 0x20);
C_ASSERT(FIELD_OFFSET(glink_open_config_type, notify_tx_done)           == 0x40);
C_ASSERT(FIELD_OFFSET(glink_open_config_type, notify_state)             == 0x48);
C_ASSERT(FIELD_OFFSET(glink_open_config_type, notify_tx_abort)          == 0x70);
C_ASSERT(FIELD_OFFSET(glink_open_config_type, rx_intent_req_timeout_ms) == 0x78);
C_ASSERT(sizeof(glink_open_config_type) == 0x90);

/* [V] tx options */
#define GLINK_TX_REQ_INTENT        0x00000001  /* [V] нет подходящего remote intent -> послать запрос и ЖДАТЬ */
#define GLINK_TX_SINGLE_THREADED   0x00000002  /* [A] из Linux; в qcglink не наблюдал */
#define GLINK_TX_TRACER_PKT        0x00000004  /* [V] пакет -- tracer packet */

/* ------------------------------------------------------------------------- */
/* Таблица функций (ответ на IRP_MN_QUERY_INTERFACE, GUID dc424aec, 0xC0)    */
/* RVA -- в qcglink8250.sys (ImageBase 0x140000000)                         */
/* ------------------------------------------------------------------------- */

typedef glink_err_type (*PFN_GLINK_REGISTER_LINK_STATE_CB)(        /* RVA 0x30C0 */
    _Inout_ glink_link_id_type *link_id, _In_opt_ PVOID priv);
typedef glink_err_type (*PFN_GLINK_DEREGISTER_LINK_STATE_CB)(      /* RVA 0x3280 */
    _In_ glink_link_handle_type handle);
typedef glink_err_type (*PFN_GLINK_OPEN)(                          /* RVA 0x15C0 */
    _In_ glink_open_config_type *cfg, _Out_ glink_handle_type *handle);
typedef glink_err_type (*PFN_GLINK_CLOSE)(                         /* RVA 0x1BF0, асинхронно */
    _In_ glink_handle_type handle);
typedef glink_err_type (*PFN_GLINK_TX)(                            /* RVA 0x1F50 */
    _In_ glink_handle_type handle, _In_opt_ PVOID pkt_priv,
    _In_ PVOID data, _In_ SIZE_T size, _In_ UINT32 options);
typedef glink_err_type (*PFN_GLINK_TXV)(                           /* RVA 0x1F70 */
    _In_ glink_handle_type handle, _In_opt_ PVOID pkt_priv,
    _In_ PVOID iovec, _In_ SIZE_T size,
    _In_opt_ glink_buffer_provider_fn vprovider, _In_opt_ glink_buffer_provider_fn pprovider,
    _In_ UINT32 options);
typedef glink_err_type (*PFN_GLINK_QUEUE_RX_INTENT)(               /* RVA 0x22E0 */
    _In_ glink_handle_type handle, _In_opt_ PVOID pkt_priv, _In_ SIZE_T size);
typedef glink_err_type (*PFN_GLINK_RX_DONE)(                       /* RVA 0x2810 */
    _In_ glink_handle_type handle, _In_ PVOID ptr, _In_ BOOLEAN reuse);
typedef glink_err_type (*PFN_GLINK_SIGS_SET)(                      /* RVA 0x2BD0 */
    _In_ glink_handle_type handle, _In_ UINT32 sigs);
typedef glink_err_type (*PFN_GLINK_SIGS_LOCAL_GET)(                /* RVA 0x2DE0 */
    _In_ glink_handle_type handle, _Out_ UINT32 *sigs);
typedef glink_err_type (*PFN_GLINK_SIGS_REMOTE_GET)(               /* RVA 0x2F50 */
    _In_ glink_handle_type handle, _Out_ UINT32 *sigs);
typedef glink_err_type (*PFN_GLINK_QOS_LATENCY)(                   /* RVA 0xFEE0 */
    _In_ glink_handle_type handle, _In_ UINT32 latency_us, _In_ SIZE_T pkt_size);
typedef glink_err_type (*PFN_GLINK_QOS_CANCEL)(                    /* RVA 0x10490 */
    _In_ glink_handle_type handle);
typedef glink_err_type (*PFN_GLINK_QOS_START)(                     /* RVA 0x10720 */
    _In_ glink_handle_type handle);
typedef ULONG_PTR      (*PFN_GLINK_QOS_GET_RAMP_TIME)(             /* RVA 0x109F0, -1 при ошибке */
    _In_ glink_handle_type handle);
/* tracer packet helpers [A по назначению, сигнатуры приблизительные]; возвращают 0 = OK,
 * 1 = ошибка формата, 2 = NULL, 3/4 = мал буфер */
typedef INT32 (*PFN_TRACER_PKT_INIT)(                              /* RVA 0x10A70 */
    _Out_writes_bytes_(size) PVOID buf, _In_ UINT32 size, _In_ const VOID *pkt_info);
typedef INT32 (*PFN_TRACER_PKT_SET_EVENT_CFG)(                     /* RVA 0x10B80 */
    _Inout_ PVOID buf, _In_ USHORT client_event_cfg, _In_ UINT32 glink_event_cfg);
typedef INT32 (*PFN_TRACER_PKT_LOG_EVENT)(                         /* RVA 0x10BC0 */
    _Inout_ PVOID buf, _In_ USHORT event_id);
typedef ULONG_PTR (*PFN_TRACER_PKT_CALC_HEX_DUMP_SIZE)(            /* RVA 0x10C70 */
    _In_ PVOID buf);
typedef INT32 (*PFN_TRACER_PKT_HEX_DUMP)(                          /* RVA 0x10C90 */
    _Out_writes_bytes_(dst_size) PVOID dst, _In_ UINT32 dst_size,
    _In_reads_bytes_(src_size) PVOID src, _In_ UINT32 src_size);

typedef struct _GLINK_API_INTERFACE {
    INTERFACE                           Header;                    /* +0x00 Size=0xC0; у сервера Version=0,
                                                                      Context/Reference/Dereference = NULL */
    PFN_GLINK_REGISTER_LINK_STATE_CB    RegisterLinkStateCb;       /* +0x20 */
    PFN_GLINK_DEREGISTER_LINK_STATE_CB  DeregisterLinkStateCb;     /* +0x28 */
    PFN_GLINK_OPEN                      Open;                      /* +0x30 */
    PFN_GLINK_CLOSE                     Close;                     /* +0x38 */
    PFN_GLINK_TX                        Tx;                        /* +0x40 */
    PFN_GLINK_TXV                       Txv;                       /* +0x48 */
    PFN_GLINK_QUEUE_RX_INTENT           QueueRxIntent;             /* +0x50 */
    PFN_GLINK_RX_DONE                   RxDone;                    /* +0x58 */
    PFN_GLINK_SIGS_SET                  SigsSet;                   /* +0x60 */
    PFN_GLINK_SIGS_LOCAL_GET            SigsLocalGet;              /* +0x68 */
    PFN_GLINK_SIGS_REMOTE_GET           SigsRemoteGet;             /* +0x70 */
    PFN_GLINK_QOS_LATENCY               QosLatency;                /* +0x78 */
    PFN_GLINK_QOS_CANCEL                QosCancel;                 /* +0x80 */
    PFN_GLINK_QOS_START                 QosStart;                  /* +0x88 */
    PFN_GLINK_QOS_GET_RAMP_TIME         QosGetRampTime;            /* +0x90 */
    PFN_TRACER_PKT_INIT                 TracerPktInit;             /* +0x98 */
    PFN_TRACER_PKT_SET_EVENT_CFG        TracerPktSetEventCfg;      /* +0xA0 */
    PFN_TRACER_PKT_LOG_EVENT            TracerPktLogEvent;         /* +0xA8 */
    PFN_TRACER_PKT_CALC_HEX_DUMP_SIZE   TracerPktCalcHexDumpSize;  /* +0xB0 */
    PFN_TRACER_PKT_HEX_DUMP             TracerPktHexDump;          /* +0xB8 */
} GLINK_API_INTERFACE, *PGLINK_API_INTERFACE;
C_ASSERT(FIELD_OFFSET(GLINK_API_INTERFACE, RegisterLinkStateCb) == 0x20);
C_ASSERT(FIELD_OFFSET(GLINK_API_INTERFACE, Open)                == 0x30);
C_ASSERT(FIELD_OFFSET(GLINK_API_INTERFACE, Tx)                  == 0x40);
C_ASSERT(FIELD_OFFSET(GLINK_API_INTERFACE, QueueRxIntent)       == 0x50);
C_ASSERT(FIELD_OFFSET(GLINK_API_INTERFACE, RxDone)              == 0x58);
C_ASSERT(sizeof(GLINK_API_INTERFACE) == GLINK_API_INTERFACE_SIZE);

/* IRQL (см. GLINK_API.md §6):
 *   Open / Close / Tx / Txv            -> PASSIVE_LEVEL (Tx ждёт KMUTEX и, с REQ_INTENT,
 *                                         remote intent через KeWaitForSingleObject)
 *   QueueRxIntent / RxDone             -> <= DISPATCH_LEVEL (ADCM зовёт из callback'ов
 *                                         и под своим spinlock'ом)
 *   Register/DeregisterLinkStateCb     -> <= DISPATCH_LEVEL, рекомендуется PASSIVE
 *   Все callback'и                     -> считать DISPATCH_LEVEL                     */

/* ------------------------------------------------------------------------- */
/* Получение интерфейса так же, как это делает qcadcm8250 (RVA 0xB6260 +     */
/* 0xB5648): IoTarget по имени \Device\GLINK + WdfIoTargetQueryForInterface. */
/* Вызывать на PASSIVE_LEVEL после прихода GUID_DEVINTERFACE_QCOM_GLINK.     */
/* В одном .c перед включением этого заголовка: #include <initguid.h>.       */
/* ------------------------------------------------------------------------- */
FORCEINLINE
NTSTATUS
GlinkAcquireApiInterface(
    _In_  WDFDEVICE            Device,
    _Out_ WDFIOTARGET         *Target,
    _Out_ GLINK_API_INTERFACE *Api)
{
    NTSTATUS                  status;
    WDF_IO_TARGET_OPEN_PARAMS openParams;
    UNICODE_STRING            name;

    *Target = NULL;
    RtlZeroMemory(Api, sizeof(*Api));
    RtlInitUnicodeString(&name, GLINK_DEVICE_NAME);

    status = WdfIoTargetCreate(Device, WDF_NO_OBJECT_ATTRIBUTES, Target);
    if (!NT_SUCCESS(status)) {
        *Target = NULL;
        return status;
    }

    /* Те же параметры, что у ADCM: STANDARD_RIGHTS_ALL, share R|W, FILE_OPEN,
       FILE_NON_DIRECTORY_FILE. (ADCM ещё задаёт EvtIoTargetRemoveComplete.) */
    WDF_IO_TARGET_OPEN_PARAMS_INIT_OPEN_BY_NAME(&openParams, &name, STANDARD_RIGHTS_ALL);
    openParams.ShareAccess       = FILE_SHARE_READ | FILE_SHARE_WRITE;
    openParams.CreateDisposition = FILE_OPEN;
    openParams.CreateOptions     = FILE_NON_DIRECTORY_FILE;

    status = WdfIoTargetOpen(*Target, &openParams);
    if (NT_SUCCESS(status)) {
        status = WdfIoTargetQueryForInterface(*Target,
                                              &GUID_QCOM_GLINK_API_INTERFACE,
                                              (PINTERFACE)Api,
                                              GLINK_API_INTERFACE_SIZE,
                                              GLINK_API_INTERFACE_VERSION,
                                              NULL);
    }
    if (NT_SUCCESS(status) && (Api->Open == NULL || Api->Tx == NULL)) {
        status = STATUS_NOINTERFACE;
    }
    if (!NT_SUCCESS(status)) {
        WdfObjectDelete(*Target);   /* закрывает и удаляет target */
        *Target = NULL;
        RtlZeroMemory(Api, sizeof(*Api));
    }
    return status;
}

/* Освобождение: при наличии вызвать Api->Header.InterfaceDereference(Api->Header.Context)
 * (у qcglink он NULL или no-op от KMDF -- ни ADCM, ни IPCRouter его не вызывают),
 * затем WdfObjectDelete(Target). */

/* ------------------------------------------------------------------------- */
/* APR поверх канала "apr_audio_svc" (бонус, по коду qcadcm8250)             */
/* ------------------------------------------------------------------------- */

#define APR_GLINK_XPORT        "SMEM"           /* [V] */
#define APR_GLINK_EDGE         "lpass"          /* [V] */
#define APR_GLINK_CHANNEL      "apr_audio_svc"  /* [V] */
#define APR_RX_INTENT_SIZE     0x200            /* [V] ADCM: 20 штук по 512 байт, reuse=TRUE */
#define APR_RX_INTENT_COUNT    20               /* [V] */

#ifndef GLINK_CLIENT_NO_APR  /* elishaud берёт APR из apr_msgs.h */
#include <pshpack1.h>
typedef struct _APR_HDR {          /* [V] смещения проверены по ADCM (RVA 0x70E68, 0x72AE8, 0x6CA0) */
    USHORT hdr_field;              /* +0x00 (msg_type<<8)|(hdr_len_words<<4)|ver; SEQ_CMD = 0x0250 */
    USHORT pkt_size;               /* +0x02 полный размер пакета (с заголовком) = длина для glink_tx */
    UCHAR  src_svc;                /* +0x04 */
    UCHAR  src_domain;             /* +0x05 APR_DOMAIN_APPS */
    USHORT src_port;               /* +0x06 */
    UCHAR  dest_svc;               /* +0x08 */
    UCHAR  dest_domain;            /* +0x09 APR_DOMAIN_ADSP */
    USHORT dest_port;              /* +0x0A */
    UINT32 token;                  /* +0x0C ADCM: глобальный счётчик, 0 пропускается */
    UINT32 opcode;                 /* +0x10 */
} APR_HDR;                         /* 20 байт */
#include <poppack.h>
C_ASSERT(sizeof(APR_HDR) == 20);

#define APR_HDR_FIELD(msg_type, hdr_len_bytes, ver) \
    ((USHORT)((((msg_type) & 0x3) << 8) | ((((hdr_len_bytes) >> 2) & 0xF) << 4) | ((ver) & 0xF)))
#define APR_MSG_TYPE_EVENT     0   /* [A] */
#define APR_MSG_TYPE_CMD_RSP   1   /* [A] */
#define APR_MSG_TYPE_SEQ_CMD   2   /* [V] ADCM: 0x0250 */
#define APR_MSG_TYPE_NSEQ_CMD  3   /* [A] */
#define APR_PKT_VER            0
#define APR_HDR_SIZE           sizeof(APR_HDR)

#define APR_DOMAIN_MODEM       3   /* [V] ADCM игнорирует rx с src_domain=3 */
#define APR_DOMAIN_ADSP        4   /* [V] */
#define APR_DOMAIN_APPS        5   /* [V] */

#define APR_SVC_ADSP_CORE      0x03 /* [V] dest для AVCS (0x0403) */
#define APR_SVC_AFE            0x04 /* [A] */
#define APR_SVC_ASM            0x07 /* [A] */
#define APR_SVC_ADM            0x08 /* [V] dest 0x0408 у ADM-команды */

/* [V] Первая команда ADCM (опрос готовности ADSP), RVA 0x70E68:
 *     hdr 0x0250, size 20, src svc 2/domain 5/port 0, dest svc 3/domain 4/port 0,
 *     ответ 0x1290D, payload u32: 1 = ready, 5 = [?] (ADCM считает отдельным состоянием) */
#define AVCS_CMD_ADSP_EVENT_GET_STATE     0x0001290C
#define AVCS_CMDRSP_ADSP_EVENT_GET_STATE  0x0001290D
#endif /* GLINK_CLIENT_NO_APR */

#ifdef __cplusplus
}
#endif
