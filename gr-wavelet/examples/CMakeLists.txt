# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later

include(GrPython)

gr_python_install(PROGRAMS wavelet_power_spectrum.py
                  DESTINATION ${GR_PKG_WAVELET_EXAMPLES_DIR})
