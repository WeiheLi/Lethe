CXX      ?= g++
CXXFLAGS ?= -O2 -std=c++17 -Wall -Wextra -Wno-unused-parameter
BIN      := bin

all: $(BIN)/run $(BIN)/gt $(BIN)/vigil_stats

$(BIN):
	mkdir -p $(BIN)

$(BIN)/run: src/run.cc src/common.h src/vigil.h src/vigil_simd.h src/variants.h src/baselines.h src/gt_event.h | $(BIN)
	$(CXX) $(CXXFLAGS) -o $@ src/run.cc

$(BIN)/gt: src/gt.cc src/common.h src/gt_event.h | $(BIN)
	$(CXX) $(CXXFLAGS) -o $@ src/gt.cc

$(BIN)/vigil_stats: src/vigil_stats.cc src/common.h src/vigil.h src/gt_event.h | $(BIN)
	$(CXX) $(CXXFLAGS) -o $@ src/vigil_stats.cc

clean:
	rm -rf $(BIN)

.PHONY: all clean
