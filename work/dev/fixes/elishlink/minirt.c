/* Мини-рантайм без CRT: mem*, _vsnprintf/_snprintf (%s %S %c %d %u %x %X %p, ширина, '0', l/ll/I64). */
#include <stddef.h>
#include <stdarg.h>

void *memcpy(void *D, const void *S, size_t N)
{
    unsigned char *d = D; const unsigned char *s = S;
    while (N--) *d++ = *s++;
    return D;
}

void *memmove(void *D, const void *S, size_t N)
{
    unsigned char *d = D; const unsigned char *s = S;
    if (d < s) { while (N--) *d++ = *s++; }
    else { d += N; s += N; while (N--) *--d = *--s; }
    return D;
}

void *memset(void *D, int C, size_t N)
{
    unsigned char *d = D;
    while (N--) *d++ = (unsigned char)C;
    return D;
}

int memcmp(const void *A, const void *B, size_t N)
{
    const unsigned char *a = A, *b = B;
    for (; N; N--, a++, b++) if (*a != *b) return *a - *b;
    return 0;
}

int __cdecl _vsnprintf(char *Buf, size_t Count, const char *Fmt, va_list Ap)
{
    size_t o = 0;
#define PUT(c) do { if (o + 1 < Count) Buf[o] = (char)(c); o++; } while (0)
    for (; *Fmt; Fmt++) {
        char tmp[24]; int n = 0, width = 0, zero = 0, lng = 0, neg = 0;
        unsigned long long v; unsigned base = 10, upper = 0;
        if (*Fmt != '%') { PUT(*Fmt); continue; }
        Fmt++;
        if (*Fmt == '0') { zero = 1; Fmt++; }
        while (*Fmt >= '0' && *Fmt <= '9') width = width * 10 + (*Fmt++ - '0');
        while (*Fmt == 'l' || *Fmt == 'h' || *Fmt == 'I' || *Fmt == 'z') {
            if (*Fmt == 'I' && Fmt[1] == '6' && Fmt[2] == '4') { lng = 2; Fmt += 3; continue; }
            if (*Fmt == 'l') lng++;
            if (*Fmt == 'z') lng = 2;
            Fmt++;
        }
        switch (*Fmt) {
        case 's': { const char *s = va_arg(Ap, const char *); if (!s) s = "(null)";
                    while (*s) PUT(*s++); continue; }
        case 'S': { const unsigned short *s = va_arg(Ap, const unsigned short *);
                    if (!s) { PUT('-'); continue; }
                    for (; *s; s++) {            /* UTF-16 -> UTF-8 (без суррогатных пар) */
                        unsigned c = *s;
                        if (c < 0x80) PUT(c);
                        else if (c < 0x800) { PUT(0xC0 | (c >> 6)); PUT(0x80 | (c & 0x3F)); }
                        else { PUT(0xE0 | (c >> 12)); PUT(0x80 | ((c >> 6) & 0x3F)); PUT(0x80 | (c & 0x3F)); }
                    }
                    continue; }
        case 'c': PUT(va_arg(Ap, int)); continue;
        case '%': PUT('%'); continue;
        case 'p': v = (unsigned long long)(size_t)va_arg(Ap, void *); base = 16; width = 16; zero = 1; break;
        case 'd': case 'i': {
            long long sv = lng >= 2 ? va_arg(Ap, long long) : lng == 1 ? va_arg(Ap, long) : va_arg(Ap, int);
            if (sv < 0) { neg = 1; v = (unsigned long long)(-sv); } else v = (unsigned long long)sv;
            break; }
        case 'x': case 'X': base = 16; upper = (*Fmt == 'X'); /* fallthrough */
        case 'u':
            v = lng >= 2 ? va_arg(Ap, unsigned long long) : lng == 1 ? va_arg(Ap, unsigned long) : va_arg(Ap, unsigned int);
            break;
        default: PUT('%'); PUT(*Fmt); continue;
        }
        do { unsigned d = (unsigned)(v % base); tmp[n++] = (char)(d < 10 ? '0' + d : (upper ? 'A' : 'a') + d - 10); v /= base; } while (v);
        if (neg) width--;
        if (neg && zero) PUT('-');
        while (width-- > n) PUT(zero ? '0' : ' ');
        if (neg && !zero) PUT('-');
        while (n) PUT(tmp[--n]);
    }
    if (Count) Buf[o < Count ? o : Count - 1] = 0;
    return o < Count ? (int)o : -1;
#undef PUT
}

int __cdecl _snprintf(char *Buf, size_t Count, const char *Fmt, ...)
{
    va_list Ap; int r;
    va_start(Ap, Fmt);
    r = _vsnprintf(Buf, Count, Fmt, Ap);
    va_end(Ap);
    return r;
}
