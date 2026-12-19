# Workspace entry points. Aegean artifacts live under aegean/build/.
# External BMC plugins should consume aegean/build/core/Module.symvers.

.PHONY: all aegean core tests selftest load unload status clean

all: aegean

aegean core tests selftest load unload status clean:
	$(MAKE) -C aegean $@
