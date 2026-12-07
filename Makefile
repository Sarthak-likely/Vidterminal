ifeq ($(origin CC),default)
CC := $(shell command -v tcc || command -v gcc)
endif
CFLAGS ?= -O2 -Wall -Wextra

vidterminal-tui: tui/vidterminal_tui.c tui/ncursespp.h
	$(CC) -std=gnu11 $(CFLAGS) $(LDFLAGS) -o $@ $< -lm

BINDIR ?= $(HOME)/.local/bin
.PHONY: clean test stress stress-film install-cli filmcraft-test
install-cli:
	mkdir -p "$(BINDIR)"
	test "$$(readlink "$(BINDIR)/vidterminal")" = "$(abspath vidterminal.py)" || ln -s "$(abspath vidterminal.py)" "$(BINDIR)/vidterminal"
clean:
	rm -f vidterminal-tui

test: vidterminal-tui
	python3 -m unittest discover -s tests

stress:
	python3 tests/stress.py

stress-film:
	python3 tests/stress_film.py

filmcraft-test:
	python3 tests/filmcraft_smoke.py
