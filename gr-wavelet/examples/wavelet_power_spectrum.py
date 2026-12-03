#!/usr/bin/env python
#
# Copyright 2026 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
Compute the wavelet power spectrum of a noise source with gr-wavelet.

White noise is cut into blocks of ``size`` samples, transformed with a
Daubechies wavelet (wavelet_ff) and reduced to its wavelet power spectrum
(wvps_ff). The normalised power of every wavelet scale is printed for each
block; for white noise the power is spread over all scales.
"""

import math

from gnuradio import analog, blocks, gr, wavelet


def main():
    size = 1024     # number of samples per wavelet transform, power of two
    order = 20      # Daubechies wavelet length, even, 2 ... 20
    nblocks = 4

    nout = int(math.ceil(math.log(size, 2)))

    tb = gr.top_block('wavelet power spectrum')

    src = analog.noise_source_f(analog.GR_GAUSSIAN, 1.0, 0)
    head = blocks.head(gr.sizeof_float, size * nblocks)
    s2v = blocks.stream_to_vector(gr.sizeof_float, size)
    wav = wavelet.wavelet_ff(size, order, True)
    wvps = wavelet.wvps_ff(size)
    dst = blocks.vector_sink_f(nout)

    tb.connect(src, head, s2v, wav, wvps, dst)
    tb.run()

    data = dst.data()
    for b in range(len(data) // nout):
        spectrum = data[b * nout:(b + 1) * nout]
        print('block %d: %s' % (b, ' '.join('%.4f' % v for v in spectrum)))


if __name__ == '__main__':
    main()
