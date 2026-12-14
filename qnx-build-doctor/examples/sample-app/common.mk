NAME = hello_qnx
SRCS = main.c sensor.c
USEFILE = $(NAME).use
LIBS += socket m
EXTRA_LIBVPATH += $(QNX_TARGET)/$(CPUVARDIR)/lib

include $(QNX_TARGET)/usr/include/mk/standard.mk
