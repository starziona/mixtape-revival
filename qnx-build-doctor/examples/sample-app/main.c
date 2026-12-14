#include <stdio.h>
#include <sys/neutrino.h>

int main(void) {
    printf("hello from QNX 8.0, pid=%d\n", getpid());
    return 0;
}
