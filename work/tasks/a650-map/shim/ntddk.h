/* Host-only single-thread test. No hardware or memory-order simulation. */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef uint32_t ULONG;
typedef unsigned char UCHAR;
typedef void *PVOID;
typedef int NTSTATUS;
#define C_ASSERT(x) _Static_assert(x, #x)
#define FIELD_OFFSET offsetof
#define RTL_NUMBER_OF(x) (sizeof(x)/sizeof((x)[0]))
#define RtlZeroMemory(p,n) memset(p,0,n)
#define KeMemoryBarrier() ((void)0)
#define STATUS_SUCCESS 0
#define STATUS_INVALID_PARAMETER (-1)
#define STATUS_DATA_ERROR (-2)
#define STATUS_BUFFER_TOO_SMALL (-3)
