#include <unistd.h>
#include <sys/syscall.h>
__attribute__((constructor)) static void a(void){ syscall(SYS_arch_prctl,0x1023,18); }
